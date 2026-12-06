import re
import unicodedata

from frappe.utils.data import flt
from rapidfuzz import fuzz, process


def fuzzy_extract(query: str, choices: list[str], limit: int) -> list[tuple[str, float]]:
	return [
		(choice, score)
		for choice, score, _ in process.extract(query, choices, scorer=fuzz.ratio, limit=limit)
	]


CONSONANTS = {
	"क": "k",
	"ख": "kh",
	"ग": "g",
	"घ": "gh",
	"ङ": "n",
	"च": "ch",
	"छ": "chh",
	"ज": "j",
	"झ": "jh",
	"ञ": "n",
	"ट": "t",
	"ठ": "th",
	"ड": "d",
	"ढ": "dh",
	"ण": "n",
	"त": "t",
	"थ": "th",
	"द": "d",
	"ध": "dh",
	"न": "n",
	"प": "p",
	"फ": "ph",
	"ब": "b",
	"भ": "bh",
	"म": "m",
	"य": "y",
	"र": "r",
	"ल": "l",
	"व": "v",
	"श": "sh",
	"ष": "sh",
	"स": "s",
	"ह": "h",
	"ळ": "l",
}
NUKTA_CONSONANTS = {"क": "q", "ख": "kh", "ग": "g", "ज": "z", "ड": "d", "ढ": "dh", "फ": "f", "य": "y"}
INDEPENDENT_VOWELS = {
	"अ": "a",
	"आ": "aa",
	"इ": "i",
	"ई": "ee",
	"उ": "u",
	"ऊ": "oo",
	"ऋ": "ri",
	"ए": "e",
	"ऐ": "ai",
	"ओ": "o",
	"औ": "au",
	"ऑ": "o",
	"ऍ": "e",
}
VOWEL_SIGNS = {
	"ा": "aa",
	"ि": "i",
	"ी": "ee",
	"ु": "u",
	"ू": "oo",
	"ृ": "ri",
	"े": "e",
	"ै": "ai",
	"ो": "o",
	"ौ": "au",
	"ॉ": "o",
	"ॅ": "e",
}
NASALS = {"ं", "ँ"}
VIRAMA = "्"
NUKTA = "़"
DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
KEY_REPLACEMENTS = [
	("chh", "c"),
	("ch", "c"),
	("sh", "s"),
	("ph", "f"),
	("kh", "k"),
	("gh", "g"),
	("th", "t"),
	("dh", "d"),
	("bh", "b"),
	("jh", "j"),
	("rh", "r"),
	("ck", "k"),
	("q", "k"),
	("x", "ks"),
	("w", "v"),
	("z", "j"),
	("aa", "a"),
	("ee", "i"),
	("ii", "i"),
	("oo", "u"),
	("uu", "u"),
	("ai", "e"),
	("ei", "e"),
	("au", "o"),
	("ou", "o"),
]
MASS_VOLUME_UOMS = {"kg", "litre"}
UNIT_DIMENSION = {
	"kg": "mass",
	"g": "mass",
	"litre": "mass",
	"ml": "mass",
	"packet": "count",
	"nos": "count",
	"dozen": "count",
	"bag": "count",
	"box": "count",
}
UNIT_UOM_NAMES = {
	"kg": ("kg",),
	"g": ("kg", "gram", "gm", "g"),
	"litre": ("litre", "liter", "ltr", "l"),
	"ml": ("litre", "liter", "ml"),
	"packet": ("packet", "pack", "pkt"),
	"nos": ("nos", "pcs", "piece", "unit"),
	"bag": ("bag",),
	"box": ("box",),
}
FUZZY_THRESHOLD = 82
FUZZY_MARGIN = 6
DEFAULT_RESOLVED_CONFIDENCE = 0.8
PICK_REASONS = {
	"ambiguous": "heard “{heard}”; more than one item fits, pick one",
	"low_confidence": "heard “{heard}”; not sure which item this is, pick one",
	"qty_without_item": "heard “{heard}”; no item name recognised, pick one",
	"alone_before_first_qty": "heard “{heard}” on its own before the first quantity; may be a greeting",
	"pack_size_mismatch": "heard “{heard}”; the spoken size does not match this pack, check it",
}

PACK_SIZE_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*(kg|kgs|g|gm|gms|gram|grams|l|ltr|litre|liter|ml)\b", re.I)
GRAMS_PER_PACK_UNIT = {"kg": 1000, "kgs": 1000, "l": 1000, "ltr": 1000, "litre": 1000, "liter": 1000}
GRAMS_PER_SPOKEN_UNIT = {"kg": 1000, "g": 1, "litre": 1000, "ml": 1}


def is_devanagari(text: str) -> bool:
	return any("ऀ" <= character <= "ॿ" for character in text)


