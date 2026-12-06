import time

import frappe
from frappe.flow.lib.model import litellm_route, resolve_provider_credentials
from frappe.utils.data import cstr, flt

from commera_pos.voice.checks import check_bill
from commera_pos.voice.parser import (
	fuzzy_extract,
	get_pack_grams,
	is_function_word,
	is_number_token,
	list_rate,
	normalize_text,
	phonetic_key,
)

MAX_CANDIDATES = 8
FUZZY_LIMIT = 20
MIN_FUZZY_SCORE = 60
MIN_FUZZY_KEY_LENGTH = 3
TIMEOUT_SECONDS = 6
REASONING_EFFORT = "low"
USD_TO_INR = 88
ACTIONS = ("set", "remove", "unsure")
AI_REASONS = {
	"ai_picked": "AI picked this for “{heard}”, check it",
	"ai_remove": "AI thinks “{heard}” is not an item, remove it if so",
}
SYSTEM_PROMPT = """You help a cashier in an Indian grocery (kirana) shop. A speech recogniser wrote down a spoken Hindi/Hinglish order and a rule parser turned it into bill rows.
Rows marked "sure" are correct. Never change them.
Rows marked "unsure" need a decision. Answer for every unsure row, using its key (row_N):
- "set": the customer ordered one of that row's candidates here. Give its item_code, the qty and the uom.
- "remove": nothing was ordered here (a greeting, a misheard word, or a repeat of another row).
- "unsure": the transcript does not let you decide. Prefer this over a guess.

Rules:
- item_code must be one of that row's candidates. uom must be one of that item's units.
- qty is in the chosen uom. 250 ग्राम = 0.25 Kg. पाव = 0.25, आधा = 0.5, डेढ़ = 1.5, ढाई = 2.5, साढ़े N = N + 0.5, सवा N = N + 0.25, पौने N = N - 0.25, दर्जन = 12.
- "N रुपये का/की X" is an amount of money: qty = N / rate.
- A spoken pack size (500 ग्राम, 1 किलो) on a packed item names the pack: pick the candidate with that pack size and qty 1.
- If no qty was said, qty = 1. Packet and Nos quantities are whole numbers.
- The recogniser mishears similar-sounding words. Use the whole transcript and common sense about what a household buys.
- For "remove" and "unsure", send item_code "", qty 0 and uom "".
Return JSON only."""


class ResolutionError(Exception):
	pass


def resolve_unsure_lines(
	transcript: str, lines: list[dict], catalog: dict, models: list[str]
) -> tuple[list[dict], dict | None]:
	if not models:
		return lines, None
	index = catalog["index"]
	candidates = {row: get_candidates(line, index) for row, line in enumerate(lines) if line.get("amber")}
	candidates = {row: item_codes for row, item_codes in candidates.items() if item_codes}
	if not candidates:
		return lines, None

	messages = build_messages(transcript, lines, candidates, index)
	schema = build_schema(candidates, index)
	errors = []
	for model in models:
		try:
			response = call_model(model, messages, schema)
			resolutions = parse_resolutions(response["content"])
		except Exception as error:
			errors.append(f"{model}: {cstr(error)[:500]}")
			continue
		resolved_lines, stats = apply_resolutions(lines, resolutions, candidates, index)
		return resolved_lines, {
			**{key: value for key, value in response.items() if key != "content"},
			"fallback": model != models[0],
			"rows_sent": len(candidates),
			"rows_changed": stats["set"] + stats["remove"],
			"stats": stats,
			"resolutions": resolutions,
			"errors": errors,
		}

	frappe.log_error(title="Voice billing AI resolution failed", message="\n".join(errors))
	return lines, {"model": None, "rows_sent": len(candidates), "rows_changed": 0, "errors": errors}


def get_candidates(line: dict, index: dict) -> list[str]:
	item_codes = [suggestion["item_code"] for suggestion in line.get("suggestions") or []]
	if line.get("item_code"):
		item_codes.insert(0, line["item_code"])
	words = [
		word
		for word in normalize_text(line.get("heard") or "").split()
		if word not in ("|", ",", "/")
		and not is_function_word(word, index)
		and not is_number_token(word, index)
	]
	key = phonetic_key(" ".join(words))
	if len(key.replace(" ", "")) >= MIN_FUZZY_KEY_LENGTH:
		for choice, score in fuzzy_extract(key, list(index["item_keys"]), limit=FUZZY_LIMIT):
			if score >= MIN_FUZZY_SCORE:
				item_codes += sorted(index["item_keys"][choice]["items"])
	return [item_code for item_code in dict.fromkeys(item_codes) if item_code in index["items"]][
		:MAX_CANDIDATES
	]


def build_messages(transcript: str, lines: list[dict], candidates: dict, index: dict) -> list[dict]:
	order = {
		"transcript": transcript,
		"rows": [
			{
				"row": f"row_{row}",
				"status": "unsure" if row in candidates else "sure",
				"heard": line.get("heard"),
				"item": line.get("item_name"),
				"qty": line.get("qty"),
				"uom": line.get("uom"),
				"rate": line.get("rate"),
				**({"why_unsure": "; ".join(line.get("flag_reasons") or [])} if row in candidates else {}),
				**(
					{"candidates": [describe_item(index["items"][code]) for code in candidates[row]]}
					if row in candidates
					else {}
				),
			}
			for row, line in enumerate(lines)
		],
	}
	return [
		{"role": "system", "content": SYSTEM_PROMPT},
		{"role": "user", "content": "Order:\n" + frappe.as_json(order, indent=None, ensure_ascii=False)},
	]


