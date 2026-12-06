import time

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt, now_datetime

from commera_pos.api.bill import get_pos_quotation
from commera_pos.api.catalog import get_item_units_map, get_price_list, get_sellable_item_filters
from commera_pos.api.shift import get_required_shift
from commera_pos.context import get_pos_profile, get_pos_settings
from commera_pos.voice.catalog import ALIAS_DOCTYPE, get_catalog_items, get_voice_lexicon
from commera_pos.voice.checks import MIN_QTY_BY_UOM, check_bill, max_plausible_qty, qty_problem
from commera_pos.voice.parser import (
	convert_quantity,
	is_function_word,
	is_number_token,
	normalize_text,
	parse_order,
	phonetic_key,
	spoken_uom,
)
from commera_pos.voice.photo import (
	PHOTO_TYPES,
	format_row_text,
	parse_photo_rows,
	read_photo_rows,
	validate_photo,
)
from commera_pos.voice.resolver import AI_REASONS, resolve_unsure_lines
from commera_pos.voice.review import VOICE_LOG_DOCTYPE
from commera_pos.voice.speech import SpeechServiceError, transcribe

MAX_TEXT_LENGTH = 2000
NOT_SOLD_DOCTYPE = "Commera POS Not Sold Name"
MAX_ALIAS_LENGTH = 140
TIMES_HEARD_TO_ACTIVATE = 2
ALIAS_FIELDS = ["name", "alias", "source", "status", "times_heard", "last_heard"]
RATE_DIFFERENCE_TO_FLAG = 1
QUARTER_KG_HINT = "पाव (250 g)"
PICK_REASONS = {
	"ambiguous": "Heard '{heard}' — more than one item fits, pick one",
	"low_confidence": "Heard '{heard}' — not sure which item, pick one",
	"qty_without_item": "Heard '{heard}' — no item name, pick one",
	"alone_before_first_qty": "Heard '{heard}' on its own — may be a greeting, remove it if so",
	"pack_size_mismatch": "Heard '{heard}' — the spoken size does not match this pack, check it",
	"photo_no_qty": "No quantity written for '{heard}', check it",
	"photo_partial": "Matched only part of '{heard}', check the item",
	"photo_unsure": "Could not read '{heard}' clearly in the photo, check it",
	"photo_ai_picked": "Read '{heard}', AI picked {item_name}, check it",
	**AI_REASONS,
}
PHOTO_REASONS = {key: reason.replace("Heard '", "Read '", 1) for key, reason in PICK_REASONS.items()}


@frappe.whitelist(methods=["POST"])
def read_order(recorded_seconds: float | None = None, bill: str | None = None) -> dict:
	pos_profile = get_voice_pos_profile()
	shift = get_required_shift(pos_profile)
	if bill:
		bill = get_pos_quotation(bill, pos_profile, "write").name
	audio = frappe.request.files.get("audio") if frappe.request else None
	if not audio:
		frappe.throw(_("Send the recording as an audio file named audio."), title=_("No audio"))
	audio_bytes = audio.read()
	catalog = get_voice_lexicon(get_price_list(pos_profile), pos_profile)

	voice_log = new_voice_log(pos_profile, shift, bill)
	voice_log.recorded_seconds = flt(recorded_seconds, 3) or None
	started = time.monotonic()
	try:
		speech = transcribe(audio_bytes, "order.wav", catalog["keyterms"])
	except SpeechServiceError as error:
		voice_log.latency_seconds = flt(time.monotonic() - started, 3)
		voice_log.error = cstr(error)
		save_voice_log(voice_log, audio_bytes, "audio", "wav")
		frappe.db.commit()
		raise

	lines, ai_call = read_lines(speech["transcript"], catalog, pos_profile)
	voice_log.latency_seconds = flt(time.monotonic() - started, 3)
	voice_log.sent_seconds = speech["seconds"]
	voice_log.cost_inr = speech["cost_inr"]
	voice_log.request_id = speech["request_id"]
	voice_log.transcript = speech["transcript"]
	voice_log.lines = frappe.as_json(lines)
	add_ai_call(voice_log, ai_call)
	save_voice_log(voice_log, audio_bytes, "audio", "wav")
	return {"transcript": speech["transcript"], "voice_log": voice_log.name, "lines": lines}


