import frappe

from commera_pos.api.catalog import SELLABLE_ITEM_FILTERS, get_item_unit_rules, get_item_units_map
from commera_pos.voice.lexicon import build_lexicon
from commera_pos.voice.parser import build_index, is_devanagari
from commera_pos.voice.speech import MAX_KEYTERMS

ALIAS_DOCTYPE = "Commera POS Item Alias"
CACHE_KEY = "commera_pos:voice_catalog"
CACHE_TTL_SECONDS = 60 * 60


def get_catalog_items() -> list[dict]:
	cache_key = f"{CACHE_KEY}:items"
	items = frappe.cache.get_value(cache_key)
	if items is None:
		items = build_catalog_items()
		frappe.cache.set_value(cache_key, items, expires_in_sec=CACHE_TTL_SECONDS)
	return items


def build_catalog_items() -> list[dict]:
	items = frappe.get_all(
		"Item",
		filters=SELLABLE_ITEM_FILTERS,
		fields=["name", "item_name", "stock_uom", "sales_uom"],
		order_by="item_name asc",
	)
	if not items:
		return []
	unit_rules = get_item_unit_rules(items)
	aliases = get_active_aliases([item.name for item in items])
	return [
		{
			"item_code": item.name,
			"item_name": item.item_name,
			"stock_uom": item.stock_uom,
			"uoms": sorted(
				unit_rules[item.name]["conversion_factors"],
				key=lambda uom: (unit_rules[item.name]["conversion_factors"][uom], uom),
			),
			"aliases": aliases.get(item.name, []),
		}
		for item in items
	]


def get_active_aliases(item_codes: list[str]) -> dict[str, list[str]]:
	aliases = {}
	for alias in frappe.get_all(
		ALIAS_DOCTYPE,
		filters={"item": ["in", item_codes], "status": "Active"},
		fields=["item", "alias"],
		order_by="times_heard desc, creation asc",
	):
		aliases.setdefault(alias.item, []).append(alias.alias)
	return aliases


def get_voice_lexicon(price_list: str) -> dict:
	cache_key = f"{CACHE_KEY}:{price_list}"
	lexicon = frappe.cache.get_value(cache_key)
	if lexicon is None:
		lexicon = build_voice_lexicon(price_list)
		frappe.cache.set_value(cache_key, lexicon, expires_in_sec=CACHE_TTL_SECONDS)
	return lexicon


def build_voice_lexicon(price_list: str) -> dict:
	items = get_catalog_items()
	units_map = (
		get_item_units_map(
			[frappe._dict(name=item["item_code"], stock_uom=item["stock_uom"]) for item in items], price_list
		)
		if items
		else {}
	)
	rows = []
	for item in items:
		uom_rates = {unit["uom"]: unit["rate"] for unit in units_map[item["item_code"]]["uoms"]}
		rows.append(
			{
				**item,
				"rate": uom_rates[item["stock_uom"]],
				"uom_rates": uom_rates,
				"spoken_names": [{"text": alias, "kind": "alias"} for alias in item["aliases"]],
			}
		)
	lexicon = build_lexicon(rows)
	return {
		"lexicon": lexicon,
		"index": build_index(lexicon),
		"keyterms": get_keyterms(rows),
		"uoms": sorted({uom for row in rows for uom in row["uoms"]}),
	}


def get_keyterms(rows: list[dict]) -> list[str]:
	names_per_item = [
		[alias for alias in row["aliases"] if is_devanagari(alias)] + [row["item_name"]] for row in rows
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