def script_of(text: str) -> str:
	return "deva" if is_devanagari(text) else "latin"


def transliterate_devanagari(word: str) -> str:
	phonemes = []
	characters = unicodedata.normalize("NFC", word)
	index = 0
	while index < len(characters):
		character = characters[index]
		next_character = characters[index + 1] if index + 1 < len(characters) else ""
		if character in CONSONANTS:
			sound = CONSONANTS[character]
			if next_character == NUKTA:
				sound = NUKTA_CONSONANTS.get(character, sound)
				index += 1
			phonemes.append(["C", sound, False])
			phonemes.append(["V", "a", True])
		elif character in VOWEL_SIGNS:
			if phonemes and phonemes[-1][0] == "V" and phonemes[-1][2]:
				phonemes.pop()
			phonemes.append(["V", VOWEL_SIGNS[character], False])
		elif character == VIRAMA:
			if phonemes and phonemes[-1][0] == "V" and phonemes[-1][2]:
				phonemes.pop()
		elif character in NASALS:
			if phonemes and phonemes[-1][0] == "V":
				phonemes[-1][2] = False
			phonemes.append(["C", "n", False])
		elif character == "\u0903":
			phonemes.append(["C", "h", False])
		elif character in INDEPENDENT_VOWELS:
			phonemes.append(["V", INDEPENDENT_VOWELS[character], False])
		elif character.isascii() and character.isalnum():
			phonemes.append(["C", character.lower(), False])
		index += 1
	return "".join(phoneme[1] for phoneme in delete_schwas(phonemes))


def delete_schwas(phonemes: list[list]) -> list[list]:
	if len(phonemes) > 2 and phonemes[-1][0] == "V" and phonemes[-1][2]:
		phonemes = phonemes[:-1]
	for position in range(len(phonemes) - 2, 1, -1):
		phoneme = phonemes[position]
		if not (phoneme[0] == "V" and phoneme[2]):
			continue
		if position + 2 >= len(phonemes):
			continue
		previous_is_vowel_consonant = phonemes[position - 1][0] == "C" and phonemes[position - 2][0] == "V"
		next_is_consonant_vowel = phonemes[position + 1][0] == "C" and phonemes[position + 2][0] == "V"
		if previous_is_vowel_consonant and next_is_consonant_vowel:
			del phonemes[position]
	return phonemes


def word_key(word: str) -> str:
	if is_devanagari(word):
		word = transliterate_devanagari(word)
	word = re.sub(r"[^a-z0-9]", "", word.lower())
	word = re.sub(r"c(?!h)", "k", word)
	for source, target in KEY_REPLACEMENTS:
		word = word.replace(source, target)
	word = re.sub(r"(.)\1+", r"\1", word)
	if len(word) > 2 and word.endswith(("a", "h")):
		word = word[:-1]
	return word


def phonetic_key(text: str) -> str:
	return " ".join(key for key in (word_key(word) for word in normalize_text(text).split()) if key)


def word_norm(word: str) -> str:
	return unicodedata.normalize("NFC", word).replace(NUKTA, "").replace("ँ", "ं").lower()


def normalize_text(text: str) -> str:
	text = unicodedata.normalize("NFC", text or "").translate(DEVANAGARI_DIGITS).lower()
	text = text.replace("½", " 0.5 ").replace("¼", " 0.25 ").replace("¾", " 0.75 ")
	# Cloud STT writes "₹25 किलो"; spoken order is "25 रुपये किलो", which is what binds the rate.
	text = re.sub(r"(?:₹|\brs\.?)\s*(\d+(?:[.,]\d+)*)", r"\1 ₹", text)
	text = text.replace("₹", " ₹ ").replace("rs.", " rs ")
	text = re.sub(r"(\d)\s*/\s*(\d)", r"\1/\2", text)
	text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
	text = re.sub(r"(?<!\d)\.|\.(?!\d)|[।॥!?;:\n]", " | ", text)
	text = text.replace(",", " , ")
	text = re.sub(r"(\d)([^\d\s./,|])", r"\1 \2", text)
	text = re.sub(r"([^\d\s./,|])(\d)", r"\1 \2", text)
	text = re.sub("[-_'\"()\\[\\]{}\u2018\u2019\u201c\u201d]", " ", text)
	return text


