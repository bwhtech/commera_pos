import frappe
from frappe.utils import add_days, cint, cstr, flt, now_datetime

from commera_pos.context import SETTINGS_DOCTYPE

VOICE_LOG_DOCTYPE = "Commera POS Voice Log"
FINAL_LINE_FIELDS = ("item_code", "item_name", "uom", "qty", "rate")
HEARD_LINE_FIELDS = ("heard", "item_code", "item_name", "uom", "qty", "rate")
QTY_PRECISION = 6
AUDIO_DELETE_BATCH = 1000
DEFAULT_AUDIO_RETENTION_DAYS = 90


def save_billed_lines(quotation_name: str, sales_invoice):
	savepoint = "commera_pos_voice_review"
	frappe.db.savepoint(savepoint)
	try:
		compare_voice_logs(quotation_name, sales_invoice)
	except Exception:
		frappe.db.rollback(save_point=savepoint)
		frappe.log_error(
			title=f"Voice log comparison failed for {quotation_name}",
			reference_doctype="Quotation",
			reference_name=quotation_name,
		)


def compare_voice_logs(quotation_name: str, sales_invoice):
	voice_logs = frappe.get_all(
		VOICE_LOG_DOCTYPE,
		filters={"bill": quotation_name},
		fields=["name", "lines", "corrections"],
		order_by="creation asc",
	)
	if not voice_logs:
		return

	final_lines = [
		{fieldname: get_final_value(item, fieldname) for fieldname in FINAL_LINE_FIELDS}
		for item in sales_invoice.items
	]
	matched_final = set()
	comparisons = [
		mark_confirmed(
			compare_lines(get_heard_lines(voice_log.lines), final_lines, matched_final, get_picks(voice_log)),
			get_confirmations(voice_log),
		)
		for voice_log in voice_logs
	]
	comparisons[-1] += [
		format_comparison("added_by_hand", None, final_line)
		for index, final_line in enumerate(final_lines)
		if index not in matched_final
	]

	final_lines_json = frappe.as_json(final_lines)
	for voice_log, comparison in zip(voice_logs, comparisons, strict=True):
		frappe.db.set_value(
			VOICE_LOG_DOCTYPE,
			voice_log.name,
			{
				"sales_invoice": sales_invoice.name,
				"final_lines": final_lines_json,
				"comparison": frappe.as_json(comparison),
				"status": "Billed"
				if all(row["kind"] == "kept" or row.get("confirmed") for row in comparison)
				else "Needs review",
			},
			update_modified=False,
		)


def get_final_value(item, fieldname: str):
	return flt(item.get(fieldname)) if fieldname in ("qty", "rate") else item.get(fieldname)


def get_heard_lines(lines_json: str | None) -> list[dict]:
	heard_lines = []
	by_item_unit = {}
	for line in frappe.parse_json(lines_json or "[]") or []:
		heard_line = {fieldname: line.get(fieldname) for fieldname in HEARD_LINE_FIELDS}
		heard_line["qty"] = flt(heard_line["qty"])
		key = (heard_line["item_code"], heard_line["uom"])
		if heard_line["item_code"] and key in by_item_unit:
			by_item_unit[key]["qty"] = flt(by_item_unit[key]["qty"] + heard_line["qty"], QTY_PRECISION)
			continue
		if heard_line["item_code"]:
			by_item_unit[key] = heard_line
		heard_lines.append(heard_line)
	return heard_lines


def get_picks(voice_log) -> dict[str, str]:
	return {
		normalize_heard(correction.get("heard")): correction.get("item_code")
		for correction in frappe.parse_json(voice_log.corrections or "[]") or []
	}


def get_confirmations(voice_log) -> set[tuple[str, str]]:
	return {
		(normalize_heard(correction.get("heard")), correction.get("item_code"))
		for correction in frappe.parse_json(voice_log.corrections or "[]") or []
		if correction.get("kind") == "confirmed"
	}


def mark_confirmed(comparison: list[dict], confirmations: set[tuple[str, str]]) -> list[dict]:
	for row in comparison:
		if row["heard"] and row["billed"]:
			row["confirmed"] = (
				normalize_heard(row["heard"]["heard"]),
				row["billed"]["item_code"],
			) in confirmations
	return comparison


