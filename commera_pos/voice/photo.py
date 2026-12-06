import base64
from io import BytesIO

import frappe
from frappe import _
from frappe.utils.data import cstr, flt
from PIL import Image, UnidentifiedImageError

from commera_pos.voice.parser import (
	fit_quantity,
	is_function_word,
	is_number_token,
	list_rate,
	normalize_text,
	parse_order,
	parse_quantity,
)
from commera_pos.voice.resolver import CATALOGUE_HEADING, call_model

MAX_PHOTO_BYTES = 5 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
TIMEOUT_SECONDS = 40
NO_UNIT = "none"
UNITS = ("kg", "g", "l", "ml", "packet", "piece", "set", "box", "dozen", NO_UNIT)
UNIT_WORDS = {
	"kg": "किलो",
	"g": "ग्राम",
	"l": "लीटर",
	"ml": "ml",
	"packet": "पैकेट",
	"piece": "पीस",
	"set": "पीस",
	"box": "पेटी",
	"dozen": "दर्जन",
}
SYSTEM_PROMPT = """You read photos of handwritten shopping lists that customers bring to an Indian grocery (kirana) shop.
Write every item on the list as one row. Return JSON only.

Rules:
- Read every column: the whole left column top to bottom, then the next column.
- "text" is the item name in the script it was written in (usually Devanagari). Do not translate it to English.
  Expand short forms: पा० → पाउडर. A ditto mark (—॥—, ", ॥) repeats the word(s) from the line above.
- Two items joined by "+" become two rows with the same quantity.
- qty is the number written. unit is one of: kg, g, l, ml, packet, piece, set, box, dozen, none.
  कि/किलो/kg → kg, ग्रा/ग्राम/gm → g, पैकेट → packet, सेट → set, पेटी → box, लीटर/ली → l. ½ or 1/2 is 0.5.
  पाव is 250 g: write "1 पाव" as qty 250, unit g, and "½ पाव" as qty 125, unit g.
- If no quantity is written, qty is null and unit is none.
- In a column, a quantity sits on the same ruled line as its item; if the writing drifts, keep the order:
  the Nth quantity belongs to the Nth item.
- Skip crossed-out or ticked-off lines, page numbers, dates and headers.
- item_code is the catalogue item the row asks for, copied exactly from the catalogue. Match the written name
  against each item's item_name and other names, allowing for spelling, Hindi/English and short forms.
  If no catalogue item is that product, item_code is "". Do not pick a different product that is merely
  similar (चावल is not आटा, घी is not तेल). A different size or brand of the same product is fine.
- text is only the item name, without the quantity, as written, whatever item_code you pick.
- unsure is true when you are not confident about the item or its quantity; say why in reason, else reason is ""."""


class PhotoReadingError(frappe.ValidationError):
	pass