def build_index(lexicon: dict) -> dict:
	items_by_code = {item["item_code"]: item for item in lexicon["items"]}
	item_keys = {}

	def add_key(key: str, item_codes: list[str], is_brand: bool, default: str | None) -> None:
		entry = item_keys.setdefault(key, {"items": set(), "brand": True, "default": None})
		entry["items"].update(item_codes)
		entry["brand"] = entry["brand"] and is_brand
		entry["default"] = entry["default"] or default

	for item in lexicon["items"]:
		for form in item["spoken_forms"]:
			add_key(form["key"], [item["item_code"]], form["kind"] == "brand", None)
	for generic in lexicon.get("generic", []):
		for form in generic["forms"]:
			add_key(form["key"], generic["items"], generic.get("brand", False), generic.get("default"))

	def norm_set(words) -> set:
		return {word_norm(word) for word in words}

	unit_lookup = {}
	for unit, words in lexicon["unit_words"].items():
		for word in words:
			unit_lookup[word_norm(word)] = unit

	function_words = (
		norm_set(lexicon["filler_words"])
		| norm_set(lexicon["connector_words"])
		| norm_set(lexicon["separator_words"])
		| norm_set(lexicon["pack_price_words"])
		| norm_set(lexicon["rate_words"])
		| norm_set(lexicon["number_words"])
		| set(unit_lookup)
	)
	return {
		"items": items_by_code,
		"item_keys": item_keys,
		"max_ngram": max((len(key.split()) for key in item_keys), default=1),
		"fuzzy_choices": list(item_keys)
		+ sorted({word_key(word) for word in function_words if word_key(word)}),
		"function_keys": {word_key(word) for word in function_words if word_key(word)},
		"numbers": {word_norm(word): value for word, value in lexicon["number_words"].items()},
		"fractions": {word_norm(word): value for word, value in lexicon["fraction_words"].items()},
		"prefixes": {word_norm(word): value for word, value in lexicon["fraction_prefixes"].items()},
		"multipliers": {word_norm(word): value for word, value in lexicon["multipliers"].items()},
		"quarters": norm_set(lexicon["quarter_words"]),
		"units": unit_lookup,
		"rate_words": norm_set(lexicon["rate_words"]),
		"per_words": norm_set(lexicon["per_words"]),
		"connectors": norm_set(lexicon["connector_words"]),
		"pack_price": norm_set(lexicon["pack_price_words"]),
		"separators": norm_set(lexicon["separator_words"]),
		"fillers": norm_set(lexicon["filler_words"]),
	}


def parse_order(text: str, lexicon: dict, index: dict | None = None) -> dict:
	index = index or build_index(lexicon)
	words = normalize_text(text).split()
	tagged = tag_items(words, index)
	elements = build_elements(tagged, index)
	mentions = merge_mentions(elements, index)
	attach_quantities(mentions, index["items"])
	attach_rates(mentions)
	flag_leading_mention(mentions)
	return build_lines(mentions, index)


def tag_items(words: list[str], index: dict) -> list[dict]:
	tagged = []
	position = 0
	while position < len(words):
		match = None
		for size in range(min(index["max_ngram"], len(words) - position), 0, -1):
			span = words[position : position + size]
			if size == 1 and (is_function_word(span[0], index) or is_number_token(span[0], index)):
				break
			if any(word in ("|", ",") for word in span):
				continue
			key = phonetic_key(" ".join(span))
			entry = index["item_keys"].get(key)
			if entry:
				match = {
					"type": "item",
					"entry": entry,
					"heard": " ".join(span),
					"confidence": 1.0,
					"size": size,
				}
				break
		if match:
			tagged.append(match)
			position += match["size"]
		else:
			tagged.append({"type": "word", "word": words[position]})
			position += 1
	return tagged


def is_function_word(word: str, index: dict) -> bool:
	norm = word_norm(word)
	return (
		norm in index["fillers"]
		or norm in index["connectors"]
		or norm in index["separators"]
		or norm in index["units"]
		or norm in index["rate_words"]
		or norm in index["pack_price"]
		or norm in index["quarters"]
		or norm in index["per_words"]
	)


def is_number_token(word: str, index: dict) -> bool:
	norm = word_norm(word)
	return (
		bool(re.fullmatch(r"\d+(\.\d+)?|\d+/\d+", norm))
		or norm in index["numbers"]
		or norm in index["fractions"]
		or norm in index["prefixes"]
		or norm in index["multipliers"]
	)


def token_norm(token: dict | None) -> str:
	return word_norm(token["word"]) if token and token["type"] == "word" else ""


def digit_value(norm: str) -> float | None:
	if re.fullmatch(r"\d+(\.\d+)?", norm):
		return flt(norm)
	if re.fullmatch(r"\d+/\d+", norm):
		numerator, denominator = norm.split("/")
		return flt(numerator) / flt(denominator) if flt(denominator) else None
	return None


