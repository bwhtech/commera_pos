import time

import frappe
from frappe.flow.lib.model import litellm_route, resolve_provider_credentials
from frappe.utils.data import cint, cstr, flt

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
TIMEOUT_SECONDS_PER_ROW = 0.5
MAX_TIMEOUT_SECONDS = 30
REASONING_EFFORT = "low"
MAX_OUTPUT_TOKENS = 4096
USD_TO_INR = 88
ACTIONS = ("set", "remove", "unsure")
AI_REASONS = {
	"ai_picked": "AI picked this for “{heard}”, check it",
	"ai_remove": "AI thinks “{heard}” is not an item, remove it if so",
}
SYSTEM_PROMPT = """You help a cashier in an Indian grocery (kirana) shop. A speech recogniser wrote down a spoken Hindi/Hinglish order and a rule parser turned it into bill rows.
Rows marked "sure" are correct. Never change them.
Rows marked "unsure" need a decision. Answer for every unsure row, using its key (row_N):
{set_rule}
- "remove": nothing was ordered here (a greeting, a misheard word, or a repeat of another row).
- "unsure": the transcript does not let you decide. Prefer this over a guess.

Rules:
{item_rule}
- qty is in the chosen uom. 250 ग्राम = 0.25 Kg. पाव = 0.25, आधा = 0.5, डेढ़ = 1.5, ढाई = 2.5, साढ़े N = N + 0.5, सवा N = N + 0.25, पौने N = N - 0.25, दर्जन = 12.
- "N रुपये का/की X" is an amount of money: qty = N / rate.
- A spoken pack size (500 ग्राम, 1 किलो) on a packed item names the pack: pick the candidate with that pack size and qty 1.
- If no qty was said, qty = 1. Packet and Nos quantities are whole numbers.
- The recogniser mishears similar-sounding words. Use the whole transcript and common sense about what a household buys.
- For "remove" and "unsure", send item_code "", qty 0 and uom "".
Return JSON only."""
SHORTLIST_RULES = {
	"set_rule": '- "set": the customer ordered one of that row\'s candidates here. Give its item_code, the qty and '
	"the uom.",
	"item_rule": "- item_code must be one of that row's candidates. uom must be one of that item's units.",
}
CATALOGUE_RULES = {
	"set_rule": '- "set": the customer ordered a catalogue item here. Give its item_code, the qty and the uom.',
	"item_rule": "- item_code must be an item_code from the catalogue. A row's candidates are the closest matches "
	"by sound: prefer them unless the transcript clearly names another catalogue item. uom must be one of that "
	"item's units.",
}
CATALOGUE_HEADING = "Catalogue: every item the shop sells, with the other names customers use for it.\n"


class ResolutionError(Exception):
	pass


def resolve_unsure_lines(
	transcript: str,
	lines: list[dict],
	catalog: dict,
	models: list[str],
	send_full_catalogue: bool = False,
) -> tuple[list[dict], dict | None]:
	if not models:
		return lines, None
	index = catalog["index"]
	shortlists = {
		row: get_candidates(line, index)
		for row, line in enumerate(lines)
		if line.get("amber") and line.get("resolved_by") != "ai"
	}
	if not send_full_catalogue:
		shortlists = {row: item_codes for row, item_codes in shortlists.items() if item_codes}
	if not shortlists:
		return lines, None

	if send_full_catalogue:
		item_codes = list(index["items"])
		candidates = {row: item_codes for row in shortlists}
		messages = build_catalogue_messages(transcript, lines, shortlists, index)
		schema = build_catalogue_schema(index)
	else:
		candidates = shortlists
		messages = build_messages(transcript, lines, candidates, index)
		schema = build_schema(candidates, index)
	timeout = min(TIMEOUT_SECONDS + TIMEOUT_SECONDS_PER_ROW * len(candidates), MAX_TIMEOUT_SECONDS)
	errors = []
	for model in models:
		try:
			response = call_model(model, messages, schema, timeout=timeout)
			resolutions = parse_resolutions(response["content"])
		except Exception as error:
			errors.append(f"{model}: {cstr(error)[:500]}")
			continue
		resolved_lines, stats = apply_resolutions(lines, resolutions, candidates, index)
		return resolved_lines, {
			**{key: value for key, value in response.items() if key != "content"},
			"fallback": model != models[0],
			"full_catalogue": bool(send_full_catalogue),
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
	rows = describe_rows(lines, candidates, lambda item_code: describe_item(index["items"][item_code]))
	return [
		{"role": "system", "content": SYSTEM_PROMPT.format(**SHORTLIST_RULES)},
		{"role": "user", "content": format_order(transcript, rows)},
	]


def build_catalogue_messages(transcript: str, lines: list[dict], shortlists: dict, index: dict) -> list[dict]:
	catalogue = [describe_catalogue_item(item) for item in index["items"].values()]
	return [
		{"role": "system", "content": SYSTEM_PROMPT.format(**CATALOGUE_RULES)},
		{
			"role": "system",
			"content": CATALOGUE_HEADING + frappe.as_json(catalogue, indent=None, ensure_ascii=False),
		},
		{"role": "user", "content": format_order(transcript, describe_rows(lines, shortlists, str))},
	]


def describe_rows(lines: list[dict], candidates: dict, describe_candidate) -> list[dict]:
	return [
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
				{"candidates": [describe_candidate(code) for code in candidates[row]]}
				if row in candidates
				else {}
			),
		}
		for row, line in enumerate(lines)
	]