def normalize_heard(heard: str | None) -> str:
	return " ".join(cstr(heard).split())


def compare_lines(
	heard_lines: list[dict], final_lines: list[dict], matched_final: set, picks: dict[str, str]
) -> list[dict]:
	comparison = [None] * len(heard_lines)
	for same_unit in (True, False):
		for position, heard_line in enumerate(heard_lines):
			if comparison[position] or not heard_line["item_code"]:
				continue
			index = find_final_line(
				final_lines,
				matched_final,
				lambda final_line, heard_line=heard_line, same_unit=same_unit: (
					final_line["item_code"] == heard_line["item_code"]
					and (not same_unit or final_line["uom"] == heard_line["uom"])
				),
			)
			if index is None:
				continue
			matched_final.add(index)
			final_line = final_lines[index]
			if not same_unit:
				kind = "unit_changed"
			elif flt(final_line["qty"], QTY_PRECISION) == flt(heard_line["qty"], QTY_PRECISION):
				kind = "kept"
			else:
				kind = "qty_changed"
			comparison[position] = format_comparison(kind, heard_line, final_line)

	for position, heard_line in enumerate(heard_lines):
		if comparison[position]:
			continue
		picked_item = picks.get(normalize_heard(heard_line["heard"]))
		index = (
			find_final_line(
				final_lines, matched_final, lambda final_line: final_line["item_code"] == picked_item
			)
			if picked_item
			else None
		)
		if index is None and position < len(final_lines) and position not in matched_final:
			index = position
		if index is None:
			comparison[position] = format_comparison("removed", heard_line, None)
			continue
		matched_final.add(index)
		comparison[position] = format_comparison("item_swapped", heard_line, final_lines[index])
	return comparison


def find_final_line(final_lines: list[dict], matched_final: set, matches) -> int | None:
	return next(
		(
			index
			for index, final_line in enumerate(final_lines)
			if index not in matched_final and matches(final_line)
		),
		None,
	)


def format_comparison(kind: str, heard_line: dict | None, final_line: dict | None) -> dict:
	return {"kind": kind, "heard": heard_line, "billed": final_line}


def delete_old_voice_audio():
	retention_days = cint(frappe.db.get_single_value(SETTINGS_DOCTYPE, "voice_audio_retention_days"))
	if retention_days <= 0:
		return

	voice_logs = frappe.get_all(
		VOICE_LOG_DOCTYPE,
		filters={"creation": ["<", add_days(now_datetime(), -retention_days)]},
		or_filters={"audio": ["is", "set"], "photo": ["is", "set"]},
		pluck="name",
		order_by="creation asc",
		limit=AUDIO_DELETE_BATCH,
	)
	if not voice_logs:
		return

	files_by_log = {}
	for file in frappe.get_all(
		"File",
		filters={"attached_to_doctype": VOICE_LOG_DOCTYPE, "attached_to_name": ["in", voice_logs]},
		fields=["name", "attached_to_name"],
	):
		files_by_log.setdefault(file.attached_to_name, []).append(file.name)

	for voice_log in voice_logs:
		delete_voice_audio(voice_log, files_by_log.get(voice_log, []))


def delete_voice_audio(voice_log: str, file_names: list[str]):
	savepoint = "commera_pos_voice_audio"
	frappe.db.savepoint(savepoint)
	try:
		frappe.db.set_value(
			VOICE_LOG_DOCTYPE,
			voice_log,
			{"audio": None, "photo": None, "audio_deleted_on": now_datetime()},
			update_modified=False,
		)
		for file_name in file_names:
			frappe.delete_doc("File", file_name, ignore_permissions=True)
	except Exception:
		frappe.db.rollback(save_point=savepoint)
		frappe.log_error(
			title=f"Voice recording of {voice_log} could not be deleted",
			reference_doctype=VOICE_LOG_DOCTYPE,
			reference_name=voice_log,
		)


def add_audio_retention_default():
	if "voice_audio_retention_days" not in frappe.db.get_singles_dict(SETTINGS_DOCTYPE):
		frappe.db.set_single_value(
			SETTINGS_DOCTYPE, "voice_audio_retention_days", DEFAULT_AUDIO_RETENTION_DAYS
		)