def read_number(tagged: list[dict], position: int, index: dict) -> tuple[float | None, int]:
	start = position
	prefix = index["prefixes"].get(token_norm(tagged[position]) if position < len(tagged) else "")
	if prefix is not None:
		position += 1
	base = None
	norm = token_norm(tagged[position]) if position < len(tagged) else ""
	if digit_value(norm) is not None:
		base = digit_value(norm)
		position += 1
	elif norm in index["numbers"]:
		base = flt(index["numbers"][norm])
		position += 1
	elif norm in index["fractions"] and prefix is None:
		base = index["fractions"][norm]
		position += 1
	multiplier_norm = token_norm(tagged[position]) if position < len(tagged) else ""
	if multiplier_norm in index["multipliers"]:
		multiplier = index["multipliers"][multiplier_norm]
		position += 1
		if base is None:
			base = 1.0
		value = (base + (prefix or 0)) * multiplier
		remainder_norm = token_norm(tagged[position]) if position < len(tagged) else ""
		if remainder_norm in index["numbers"] and index["numbers"][remainder_norm] < multiplier:
			value += index["numbers"][remainder_norm]
			position += 1
		elif digit_value(remainder_norm) is not None and digit_value(remainder_norm) < multiplier:
			value += digit_value(remainder_norm)
			position += 1
		return value, position
	if base is None:
		if prefix is None:
			return None, start
		return {0.25: 1.25, -0.25: 0.75, 0.5: 0.5}[prefix], position
	return base + (prefix or 0), position


def next_meaningful(tagged: list[dict], position: int, index: dict) -> dict | None:
	while position < len(tagged):
		token = tagged[position]
		if token["type"] == "item":
			return token
		norm = token_norm(token)
		if norm not in index["fillers"] or norm in ("दो", "do"):
			return token
		position += 1
	return None


def is_spoken_two(tagged: list[dict], position: int, index: dict) -> bool:
	following = next_meaningful(tagged, position + 1, index)
	if following is None or token_norm(following) in ("|", ","):
		return follows_unquantified_item(tagged, position, index)
	if following["type"] == "item":
		return True
	norm = token_norm(following)
	return (
		norm in index["units"]
		or norm in index["multipliers"]
		or norm in index["quarters"]
		or norm in index["rate_words"]
		or norm in index["pack_price"]
		or is_number_token(following["word"], index)
	)


def follows_unquantified_item(tagged: list[dict], position: int, index: dict) -> bool:
	# "टाटा नमक दो, टाटा टी एक" lists a qty after the item; "चीनी दे दो" has a filler before दो.
	if position < 1 or tagged[position - 1]["type"] != "item":
		return False
	before_item = tagged[position - 2] if position >= 2 else None
	if before_item is None or before_item["type"] == "item":
		return True
	norm = token_norm(before_item)
	return not (
		is_number_token(before_item["word"], index) or norm in index["units"] or norm in index["quarters"]
	)


def build_elements(tagged: list[dict], index: dict) -> list[dict]:
	elements = []
	unknown_run = []
	position = 0

	def flush_unknown() -> None:
		if unknown_run:
			elements.extend(fuzzy_match_run(unknown_run, index))
			unknown_run.clear()

	while position < len(tagged):
		token = tagged[position]
		if token["type"] == "item":
			flush_unknown()
			elements.append({"type": "item", **token})
			position += 1
			continue

		norm = token_norm(token)
		if norm in ("|", ","):
			flush_unknown()
			elements.append({"type": "boundary", "hard": norm == "|"})
			position += 1
			continue

		if norm in index["separators"]:
			flush_unknown()
			elements.append({"type": "boundary", "hard": False})
			position += 1
			continue

		if norm in index["rate_words"] and position + 1 < len(tagged):
			value, after = read_number(tagged, position + 1, index)
			if value is not None:
				flush_unknown()
				rate, after = read_rate_tail(tagged, after, index, value)
				elements.append(rate)
				position = after
				continue

		if is_number_token(token["word"], index) and not (
			norm in ("दो", "do") and not is_spoken_two(tagged, position, index)
		):
			value, after = read_number(tagged, position, index)
			if value is not None:
				flush_unknown()
				following_norm = token_norm(tagged[after]) if after < len(tagged) else ""
				if following_norm in index["rate_words"]:
					rate, after = read_rate_tail(tagged, after + 1, index, value)
					elements.append(rate)
				elif following_norm in index["pack_price"]:
					elements.append(
						{
							"type": "rate",
							"value": value,
							"kind": "rate",
							"prefer_next": True,
							"per_unit": None,
						}
					)
					after += 1
				else:
					quantity, after = read_unit(tagged, after, index, value)
					elements.append(quantity)
				position = after
				continue

		if norm in index["quarters"]:
			flush_unknown()
			elements.append({"type": "qty", "value": 0.25, "unit": "kg"})
			position += 1
			if index["units"].get(token_norm(tagged[position]) if position < len(tagged) else "") == "kg":
				position += 1
			continue

		if norm in index["units"]:
			flush_unknown()
			quantity, position = read_unit(tagged, position, index, 1.0)
			elements.append(quantity)
			continue

		if norm in index["connectors"]:
			flush_unknown()
			elements.append({"type": "connector"})
			position += 1
			continue

		if norm in index["fillers"] or norm in index["pack_price"] or norm in index["per_words"]:
			flush_unknown()
			position += 1
			continue

		unknown_run.append(token["word"])
		position += 1

	flush_unknown()
	return elements


