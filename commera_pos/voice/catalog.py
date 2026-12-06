import frappe
from frappe.query_builder.functions import Count
from frappe.utils import add_days, today

from commera_pos.api.catalog import (
	SELLABLE_ITEM_FILTERS,
	get_item_unit_rules,
	get_item_units_map,
	get_sellable_item_filters,
)
from commera_pos.voice.lexicon import build_lexicon
from commera_pos.voice.parser import build_index, is_devanagari
from commera_pos.voice.speech import MAX_KEYTERM_LENGTH, MAX_KEYTERMS

ALIAS_DOCTYPE = "Commera POS Item Alias"
CACHE_KEY = "commera_pos:voice_catalog"
CACHE_TTL_SECONDS = 60 * 60
KEYTERM_SALES_DAYS = 30


def get_catalog_items(pos_profile=None) -> list[dict]:
	cache_key = f"{CACHE_KEY}:items:{pos_profile.name if pos_profile else ''}"
	items = frappe.cache.get_value(cache_key)
	if items is None:
		items = build_catalog_items(pos_profile)
		frappe.cache.set_value(cache_key, items, expires_in_sec=CACHE_TTL_SECONDS)
	return items


def build_catalog_items(pos_profile=None) -> list[dict]:
	items = frappe.get_all(
		"Item",
		filters=get_sellable_item_filters(pos_profile) if pos_profile else SELLABLE_ITEM_FILTERS,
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


def get_voice_lexicon(price_list: str, pos_profile=None) -> dict:
	cache_key = f"{CACHE_KEY}:{price_list}:{pos_profile.name if pos_profile else ''}"
	lexicon = frappe.cache.get_value(cache_key)
	if lexicon is None:
		lexicon = build_voice_lexicon(price_list, pos_profile)
		frappe.cache.set_value(cache_key, lexicon, expires_in_sec=CACHE_TTL_SECONDS)
	return lexicon


def build_voice_lexicon(price_list: str, pos_profile=None) -> dict:
	items = get_catalog_items(pos_profile)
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
	sales_counts = get_recent_sales_counts()
	ranked_rows = sorted(
		rows,
		key=lambda row: (-sales_counts.get(row["item_code"], 0), not row["aliases"], row["item_name"]),
	)
	terms_per_item = [
		[row["item_name"], *(alias for alias in row["aliases"] if is_devanagari(alias))]
		for row in ranked_rows
	]
	candidates = [term for terms in terms_per_item for term in terms[:2]] + [
		terms[position]
		for position in range(2, max((len(terms) for terms in terms_per_item), default=0))
		for terms in terms_per_item
		if position < len(terms)
	]
	keyterms = []
	for term in candidates:
		if term not in keyterms and len(term) <= MAX_KEYTERM_LENGTH:
			keyterms.append(term)
			if len(keyterms) == MAX_KEYTERMS:
				break
	return keyterms


def get_recent_sales_counts() -> dict[str, int]:
	sales_invoice = frappe.qb.DocType("Sales Invoice")
	invoice_item = frappe.qb.DocType("Sales Invoice Item")
	return dict(
		frappe.qb.from_(invoice_item)
		.join(sales_invoice)
		.on(invoice_item.parent == sales_invoice.name)
		.select(invoice_item.item_code, Count(invoice_item.name))
		.where(
			(sales_invoice.docstatus == 1)
			& (sales_invoice.is_pos == 1)
			& (sales_invoice.is_return == 0)
			& (sales_invoice.posting_date >= add_days(today(), -KEYTERM_SALES_DAYS))
		)
		.groupby(invoice_item.item_code)
		.run()
	)


def clear_voice_catalog(doc=None, method=None):
	frappe.cache.delete_keys(CACHE_KEY)