def validate_photo(photo_bytes: bytes, content_type: str):
	if not photo_bytes:
		frappe.throw(_("The photo is empty."), title=_("No photo"))
	if content_type not in PHOTO_TYPES:
		frappe.throw(_("Send the list as a JPEG, PNG or WebP photo."), title=_("Unsupported photo"))
	if len(photo_bytes) > MAX_PHOTO_BYTES:
		frappe.throw(
			_("The photo is larger than {0} MB.").format(MAX_PHOTO_BYTES // (1024 * 1024)),
			title=_("Photo too large"),
		)
	try:
		Image.open(BytesIO(photo_bytes)).verify()
	except (UnidentifiedImageError, OSError, SyntaxError):
		frappe.throw(_("The photo could not be opened. Take it again."), title=_("Unreadable photo"))


def read_photo_rows(
	photo_bytes: bytes, content_type: str, models: list[str], catalog_items: list[dict]
) -> tuple[list[dict], dict]:
	messages = build_messages(photo_bytes, content_type, catalog_items)
	errors = []
	for model in models:
		try:
			response = call_model(model, messages, build_schema(), timeout=TIMEOUT_SECONDS)
			rows = clean_rows(parse_rows(response["content"]))
		except Exception as error:
			errors.append(f"{model}: {cstr(error)[:500]}")
			continue
		call = {key: value for key, value in response.items() if key != "content"}
		return rows, {**call, "fallback": model != models[0], "rows": rows, "errors": errors}

	frappe.log_error(title="Photo list reading failed", message="\n".join(errors))
	frappe.throw(
		_("Could not read the photo. Try again, or add the items by hand."),
		PhotoReadingError,
		title=_("Photo not read"),
	)


def build_messages(photo_bytes: bytes, content_type: str, catalog_items: list[dict]) -> list[dict]:
	image_url = f"data:{content_type};base64,{base64.b64encode(photo_bytes).decode()}"
	return [
		{"role": "system", "content": SYSTEM_PROMPT},
		{"role": "system", "content": format_catalogue(catalog_items)},
		{"role": "user", "content": [{"type": "image_url", "image_url": {"url": image_url}}]},
	]


def format_catalogue(catalog_items: list[dict]) -> str:
	catalogue = [
		{
			"item_code": item["item_code"],
			"item_name": item["item_name"],
			**({"other_names": sorted(set(item["aliases"]))} if item["aliases"] else {}),
		}
		for item in sorted(catalog_items, key=lambda item: item["item_code"])
	]
	return CATALOGUE_HEADING + "\n".join(
		frappe.as_json(item, indent=None, ensure_ascii=False) for item in catalogue
	)


def build_schema() -> dict:
	row = {
		"type": "object",
		"properties": {
			"text": {"type": "string"},
			"item_code": {"type": "string"},
			"qty": {"type": ["number", "null"]},
			"unit": {"type": "string", "enum": list(UNITS)},
			"unsure": {"type": "boolean"},
			"reason": {"type": "string"},
		},
		"required": ["text", "item_code", "qty", "unit", "unsure", "reason"],
		"additionalProperties": False,
	}
	return {
		"type": "object",
		"properties": {"rows": {"type": "array", "items": row}},
		"required": ["rows"],
		"additionalProperties": False,
	}


def parse_rows(content: str) -> list:
	text = cstr(content).strip()
	data = frappe.parse_json(text[text.find("{") : text.rfind("}") + 1])
	rows = data.get("rows") if isinstance(data, dict) else None
	if not isinstance(rows, list):
		raise PhotoReadingError("The model did not return rows")
	return rows


def clean_rows(rows: list) -> list[dict]:
	cleaned = []
	for row in rows:
		if not isinstance(row, dict) or not cstr(row.get("text")).strip():
			continue
		qty = flt(row.get("qty")) if row.get("qty") is not None else None
		unit = row.get("unit") if row.get("unit") in UNITS else NO_UNIT
		cleaned.append(
			{
				"text": cstr(row["text"]).strip(),
				"item_code": cstr(row.get("item_code")).strip(),
				"qty": qty if qty and qty > 0 else None,
				"unit": unit if qty else NO_UNIT,
				"unsure": bool(row.get("unsure")),
				"reason": cstr(row.get("reason")).strip(),
			}
		)
	return cleaned


def format_row_text(row: dict) -> str:
	if row["qty"] is None:
		return row["text"]
	unit_word = UNIT_WORDS.get(row["unit"])
	return f"{row['qty']:g} {unit_word} {row['text']}" if unit_word else f"{row['qty']:g} {row['text']}"


def parse_photo_rows(rows: list[dict], catalog: dict) -> list[dict]:
	lines = []
	for row in rows:
		line = parse_row(row, catalog)
		if line and not line.get("reason"):
			if line["item_code"] and is_partial_match(line["heard"], row["text"], catalog["index"]):
				line["reason"] = "photo_partial"
			elif row["qty"] is None:
				line["reason"] = "photo_no_qty"
			elif row["unsure"]:
				line["reason"] = "photo_unsure"
		model_item = catalog["index"]["items"].get(row.get("item_code"))
		if model_item and model_item["item_code"] != (line or {}).get("item_code"):
			line = build_model_line(row, model_item, catalog["index"])
		if line:
			lines.append(dict(line, heard=row["text"]))
	return lines


def build_model_line(row: dict, item: dict, index: dict) -> dict:
	quantity = parse_quantity(format_row_text(dict(row, text="")), index) if row["qty"] is not None else None
	uom, qty, qty_spoken = fit_quantity(quantity, item)[:3]
	rate = list_rate(item, uom)
	return {
		"item_code": item["item_code"],
		"item_name": item["item_name"],
		"qty": qty,
		"uom": uom,
		"rate": rate,
		"amount": flt(qty * rate, 2),
		"heard": row["text"],
		"confidence": 0.0,
		"qty_spoken": qty_spoken,
		"rate_spoken": False,
		"amber": True,
		"reason": "photo_ai_picked",
		"resolved_by": "ai",
		"suggestions": [],
		"flag_reasons": [],
	}


def is_partial_match(heard: str, text: str, index: dict) -> bool:
	# a row is one whole item, so "बादाम पिस्ता" matching an item on "पिस्ता" alone is a guess
	heard_words = set(normalize_text(heard).split())
	return any(
		word not in heard_words
		for word in normalize_text(text).split()
		if not is_function_word(word, index) and not is_number_token(word, index)
	)


def parse_row(row: dict, catalog: dict) -> dict | None:
	parsed = parse_order(format_row_text(row), catalog["lexicon"], catalog["index"])["lines"]
	if len(parsed) <= 1:
		return parsed[0] if parsed else None
	# one row is one item, but the parser can split a name it only half knows ("धुली" + "उड़द दाल");
	# keep the matched part and parse it again so the written quantity lands on it
	picked = next(
		(line for line in parsed if line["item_code"] and not line.get("reason")),
		next((line for line in parsed if line["item_code"]), parsed[0]),
	)
	if picked is parsed[0]:
		return picked
	reparsed = parse_order(
		format_row_text(dict(row, text=picked["heard"])), catalog["lexicon"], catalog["index"]
	)["lines"]
	return reparsed[0] if len(reparsed) == 1 else picked