def read_unit(tagged: list[dict], position: int, index: dict, value: float) -> tuple[dict, int]:
	norm = token_norm(tagged[position]) if position < len(tagged) else ""
	if norm in index["quarters"]:
		return {"type": "qty", "value": value * 0.25, "unit": "kg"}, position + 1
	unit = index["units"].get(norm)
	if not unit:
		return {"type": "qty", "value": value, "unit": None}, position
	position += 1
	if unit == "dozen":
		return {"type": "qty", "value": value * 12, "unit": "nos"}, position
	return {"type": "qty", "value": value, "unit": unit}, position


def read_rate_tail(tagged: list[dict], position: int, index: dict, value: float) -> tuple[dict, int]:
	rate = {"type": "rate", "value": value, "kind": "rate", "prefer_next": False, "per_unit": None}
	norm = token_norm(tagged[position]) if position < len(tagged) else ""
	if norm in index["per_words"]:
		position += 1
		norm = token_norm(tagged[position]) if position < len(tagged) else ""
	if norm in index["units"] or norm in index["quarters"]:
		rate["per_unit"] = "kg" if norm in index["quarters"] else index["units"][norm]
		if norm in index["quarters"]:
			rate["value"] = value / 0.25
		elif rate["per_unit"] == "g":
			rate["per_unit"] = None
		position += 1
		norm = token_norm(tagged[position]) if position < len(tagged) else ""
		if norm in index["connectors"] or norm in index["pack_price"]:
			position += 1
		return rate, position
	if norm in index["pack_price"]:
		rate["prefer_next"] = True
		return rate, position + 1
	if norm in index["connectors"]:
		rate["kind"] = "amount"
		rate["prefer_next"] = True
		return rate, position + 1
	return rate, position


def fuzzy_match_run(words: list[str], index: dict) -> list[dict]:
	elements = []
	position = 0
	while position < len(words):
		matched = None
		for size in range(min(3, len(words) - position), 0, -1):
			heard = " ".join(words[position : position + size])
			result = fuzzy_lookup(heard, index)
			if result and result["type"] == "item":
				matched = result
				break
			if result and result["type"] == "unmatched" and size == 1:
				matched = result
		if matched:
			elements.append(matched)
			position += matched["size"]
		else:
			elements.append({"type": "unknown", "word": words[position]})
			position += 1
	return elements


def consonant_skeleton(key: str) -> str:
	return re.sub(r"[aeiou ]", "", key)


def skeleton_score(key: str, choice: str, score: float) -> float:
	# ASR vowel slips (besen/besan, sabudaana/saboodana) keep the consonants intact.
	skeleton = consonant_skeleton(key)
	if score >= 70 and len(skeleton) >= 3 and skeleton == consonant_skeleton(choice):
		return max(score, 92.0)
	return score


def fuzzy_lookup(heard: str, index: dict) -> dict | None:
	key = phonetic_key(heard)
	if len(key.replace(" ", "")) < 3:
		return None
	size = len(heard.split())
	candidates = sorted(
		(
			(choice, skeleton_score(key, choice, score))
			for choice, score in fuzzy_extract(key, index["fuzzy_choices"], limit=20)
		),
		key=lambda pair: pair[1],
		reverse=True,
	)
	best_by_target = []
	seen_targets = set()
	for choice, score in candidates:
		if choice in index["function_keys"] and choice not in index["item_keys"]:
			target = ("function",)
		else:
			target = tuple(sorted(index["item_keys"][choice]["items"]))
		if target in seen_targets:
			continue
		seen_targets.add(target)
		best_by_target.append((choice, score, target))
	if not best_by_target:
		return None
	best_choice, best_score, best_target = best_by_target[0]
	threshold = FUZZY_THRESHOLD + (8 if len(key) <= 4 else 0)
	if best_score < threshold or best_target == ("function",):
		if size == 1 and best_target != ("function",) and best_score >= threshold - 15:
			return {
				"type": "unmatched",
				"heard": heard,
				"reason": "low_confidence",
				"suggestions": list(best_target),
				"size": size,
			}
		return None
	runner_up = next((pair for pair in best_by_target[1:] if pair[2] != ("function",)), None)
	if runner_up and best_score - runner_up[1] < FUZZY_MARGIN and not set(runner_up[2]) & set(best_target):
		return {
			"type": "unmatched",
			"heard": heard,
			"reason": "ambiguous",
			"suggestions": list(best_target) + list(runner_up[2]),
			"size": size,
		}
	return {
		"type": "item",
		"entry": index["item_keys"][best_choice],
		"heard": heard,
		"confidence": round(best_score / 100, 2),
		"size": size,
	}