@frappe.whitelist(methods=["POST"])
def read_list_photo(bill: str | None = None) -> dict:
	pos_profile = get_voice_pos_profile()
	models = get_photo_models()
	shift = get_required_shift(pos_profile)
	if bill:
		bill = get_pos_quotation(bill, pos_profile, "write").name
	photo = frappe.request.files.get("photo") if frappe.request else None
	if not photo:
		frappe.throw(_("Send the list as an image file named photo."), title=_("No photo"))
	photo_bytes = photo.read()
	validate_photo(photo_bytes, photo.mimetype)
	catalog = get_voice_lexicon(get_price_list(pos_profile), pos_profile)

	voice_log = new_voice_log(pos_profile, shift, bill)
	voice_log.source = "Photo"
	extension = PHOTO_TYPES[photo.mimetype]
	started = time.monotonic()
	try:
		rows, photo_call = read_photo_rows(
			photo_bytes, photo.mimetype, models, get_catalog_items(pos_profile)
		)
	except frappe.ValidationError as error:
		voice_log.latency_seconds = flt(time.monotonic() - started, 3)
		voice_log.error = cstr(error)
		save_voice_log(voice_log, photo_bytes, "photo", extension)
		frappe.db.commit()
		raise

	transcript = "\n".join(format_row_text(row) for row in rows)
	photo_lines, not_sold = drop_not_sold(parse_photo_rows(rows, catalog), catalog["index"])
	lines, ai_call = price_lines(transcript, photo_lines, catalog, pos_profile, PHOTO_REASONS)
	voice_log.latency_seconds = flt(time.monotonic() - started, 3)
	voice_log.photo_model = photo_call["model"]
	voice_log.cost_inr = photo_call["cost_inr"]
	voice_log.photo_call = frappe.as_json(photo_call)
	voice_log.transcript = transcript
	voice_log.lines = frappe.as_json(lines)
	add_ai_call(voice_log, ai_call)
	save_voice_log(voice_log, photo_bytes, "photo", extension)
	return {"transcript": transcript, "voice_log": voice_log.name, "lines": lines, "not_sold": not_sold}


@frappe.whitelist(methods=["POST"])
def link_voice_log(voice_log: str, bill: str) -> None:
	pos_profile = get_voice_pos_profile()
	log = frappe.db.get_value(VOICE_LOG_DOCTYPE, voice_log, ["user", "sales_invoice"], as_dict=True)
	if not log or log.user != frappe.session.user:
		frappe.throw(_("Voice log {0} is not yours.").format(voice_log), frappe.PermissionError)
	if log.sales_invoice:
		frappe.throw(_("Voice log {0} is already on a paid bill.").format(voice_log))
	quotation = get_pos_quotation(bill, pos_profile, "write")
	frappe.db.set_value(VOICE_LOG_DOCTYPE, voice_log, "bill", quotation.name, update_modified=False)


@frappe.whitelist()
def parse_order_text(text: str) -> dict:
	pos_profile = get_voice_pos_profile()
	text = cstr(text).strip()[:MAX_TEXT_LENGTH]
	if not text:
		frappe.throw(_("Type the order first."))
	catalog = get_voice_lexicon(get_price_list(pos_profile), pos_profile)
	return {"transcript": text, "voice_log": None, "lines": read_lines(text, catalog, pos_profile)[0]}


@frappe.whitelist(methods=["GET"])
def get_voice_catalog() -> list[dict]:
	frappe.has_permission("Item", "read", throw=True)
	return get_catalog_items()


@frappe.whitelist(methods=["GET"])
def get_item_aliases(item_code: str) -> list[dict]:
	frappe.has_permission("Item", "read", doc=item_code, throw=True)
	return frappe.get_list(
		ALIAS_DOCTYPE, filters={"item": item_code}, fields=ALIAS_FIELDS, order_by="creation desc"
	)


@frappe.whitelist(methods=["POST"])
def add_item_alias(item_code: str, alias: str) -> dict:
	item_alias = frappe.new_doc(ALIAS_DOCTYPE)
	item_alias.item = item_code
	item_alias.alias = alias
	item_alias.source = "Manual"
	item_alias.status = "Active"
	item_alias.insert()
	return format_alias(item_alias)


