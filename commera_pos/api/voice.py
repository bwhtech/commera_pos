import time

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt

from commera_pos.api.catalog import SELLABLE_ITEM_FILTERS, get_item_units_map, get_price_list
from commera_pos.api.shift import get_required_shift
from commera_pos.context import get_pos_profile, get_pos_settings
from commera_pos.voice.catalog import get_voice_catalog
from commera_pos.voice.checks import MIN_QTY_BY_UOM, check_bill, max_plausible_qty, qty_problem
from commera_pos.voice.parser import convert_quantity, parse_order, spoken_uom
from commera_pos.voice.speech import SpeechServiceError, transcribe

VOICE_LOG_DOCTYPE = "Commera POS Voice Log"
MAX_TEXT_LENGTH = 2000
RATE_DIFFERENCE_TO_FLAG = 1
QUARTER_KG_HINT = "पाव (250 g)"
PICK_REASONS = {
	"ambiguous": "Heard '{heard}' — more than one item fits, pick one",
	"low_confidence": "Heard '{heard}' — not sure which item, pick one",
	"qty_without_item": "Heard '{heard}' — no item name, pick one",
	"alone_before_first_qty": "Heard '{heard}' on its own — may be a greeting, remove it if so",
}


@frappe.whitelist(methods=["POST"])
def read_order(recorded_seconds: float | None = None) -> dict:
	pos_profile = get_voice_pos_profile()
	shift = get_required_shift(pos_profile)
	audio = frappe.request.files.get("audio") if frappe.request else None
	if not audio:
		frappe.throw(_("Send the recording as an audio file named audio."), title=_("No audio"))
	audio_bytes = audio.read()
	catalog = get_voice_catalog(get_price_list(pos_profile))

	voice_log = frappe.new_doc(VOICE_LOG_DOCTYPE)
	voice_log.user = frappe.session.user
	voice_log.pos_profile = pos_profile.name
	voice_log.pos_opening_entry = shift.name
	voice_log.recorded_seconds = flt(recorded_seconds, 3) or None
	started = time.monotonic()
	try:
		speech = transcribe(audio_bytes, "order.wav", catalog["keyterms"])
	except SpeechServiceError as error:
		voice_log.latency_seconds = flt(time.monotonic() - started, 3)
		voice_log.error = cstr(error)
		save_voice_log(voice_log, audio_bytes)
		frappe.db.commit()
		raise

	lines = read_lines(speech["transcript"], catalog, pos_profile)
	voice_log.latency_seconds = flt(time.monotonic() - started, 3)
	voice_log.sent_seconds = speech["seconds"]
	voice_log.cost_inr = speech["cost_inr"]
	voice_log.request_id = speech["request_id"]
	voice_log.transcript = speech["transcript"]
	voice_log.lines = frappe.as_json(lines)
	save_voice_log(voice_log, audio_bytes)
	return {"transcript": speech["transcript"], "voice_log": voice_log.name, "lines": lines}


@frappe.whitelist()
def parse_order_text(text: str) -> dict:
	pos_profile = get_voice_pos_profile()
	text = cstr(text).strip()[:MAX_TEXT_LENGTH]
	if not text:
		frappe.throw(_("Type the order first."))
	catalog = get_voice_catalog(get_price_list(pos_profile))
	return {"transcript": text, "voice_log": None, "lines": read_lines(text, catalog, pos_profile)}


def get_voice_pos_profile():
	if not cint(get_pos_settings().enable_voice_billing):
		frappe.throw(
			_("Voice billing is off. Turn it on in Commera POS Settings."), title=_("Voice billing off")
		)
	pos_profile = get_pos_profile()
	frappe.has_permission("Quotation", "create", throw=True)
	return pos_profile


def save_voice_log(voice_log, audio_bytes: bytes):
	voice_log.insert(ignore_permissions=True)
	audio_file = frappe.new_doc("File")
	audio_file.file_name = f"{voice_log.name}.wav"
	audio_file.content = audio_bytes
	audio_file.is_private = 1
	audio_file.attached_to_doctype = VOICE_LOG_DOCTYPE
	audio_file.attached_to_name = voice_log.name
	audio_file.attached_to_field = "audio"
	audio_file.insert(ignore_permissions=True)
	voice_log.db_set("audio", audio_file.file_url)


def read_lines(transcript: str, catalog: dict, pos_profile) -> list[dict]:
	if not transcript:
		return []
	parsed = check_bill(parse_order(transcript, catalog["lexicon"], catalog["index"]), catalog["index"])
	item_codes = list({line["item_code"] for line in parsed["lines"] if line["item_code"]})
	items = (
		frappe.get_all(
			"Item",
			filters={**SELLABLE_ITEM_FILTERS, "name": ["in", item_codes]},
			fields=["name", "stock_uom", "sales_uom"],
		)
		if item_codes
		else []
	)
	units_map = get_item_units_map(items, get_price_list(pos_profile)) if items else {}
	allow_rate_change = cint(pos_profile.allow_rate_change)
	return [format_line(line, units_map, catalog, allow_rate_change) for line in parsed["lines"]]


def format_line(line: dict, units_map: dict, catalog: dict, allow_rate_change: int) -> dict:
	spoken_rate = flt(line["rate"]) if line.get("rate_spoken") else None
	item_units = units_map.get(line["item_code"])
	reasons = [PICK_REASONS[line["reason"]].format(heard=line["heard"])] if line.get("reason") else []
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