def merge_mentions(elements: list[dict], index: dict) -> list[dict]:
	merged = []
	for element in elements:
		if element["type"] == "unmatched":
			merged.append(
				{
					"type": "mention",
					"items": set(element["suggestions"]),
					"brand": False,
					"default": None,
					"heard": element["heard"],
					"confidence": 0.0,
					"qty": None,
					"rate": None,
					"amount": None,
					"unresolved": element["reason"],
				}
			)
			continue
		if element["type"] != "item":
			merged.append(element)
			continue
		mention = {
			"type": "mention",
			"items": set(element["entry"]["items"]),
			"brand": element["entry"]["brand"],
			"default": element["entry"]["default"],
			"heard": element["heard"],
			"confidence": element["confidence"],
			"qty": None,
			"rate": None,
			"amount": None,
		}
		previous_position = len(merged) - 1
		while previous_position >= 0 and merged[previous_position]["type"] == "connector":
			previous_position -= 1
		previous = merged[previous_position] if previous_position >= 0 else None
		if (
			previous
			and previous["type"] == "mention"
			and not previous.get("unresolved")
			and combine_mentions(previous, mention, index)
		):
			del merged[previous_position + 1 :]
			continue
		merged.append(mention)
	return merged


def combine_mentions(previous: dict, mention: dict, index: dict) -> bool:
	common = previous["items"] & mention["items"]
	joined = fuzzy_lookup(f"{previous['heard']} {mention['heard']}", index) if not common else None
	if (
		joined
		and joined["type"] == "item"
		and set(joined["entry"]["items"]) <= previous["items"] | mention["items"]
	):
		# "kabli chana": a fuzzy word plus an exact generic word that together name one item.
		common = set(joined["entry"]["items"])
	if common:
		previous["items"] = common
		previous["brand"] = previous["brand"] and mention["brand"]
		previous["default"] = previous["default"] if previous["default"] in common else mention["default"]
	elif previous["brand"] and not mention["brand"]:
		previous["items"] = mention["items"]
		previous["brand"] = False
		previous["default"] = mention["default"]
	elif mention["brand"] and not previous["brand"]:
		pass
	else:
		return False
	previous["heard"] = f"{previous['heard']} {mention['heard']}"
	previous["confidence"] = min(previous["confidence"], mention["confidence"])
	return True


def neighbour(elements: list[dict], position: int, step: int) -> tuple[dict | None, int | None, bool]:
	crossed_boundary = False
	position += step
	while 0 <= position < len(elements):
		element = elements[position]
		if element["type"] == "boundary":
			crossed_boundary = True
		elif element["type"] in ("mention", "qty"):
			return element, position, crossed_boundary
		position += step
	return None, None, crossed_boundary


def unit_fits(quantity: dict, mention: dict, items: dict) -> bool:
	if not quantity["unit"] or len(mention["items"]) != 1:
		return True
	if spoken_uom(quantity["unit"], items.get(next(iter(mention["items"])), {})):
		return True
	uom = items_uom(mention, items)
	item_dimension = "mass" if uom in MASS_VOLUME_UOMS else "count"
	return UNIT_DIMENSION[quantity["unit"]] == item_dimension


def spoken_uom(unit: str | None, item: dict) -> str | None:
	uoms_by_name = {uom.lower(): uom for uom in item.get("uoms") or [item.get("uom") or ""]}
	return next((uoms_by_name[name] for name in UNIT_UOM_NAMES.get(unit, ()) if name in uoms_by_name), None)


def list_rate(item: dict, uom: str) -> float:
	return flt(item.get("uom_rates", {}).get(uom, item["rate"]))


def items_uom(mention: dict, items: dict) -> str:
	item = items.get(next(iter(mention["items"])), {})
	return (item.get("uom") or "").lower()


def attach_quantities(elements: list[dict], items: dict) -> None:
	style_after = 0
	style_before = 0
	for position, element in enumerate(elements):
		if element["type"] != "qty":
			continue
		previous, _, boundary_before = neighbour(elements, position, -1)
		following, following_position, boundary_after = neighbour(elements, position, 1)
		previous_mention = (
			previous if previous and previous["type"] == "mention" and previous["qty"] is None else None
		)
		following_mention = (
			following if following and following["type"] == "mention" and following["qty"] is None else None
		)

		target = choose_quantity_target(
			elements,
			items,
			element,
			previous_mention,
			following_mention,
			following_position,
			boundary_before,
			boundary_after,
			style_after > style_before,
		)
		if target is None:
			element["orphan"] = True
			element["hint"] = nearby_unknown_words(elements, position)
			continue
		target["qty"] = element
		if target is previous_mention:
			style_after += 1
		else:
			style_before += 1