@frappe.whitelist(methods=["POST"])
def update_item_alias(name: str, status: str) -> dict:
	item_alias = frappe.get_doc(ALIAS_DOCTYPE, name)
	item_alias.status = status
	item_alias.save()
	return format_alias(item_alias)


@frappe.whitelist(methods=["POST"])
def remove_item_alias(name: str) -> None:
	frappe.delete_doc(ALIAS_DOCTYPE, name)


@frappe.whitelist(methods=["POST"])
def learn_alias(heard: str, item_code: str, voice_log: str | None = None) -> dict | None:
	pos_profile = get_voice_pos_profile()
	heard = " ".join(cstr(heard).split())
	if not heard:
		frappe.throw(_("Send the words that were heard."))
	if not frappe.db.exists("Item", {**get_sellable_item_filters(pos_profile), "name": item_code}):
		frappe.throw(_("{0} is not an item sold at the counter.").format(item_code), frappe.DoesNotExistError)
	if voice_log:
		save_correction(voice_log, heard, item_code)
	index = get_voice_lexicon(get_price_list(pos_profile), pos_profile)["index"]
	if not is_learnable(heard, index):
		return None
	return format_alias(save_heard_alias(heard, item_code))


@frappe.whitelist(methods=["POST"])
def confirm_voice_line(voice_log: str, heard: str, item_code: str) -> None:
	pos_profile = get_voice_pos_profile()
	heard = " ".join(cstr(heard).split())
	if not heard:
		frappe.throw(_("Send the words that were heard."))
	if not frappe.db.exists("Item", {**get_sellable_item_filters(pos_profile), "name": item_code}):
		frappe.throw(_("{0} is not an item sold at the counter.").format(item_code), frappe.DoesNotExistError)
	if frappe.db.get_value(VOICE_LOG_DOCTYPE, voice_log, "user") != frappe.session.user:
		frappe.throw(_("This recording is not yours."), frappe.PermissionError)
	save_correction(voice_log, heard, item_code, "confirmed")
	index = get_voice_lexicon(get_price_list(pos_profile), pos_profile)["index"]
	if is_learnable(heard, index):
		save_heard_alias(heard, item_code, activate=True)


def is_learnable(heard: str, index: dict) -> bool:
	words = [word for word in normalize_text(heard).split() if word not in ("|", ",")]
	return (
		len(heard) <= MAX_ALIAS_LENGTH
		and bool(phonetic_key(heard))
		and not all(is_function_word(word, index) or is_number_token(word, index) for word in words)
	)


def save_heard_alias(heard: str, item_code: str, activate: bool = False):
	name = frappe.db.get_value(ALIAS_DOCTYPE, {"item": item_code, "normalized_alias": phonetic_key(heard)})
	if name:
		item_alias = frappe.get_doc(ALIAS_DOCTYPE, name, for_update=True)
		item_alias.times_heard = cint(item_alias.times_heard) + 1
	else:
		item_alias = frappe.new_doc(ALIAS_DOCTYPE)
		item_alias.item = item_code
		item_alias.alias = heard
		item_alias.source = "Cashier pick"
		item_alias.status = "Suggested"
		item_alias.times_heard = 1
	item_alias.last_heard = now_datetime()
	if item_alias.status == "Suggested" and (activate or item_alias.times_heard >= TIMES_HEARD_TO_ACTIVATE):
		item_alias.status = "Active"
	item_alias.save(ignore_permissions=True)
	return item_alias


def save_correction(voice_log: str, heard: str, item_code: str, kind: str = "picked"):
	log = frappe.db.get_value(VOICE_LOG_DOCTYPE, voice_log, ["user", "corrections"], as_dict=True)
	if not log or log.user != frappe.session.user:
		return
	corrections = frappe.parse_json(log.corrections or "[]")
	corrections.append({"heard": heard, "item_code": item_code, "kind": kind, "at": str(now_datetime())})
	frappe.db.set_value(
		VOICE_LOG_DOCTYPE, voice_log, "corrections", frappe.as_json(corrections), update_modified=False
	)


def format_alias(item_alias) -> dict:
	return {fieldname: item_alias.get(fieldname) for fieldname in ALIAS_FIELDS}