def describe_item(item: dict) -> dict:
	description = {
		"item_code": item["item_code"],
		"item_name": item["item_name"],
		"units": [{"uom": uom, "rate": list_rate(item, uom)} for uom in item["uoms"]],
	}
	pack_grams = get_pack_grams(item["item_name"])
	if pack_grams:
		description["pack_grams"] = pack_grams
	return description


def build_schema(candidates: dict, index: dict) -> dict:
	rows = {}
	for row, item_codes in candidates.items():
		uoms = sorted({uom for code in item_codes for uom in index["items"][code]["uoms"]})
		rows[f"row_{row}"] = {
			"type": "object",
			"properties": {
				"action": {"type": "string", "enum": list(ACTIONS)},
				"item_code": {"type": "string", "enum": [*item_codes, ""]},
				"qty": {"type": "number"},
				"uom": {"type": "string", "enum": [*uoms, ""]},
			},
			"required": ["action", "item_code", "qty", "uom"],
			"additionalProperties": False,
		}
	return {
		"type": "object",
		"properties": {
			"rows": {
				"type": "object",
				"properties": rows,
				"required": list(rows),
				"additionalProperties": False,
			}
		},
		"required": ["rows"],
		"additionalProperties": False,
	}


def call_model(model: str, messages: list[dict], schema: dict) -> dict:
	import litellm

	provider = litellm.get_llm_provider(model)[1]
	credentials = resolve_provider_credentials(model)
	if not credentials.get("api_key"):
		raise ResolutionError(f"No enabled Flow Provider with a key for {model}")
	model_id, api_base = litellm_route(model, credentials.get("base_url"))
	started = time.monotonic()
	response = litellm.completion(
		model=model_id,
		messages=messages,
		api_key=credentials["api_key"],
		api_base=api_base,
		temperature=0,
		timeout=TIMEOUT_SECONDS,
		num_retries=0,
		reasoning_effort=REASONING_EFFORT,
		drop_params=True,
		response_format={
			"type": "json_schema",
			"json_schema": {"name": "unsure_rows", "schema": schema, "strict": True},
		},
		**({"extra_body": {"usage": {"include": True}}} if provider == "openrouter" else {}),
	)
	latency = time.monotonic() - started
	usage = response.usage
	cost_usd = flt(getattr(usage, "cost", None) or (response._hidden_params or {}).get("response_cost"))
	return {
		"model": model,
		"provider": provider,
		"content": response.choices[0].message.content or "",
		"latency_seconds": flt(latency, 3),
		"prompt_tokens": getattr(usage, "prompt_tokens", 0),
		"completion_tokens": getattr(usage, "completion_tokens", 0),
		"cost_usd": cost_usd,
		"cost_inr": flt(cost_usd * USD_TO_INR, 6),
	}


def parse_resolutions(content: str) -> dict:
	text = cstr(content).strip()
	data = frappe.parse_json(text[text.find("{") : text.rfind("}") + 1])
	rows = data.get("rows") if isinstance(data, dict) else None
	if not isinstance(rows, dict):
		raise ResolutionError("The model did not return rows")
	return rows


def apply_resolutions(
	lines: list[dict], resolutions: dict, candidates: dict, index: dict
) -> tuple[list[dict], dict]:
	taken = {
		(line["item_code"], line["uom"])
		for row, line in enumerate(lines)
		if row not in candidates and line.get("item_code")
	}
	stats = dict.fromkeys(("set", "remove", "unsure", "invalid", "same"), 0)
	resolved_lines = []
	for row, line in enumerate(lines):
		if row not in candidates:
			resolved_lines.append(line)
			continue
		status, resolved_line = resolve_line(
			line, resolutions.get(f"row_{row}"), candidates[row], index, taken
		)
		stats[status] += 1
		if status == "set":
			taken.add((resolved_line["item_code"], resolved_line["uom"]))
		resolved_lines.append(resolved_line or line)
	return resolved_lines, stats


def resolve_line(
	line: dict, resolution, item_codes: list[str], index: dict, taken: set
) -> tuple[str, dict | None]:
	if not isinstance(resolution, dict) or resolution.get("action") not in ("set", "remove"):
		return "unsure", None
	if resolution["action"] == "remove":
		return "remove", mark_ai(line, "ai_remove")

	item_code, uom = resolution.get("item_code"), resolution.get("uom")
	qty = resolution.get("qty")
	if item_code not in item_codes or not isinstance(qty, int | float) or isinstance(qty, bool):
		return "invalid", None
	item = index["items"][item_code]
	qty = flt(qty, 3)
	if uom not in item["uoms"] or qty <= 0 or (item_code, uom) in taken:
		return "invalid", None
	if (item_code, uom, qty) == (line.get("item_code"), line.get("uom"), flt(line.get("qty"), 3)):
		return "same", None

	rate = flt(line["rate"]) if line.get("rate_spoken") and flt(line.get("rate")) else list_rate(item, uom)
	resolved_line = {
		key: value
		for key, value in line.items()
		if key not in ("rule_flagged", "suggested_qty", "suggested_rate")
	}
	resolved_line.update(
		item_code=item_code,
		item_name=item["item_name"],
		qty=qty,
		uom=uom,
		rate=rate,
		amount=flt(qty * rate, 2),
		confidence=0.0,
		qty_spoken=True,
	)
	checked_line = check_bill({"lines": [mark_ai(resolved_line, "ai_picked")]}, index)["lines"][0]
	return "set", checked_line


def mark_ai(line: dict, reason: str) -> dict:
	return dict(
		line,
		amber=True,
		reason=reason,
		resolved_by="ai",
		flag_reasons=[AI_REASONS[reason].format(heard=line.get("heard") or "")],
	)