def format_order(transcript: str, rows: list[dict]) -> str:
	order = {"transcript": transcript, "rows": rows}
	return "Order:\n" + frappe.as_json(order, indent=None, ensure_ascii=False)


def describe_catalogue_item(item: dict) -> dict:
	description = describe_item(item)
	other_names = list(
		dict.fromkeys(form["text"] for form in item.get("spoken_forms") or [] if form["kind"] != "name")
	)
	if other_names:
		description["other_names"] = other_names
	return description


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


def build_catalogue_schema(index: dict) -> dict:
	uoms = sorted({uom for item in index["items"].values() for uom in item["uoms"]})
	row_schema = {
		"type": "object",
		"properties": {
			"row": {"type": "string"},
			"action": {"type": "string", "enum": list(ACTIONS)},
			"item_code": {"type": "string", "enum": [*index["items"], ""]},
			"qty": {"type": "number"},
			"uom": {"type": "string", "enum": [*uoms, ""]},
		},
		"required": ["row", "action", "item_code", "qty", "uom"],
		"additionalProperties": False,
	}
	return {
		"type": "object",
		"properties": {"rows": {"type": "array", "items": row_schema}},
		"required": ["rows"],
		"additionalProperties": False,
	}


def call_model(model: str, messages: list[dict], schema: dict, timeout: int = TIMEOUT_SECONDS) -> dict:
	import litellm

	provider = litellm.get_llm_provider(model)[1]
	credentials = resolve_provider_credentials(model)
	if not credentials.get("api_key"):
		raise ResolutionError(f"No enabled Flow Provider with a key for {model}")
	model_id, api_base = litellm_route(model, credentials.get("base_url"))
	started = time.monotonic()
	response = litellm.completion(
		model=model_id,
		api_key=credentials["api_key"],
		api_base=api_base,
		timeout=timeout,
		num_retries=0,
		drop_params=True,
		**get_provider_params(provider, messages, schema),
	)
	latency = time.monotonic() - started
	usage = response.usage
	prompt_details = getattr(usage, "prompt_tokens_details", None)
	cost_usd = flt(getattr(usage, "cost", None) or (response._hidden_params or {}).get("response_cost"))
	return {
		"model": model,
		"provider": provider,
		"content": response.choices[0].message.content or "",
		"latency_seconds": flt(latency, 3),
		"prompt_tokens": getattr(usage, "prompt_tokens", 0),
		"cached_tokens": cint(getattr(prompt_details, "cached_tokens", 0)),
		"cache_write_tokens": cint(
			getattr(usage, "cache_creation_input_tokens", 0)
			or getattr(prompt_details, "cache_write_tokens", 0)
		),
		"completion_tokens": getattr(usage, "completion_tokens", 0),
		"cost_usd": cost_usd,
		"cost_inr": flt(cost_usd * USD_TO_INR, 6),
	}


def get_provider_params(provider: str, messages: list[dict], schema: dict) -> dict:
	if provider == "anthropic":
		return {
			"messages": add_cache_control(messages),
			"max_tokens": MAX_OUTPUT_TOKENS,
			"output_config": {
				"effort": REASONING_EFFORT,
				"format": {"type": "json_schema", "schema": schema},
			},
		}
	return {
		"messages": add_cache_control(messages) if provider == "openrouter" else messages,
		"temperature": 0,
		"reasoning_effort": REASONING_EFFORT,
		"response_format": {
			"type": "json_schema",
			"json_schema": {"name": "unsure_rows", "schema": schema, "strict": True},
		},
		**({"extra_body": {"usage": {"include": True}}} if provider == "openrouter" else {}),
	}


def add_cache_control(messages: list[dict]) -> list[dict]:
	last_system = max(position for position, message in enumerate(messages) if message["role"] == "system")
	return [
		{
			**message,
			"content": [
				{
					"type": "text",
					"text": message["content"],
					**({"cache_control": {"type": "ephemeral"}} if position == last_system else {}),
				}
			],
		}
		if message["role"] == "system"
		else message
		for position, message in enumerate(messages)
	]


def parse_resolutions(content: str) -> dict:
	text = cstr(content).strip()
	data = frappe.parse_json(text[text.find("{") : text.rfind("}") + 1])
	rows = data.get("rows") if isinstance(data, dict) else None
	if isinstance(rows, list):
		rows = {row.get("row"): row for row in rows if isinstance(row, dict)}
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