def get_voice_pos_profile():
	if not cint(get_pos_settings().enable_voice_billing):
		frappe.throw(
			_("Voice billing is off. Turn it on in Commera POS Settings."), title=_("Voice billing off")
		)
	pos_profile = get_pos_profile()
	frappe.has_permission("Quotation", "create", throw=True)
	return pos_profile


def new_voice_log(pos_profile, shift, bill: str | None):
	voice_log = frappe.new_doc(VOICE_LOG_DOCTYPE)
	voice_log.user = frappe.session.user
	voice_log.pos_profile = pos_profile.name
	voice_log.pos_opening_entry = shift.name
	voice_log.bill = bill or None
	return voice_log


def save_voice_log(voice_log, content: bytes, fieldname: str, extension: str):
	voice_log.insert(ignore_permissions=True)
	attachment = frappe.new_doc("File")
	attachment.file_name = f"{voice_log.name}.{extension}"
	attachment.content = content
	attachment.is_private = 1
	attachment.attached_to_doctype = VOICE_LOG_DOCTYPE
	attachment.attached_to_name = voice_log.name
	attachment.attached_to_field = fieldname
	attachment.insert(ignore_permissions=True)
	voice_log.db_set(fieldname, attachment.file_url)


def read_lines(transcript: str, catalog: dict, pos_profile) -> tuple[list[dict], dict | None]:
	if not transcript:
		return [], None
	parsed_lines = parse_order(transcript, catalog["lexicon"], catalog["index"])["lines"]
	return price_lines(transcript, drop_not_sold(parsed_lines, catalog["index"])[0], catalog, pos_profile)


def price_lines(
	transcript: str, parsed_lines: list[dict], catalog: dict, pos_profile, reasons: dict = PICK_REASONS
) -> tuple[list[dict], dict | None]:
	checked = check_bill({"lines": parsed_lines}, catalog["index"])
	parsed_lines, ai_call = resolve_unsure_lines(
		transcript,
		checked["lines"],
		catalog,
		get_ai_models(),
		cint(get_pos_settings().ai_send_full_catalogue),
	)
	item_codes = list({line["item_code"] for line in parsed_lines if line["item_code"]})
	items = (
		frappe.get_all(
			"Item",
			filters={**get_sellable_item_filters(pos_profile), "name": ["in", item_codes]},
			fields=["name", "stock_uom", "sales_uom"],
		)
		if item_codes
		else []
	)
	units_map = get_item_units_map(items, get_price_list(pos_profile)) if items else {}
	allow_rate_change = cint(pos_profile.allow_rate_change)
	return [
		format_line(line, units_map, catalog, allow_rate_change, reasons) for line in parsed_lines
	], ai_call


@frappe.whitelist(methods=["POST"])
def mark_not_sold(phrase: str) -> None:
	pos_profile = get_voice_pos_profile()
	index = get_voice_lexicon(get_price_list(pos_profile), pos_profile)["index"]
	# "2 kg वीम बार" is stored as "वीम बार", so the same name matches at any quantity
	phrase = item_words(cstr(phrase), index)[:MAX_ALIAS_LENGTH]
	if not phonetic_key(phrase):
		frappe.throw(_("Send the name to skip."))
	if frappe.db.exists(NOT_SOLD_DOCTYPE, {"normalized_phrase": phonetic_key(phrase)}):
		return
	not_sold = frappe.new_doc(NOT_SOLD_DOCTYPE)
	not_sold.phrase = phrase
	not_sold.added_by = frappe.session.user
	not_sold.insert(ignore_permissions=True)


def drop_not_sold(lines: list[dict], index: dict) -> tuple[list[dict], list[str]]:
	not_sold_keys = set(frappe.get_all(NOT_SOLD_DOCTYPE, pluck="normalized_phrase"))
	if not not_sold_keys:
		return lines, []
	kept, skipped = [], []
	for line in lines:
		is_guess = not line["item_code"] or line.get("resolved_by") == "ai"
		if is_guess and phonetic_key(item_words(line["heard"], index)) in not_sold_keys:
			skipped.append(line["heard"])
		else:
			kept.append(line)
	return kept, skipped


def item_words(heard: str, index: dict) -> str:
	return " ".join(
		word
		for word in normalize_text(heard).split()
		if word not in ("|", ",") and not is_function_word(word, index) and not is_number_token(word, index)
	)


