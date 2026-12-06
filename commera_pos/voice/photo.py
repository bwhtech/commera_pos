import base64
from io import BytesIO

import frappe
from frappe import _
from frappe.utils.data import cstr, flt
from PIL import Image, UnidentifiedImageError

from commera_pos.voice.parser import is_function_word, is_number_token, normalize_text, parse_order
from commera_pos.voice.resolver import call_model

MAX_PHOTO_BYTES = 5 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
TIMEOUT_SECONDS = 40
NO_UNIT = "none"
GRAMS_PER_PAV = 250
UNITS = ("kg", "g", "l", "ml", "pav", "packet", "piece", "set", "box", "dozen", NO_UNIT)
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
- qty is the number written. unit is one of: kg, g, l, ml, pav, packet, piece, set, box, dozen, none.
  कि/किलो/kg → kg, ग्रा/ग्राम/gm → g, पाव → pav, पैकेट → packet, सेट → set, पेटी → box, लीटर/ली → l. ½ or 1/2 is 0.5.
- If no quantity is written, qty is null and unit is none.
- In a column, a quantity sits on the same ruled line as its item; if the writing drifts, keep the order:
  the Nth quantity belongs to the Nth item.
- Skip crossed-out or ticked-off lines, page numbers, dates and headers.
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


def read_photo_rows(photo_bytes: bytes, content_type: str, models: list[str]) -> tuple[list[dict], dict]:
	image_url = f"data:{content_type};base64,{base64.b64encode(photo_bytes).decode()}"
	messages = [
		{"role": "system", "content": SYSTEM_PROMPT},
		{"role": "user", "content": [{"type": "image_url", "image_url": {"url": image_url}}]},
	]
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


def build_schema() -> dict:
	row = {
		"type": "object",
		"properties": {
			"text": {"type": "string"},
			"qty": {"type": ["number", "null"]},
			"unit": {"type": "string", "enum": list(UNITS)},
			"unsure": {"type": "boolean"},
			"reason": {"type": "string"},
		},
		"required": ["text", "qty", "unit", "unsure", "reason"],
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
	if row["unit"] == "pav":
		return f"{row['qty'] * GRAMS_PER_PAV:g} ग्राम {row['text']}"
	unit_word = UNIT_WORDS.get(row["unit"])
	return f"{row['qty']:g} {unit_word} {row['text']}" if unit_word else f"{row['qty']:g} {row['text']}"


def parse_photo_rows(rows: list[dict], catalog: dict) -> list[dict]:
	lines = []
	for row in rows:
		line = parse_row(row, catalog)
		if not line:
			continue
		if not line.get("reason"):
			if line["item_code"] and is_partial_match(line["heard"], row["text"], catalog["index"]):
				line["reason"] = "photo_partial"
			elif row["qty"] is None:
				line["reason"] = "photo_no_qty"
			elif row["unsure"]:
				line["reason"] = "photo_unsure"
		lines.append(dict(line, heard=row["text"]))
	return lines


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