def nearby_unknown_words(elements: list[dict], position: int) -> str:
	words = []
	for step in (1, -1):
		cursor = position + step
		while 0 <= cursor < len(elements) and elements[cursor]["type"] == "unknown":
			words.append(elements[cursor]["word"])
			cursor += step
		if words:
			break
	return " ".join(words)


def choose_quantity_target(
	elements,
	items,
	quantity,
	previous_mention,
	following_mention,
	following_position,
	boundary_before,
	boundary_after,
	prefers_after,
):
	if not previous_mention or not following_mention:
		return previous_mention or following_mention
	previous_fits = unit_fits(quantity, previous_mention, items)
	following_fits = unit_fits(quantity, following_mention, items)
	if previous_fits != following_fits:
		return previous_mention if previous_fits else following_mention
	# "घिया, 5 किलो आटा, 2 किलो चीनी": a quantity cut off from the item before it by a comma and
	# touching the item after it opens that item's line, even when later lines also lead with a qty.
	if boundary_before and not boundary_after:
		return following_mention
	following_next, _, _ = neighbour(elements, following_position, 1)
	if following_next and following_next["type"] == "qty":
		return previous_mention
	if boundary_after and not boundary_before:
		return previous_mention
	return previous_mention if prefers_after else following_mention


def attach_rates(elements: list[dict]) -> None:
	for position, element in enumerate(elements):
		if element["type"] != "rate":
			continue
		previous_in_clause = find_mention_in_clause(elements, position, -1)
		next_in_clause = find_mention_in_clause(elements, position, 1)
		if element["prefer_next"]:
			target = next_in_clause or previous_in_clause
		else:
			target = previous_in_clause or next_in_clause
		if target is None:
			target = next(
				(candidate for candidate in reversed(elements[:position]) if candidate["type"] == "mention"),
				None,
			)
		if target is None:
			element["orphan"] = True
			continue
		if element["kind"] == "amount":
			target["amount"] = element["value"]
		else:
			target["rate"] = element["value"]


def flag_leading_mention(elements: list[dict]) -> None:
	# A misheard "भैया" (धनिया, घिया) opens the order as a lone item before the first quantity.
	spoken = [element for element in elements if element["type"] not in ("unknown", "connector")]
	if len(spoken) < 3 or spoken[0]["type"] != "mention" or spoken[1]["type"] != "boundary":
		return
	first = spoken[0]
	if first["qty"] is None and first["rate"] is None and first["amount"] is None:
		following = next((element for element in spoken[2:] if element["type"] in ("mention", "qty")), None)
		first["leading_alone"] = bool(following and following["type"] == "qty")


def find_mention_in_clause(elements: list[dict], position: int, step: int) -> dict | None:
	position += step
	while 0 <= position < len(elements):
		element = elements[position]
		if element["type"] == "boundary" or element["type"] == "rate":
			return None
		if element["type"] == "mention":
			return element
		position += step
	return None


def resolve_mention(mention: dict) -> tuple[str | None, float]:
	if mention.get("unresolved"):
		return None, 0.0
	if len(mention["items"]) == 1:
		return next(iter(mention["items"])), mention["confidence"]
	if mention["default"] and mention["default"] in mention["items"]:
		return mention["default"], min(mention["confidence"], DEFAULT_RESOLVED_CONFIDENCE)
	return None, 0.0


def convert_quantity(quantity: dict | None, uom: str) -> tuple[float, bool]:
	if not quantity:
		return 1.0, False
	value = quantity["value"]
	if quantity["unit"] in ("g", "ml") and uom.lower() in MASS_VOLUME_UOMS:
		value = value / 1000
	return round(value, 3), True