def get_photo_models() -> list[str]:
	settings = get_pos_settings()
	models = [model for model in (settings.photo_model, settings.photo_fallback_model) if model]
	if not models:
		frappe.throw(
			_("Set a photo model in Commera POS Settings to read list photos."),
			title=_("List photos not set up"),
		)
	return models


def get_ai_models() -> list[str]:
	settings = get_pos_settings()
	if not cint(settings.enable_ai_resolution):
		return []
	return [model for model in (settings.ai_model, settings.ai_fallback_model) if model]


def add_ai_call(voice_log, ai_call: dict | None):
	if not ai_call:
		return
	voice_log.ai_model = ai_call.get("model")
	voice_log.ai_rows_changed = ai_call["rows_changed"]
	voice_log.ai_latency_seconds = ai_call.get("latency_seconds")
	voice_log.ai_cost_inr = ai_call.get("cost_inr")
	voice_log.ai_call = frappe.as_json(ai_call)


def format_line(
	line: dict, units_map: dict, catalog: dict, allow_rate_change: int, reason_texts: dict = PICK_REASONS
) -> dict:
	spoken_rate = flt(line["rate"]) if line.get("rate_spoken") else None
	item_units = units_map.get(line["item_code"])
	reasons = (
		[reason_texts[line["reason"]].format(heard=line["heard"], item_name=line.get("item_name") or "")]
		if line.get("reason")
		else []
	)
	if item_units:
		item_code, uom, qty = line["item_code"], line["uom"], flt(line["qty"])
		unit = next((unit for unit in item_units["uoms"] if unit["uom"] == uom), None)
		if not unit:
			unit = next(unit for unit in item_units["uoms"] if unit["uom"] == item_units["stock_uom"])
			uom = unit["uom"]
		list_rate = unit["rate"]
		rate = spoken_rate if spoken_rate is not None and allow_rate_change else list_rate
		reasons += get_qty_reasons(line, qty, unit)
		if spoken_rate is not None and abs(spoken_rate - list_rate) >= RATE_DIFFERENCE_TO_FLAG:
			reason = f"Spoken rate {format_rupees(spoken_rate)} differs from list {format_rupees(list_rate)}"
			if line.get("suggested_rate"):
				reason += f" — did they say {format_rupees(line['suggested_rate'])}?"
			reasons.append(reason)
	else:
		item_code, rate = None, None
		uom = spoken_uom(line["uom"], {"uoms": catalog["uoms"]}) if line["uom"] else None
		qty = convert_quantity({"value": flt(line["qty"]), "unit": line["uom"]}, uom or "")[0]

	return {
		"item_code": item_code,
		"item_name": line["item_name"] if item_code else None,
		"uom": uom,
		"qty": qty,
		"rate": rate,
		"spoken_rate": spoken_rate,
		"amber": bool(line.get("amber") or reasons),
		"reasons": reasons,
		"heard": line["heard"],
		"suggestions": line.get("suggestions") or [],
		"resolved_by": line.get("resolved_by"),
	}


def get_qty_reasons(line: dict, qty: float, unit: dict) -> list[str]:
	reasons = []
	check_item = {"uom": unit["uom"], "rate": unit["rate"]}
	if qty_problem(qty, check_item):
		if qty <= 0:
			reason = "Quantity is zero"
		elif qty > max_plausible_qty(check_item):
			reason = "Quantity looks high"
		elif qty < MIN_QTY_BY_UOM.get(unit["uom"], 0):
			reason = "Quantity looks low"
		else:
			reason = f"Quantity must be a whole number of {unit['uom']}"
		suggested_qty = line.get("suggested_qty")
		if suggested_qty:
			is_quarter_kg = suggested_qty == 0.25 and unit["uom"] == "Kg"
			reason += (
				f": did you mean {QUARTER_KG_HINT if is_quarter_kg else f'{suggested_qty:g} {unit["uom"]}'}?"
			)
		reasons.append(reason)
	if unit["must_be_whole_number"] and qty != cint(qty):
		reason = f"Quantity must be a whole number of {unit['uom']}"
		if reason not in reasons:
			reasons.append(reason)
	return reasons


def format_rupees(value: float) -> str:
	value = flt(value, 2)
	return f"₹{value:,.0f}" if value == int(value) else f"₹{value:,.2f}"
