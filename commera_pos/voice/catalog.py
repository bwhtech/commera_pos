import frappe
from frappe.utils import cstr

from commera_pos.api.catalog import SELLABLE_ITEM_FILTERS, get_item_units_map
from commera_pos.install import SPOKEN_NAMES_FIELD
from commera_pos.voice.lexicon import build_lexicon
from commera_pos.voice.parser import build_index, is_devanagari
from commera_pos.voice.speech import MAX_KEYTERMS

CACHE_KEY = "commera_pos:voice_catalog"
CACHE_TTL_SECONDS = 60 * 60


def get_voice_catalog(price_list: str) -> dict:
	cache_key = f"{CACHE_KEY}:{price_list}"
	catalog = frappe.cache.get_value(cache_key)
	if catalog is None:
		catalog = build_voice_catalog(price_list)
		frappe.cache.set_value(cache_key, catalog, expires_in_sec=CACHE_TTL_SECONDS)
	return catalog


def build_voice_catalog(price_list: str) -> dict:
	items = frappe.get_all(
		"Item",
		filters=SELLABLE_ITEM_FILTERS,
		fields=["name", "item_name", "stock_uom", "sales_uom", SPOKEN_NAMES_FIELD],
	)
	units_map = get_item_units_map(items, price_list) if items else {}
	rows = []
	for item in items:
		uom_rates = {unit["uom"]: unit["rate"] for unit in units_map[item.name]["uoms"]}
		rows.append(
			{
				"item_code": item.name,
				"item_name": item.item_name,
				"stock_uom": item.stock_uom,
				"uoms": list(uom_rates),
				"rate": uom_rates[item.stock_uom],
				"uom_rates": uom_rates,
				"spoken_names": [
					{"text": text, "kind": "alias"} for text in get_spoken_names(item.get(SPOKEN_NAMES_FIELD))
				],
			}
		)
	lexicon = build_lexicon(rows)
	return {
		"lexicon": lexicon,
		"index": build_index(lexicon),
		"keyterms": get_keyterms(rows),
		"uoms": sorted({uom for row in rows for uom in row["uoms"]}),
	}


def get_spoken_names(value: str | None) -> list[str]:
	return [line.strip() for line in cstr(value).splitlines() if line.strip()]


def get_keyterms(rows: list[dict]) -> list[str]:
	names_per_item = [
		[spoken["text"] for spoken in row["spoken_names"] if is_devanagari(spoken["text"])]
		+ [row["item_name"]]
		for row in rows
	]
	keyterms = []
	for position in range(max((len(names) for names in names_per_item), default=0)):
		for names in names_per_item:
			if position < len(names) and names[position] not in keyterms:
				keyterms.append(names[position])
				if len(keyterms) == MAX_KEYTERMS:
					return keyterms
	return keyterms


def clear_voice_catalog(doc=None, method=None):
	frappe.cache.delete_keys(CACHE_KEY)