def build_lines(elements: list[dict], index: dict) -> dict:
	lines = []
	line_by_item = {}
	for element in elements:
		if element["type"] == "qty" and element.get("orphan"):
			heard = f"{format_quantity(element)} {element.get('hint', '')}".strip()
			lines.append(pick_line(heard, "qty_without_item", [], element, None, index))
			continue
		if element["type"] != "mention":
			continue

		item_code, confidence = resolve_mention(element)
		spoken_grams = get_spoken_grams(element["qty"])
		if not item_code and spoken_grams:
			sized_codes = [
				code
				for code in element["items"]
				if get_pack_grams(index["items"][code]["item_name"]) == spoken_grams
			]
			if len(sized_codes) == 1:
				item_code, confidence = sized_codes[0], 1.0
		if not item_code:
			reason = element.get("unresolved") or "ambiguous"
			item_codes = sorted(element["items"])
			lines.append(
				pick_line(element["heard"], reason, item_codes, element["qty"], element["rate"], index)
			)
			continue

		item = index["items"][item_code]
		uom, qty, qty_spoken, pack_size_mismatch = fit_quantity(element["qty"], item)
		rate = element["rate"] if element["rate"] is not None else list_rate(item, uom)
		if element["amount"] is not None and not qty_spoken and rate:
			qty, qty_spoken = round(element["amount"] / rate, 6), True

		existing = line_by_item.get((item_code, uom))
		if existing:
			if qty_spoken:
				existing["qty"] = qty if not existing["qty_spoken"] else round(existing["qty"] + qty, 6)
				existing["qty_spoken"] = True
			if element["rate"] is not None:
				existing["rate"] = rate
				existing["rate_spoken"] = True
			existing["heard"] = f"{existing['heard']} / {element['heard']}"
			existing["amount"] = round(existing["qty"] * existing["rate"], 2)
			continue

		line = {
			"item_code": item_code,
			"item_name": item["item_name"],
			"qty": qty,
			"uom": uom,
			"rate": rate,
			"amount": round(qty * rate, 2),
			"heard": element["heard"],
			"confidence": confidence,
			"qty_spoken": qty_spoken,
			"rate_spoken": element["rate"] is not None,
			"amber": False,
			"flag_reasons": [],
		}
		if element.get("leading_alone"):
			line.update(
				amber=True,
				reason="alone_before_first_qty",
				flag_reasons=[PICK_REASONS["alone_before_first_qty"].format(heard=element["heard"])],
			)
		elif pack_size_mismatch:
			line.update(
				amber=True,
				reason="pack_size_mismatch",
				flag_reasons=[PICK_REASONS["pack_size_mismatch"].format(heard=element["heard"])],
			)
		line_by_item[(item_code, uom)] = line
		lines.append(line)
	return {"lines": lines}


def parse_quantity(text: str, index: dict) -> dict | None:
	elements = build_elements(tag_items(normalize_text(text).split(), index), index)
	return next((element for element in elements if element["type"] == "qty"), None)


def fit_quantity(quantity: dict | None, item: dict) -> tuple[str, float, bool, bool]:
	uom = spoken_uom((quantity or {}).get("unit"), item) or item["uom"]
	qty, qty_spoken = convert_quantity(quantity, uom)
	spoken_grams = get_spoken_grams(quantity)
	pack_size_mismatch = False
	if spoken_grams and not spoken_uom(quantity["unit"], item):
		pack_grams = get_pack_grams(item["item_name"])
		if pack_grams:
			qty = 1.0
			pack_size_mismatch = pack_grams != spoken_grams
	return uom, qty, qty_spoken, pack_size_mismatch


def get_pack_grams(item_name: str) -> float | None:
	match = PACK_SIZE_PATTERN.search(item_name or "")
	if not match:
		return None
	return flt(match.group(1)) * GRAMS_PER_PACK_UNIT.get(match.group(2).lower(), 1)


def get_spoken_grams(quantity: dict | None) -> float | None:
	if not quantity or quantity.get("unit") not in GRAMS_PER_SPOKEN_UNIT:
		return None
	return flt(quantity["value"]) * GRAMS_PER_SPOKEN_UNIT[quantity["unit"]]


def pick_line(
	heard: str, reason: str, item_codes: list[str], quantity: dict | None, rate: float | None, index: dict
) -> dict:
	suggestions = suggestion_rows(item_codes, index)
	item = index["items"][suggestions[0]["item_code"]] if len(suggestions) == 1 else None
	unit = (quantity or {}).get("unit")
	uom = (spoken_uom(unit, item) or item["uom"]) if item else unit
	qty, qty_spoken = convert_quantity(quantity, uom or "")
	line_rate = rate if rate is not None else (list_rate(item, uom) if item else 0.0)
	return {
		"item_code": item["item_code"] if item else None,
		"item_name": item["item_name"] if item else None,
		"qty": qty,
		"uom": uom,
		"rate": line_rate,
		"amount": round(qty * line_rate, 2),
		"heard": heard,
		"confidence": 0.0,
		"qty_spoken": qty_spoken,
		"rate_spoken": rate is not None,
		"amber": True,
		"reason": reason,
		"suggestions": suggestions,
		"flag_reasons": [PICK_REASONS[reason].format(heard=heard)],
	}


def suggestion_rows(item_codes: list[str], index: dict) -> list[dict]:
	return [
		{"item_code": code, "item_name": index["items"][code]["item_name"]}
		for code in item_codes
		if code in index["items"]
	]


def format_quantity(quantity: dict) -> str:
	return f"{quantity['value']:g} {quantity['unit'] or ''}".strip()
