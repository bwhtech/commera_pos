import frappe
from erpnext.accounts.doctype.pos_profile.pos_profile import get_item_groups as get_profile_item_groups
from frappe import _
from frappe.locale import get_number_format
from frappe.utils import cint, cstr, flt, get_fullname, validate_phone_number

from commera_pos.context import get_pos_profile, get_pos_settings, get_walk_in_customer

MAX_PAGE_LENGTH = 200
MAX_CUSTOMER_LIMIT = 50
CUSTOMER_FIELDS = ["name", "customer_name", "mobile_no", "email_id"]
SELLABLE_ITEM_FILTERS = {"disabled": 0, "is_sales_item": 1, "has_variants": 0}
COMMERA_ROLES = {"POS Manager", "System Manager"}


@frappe.whitelist(methods=["GET"])
def get_pos_context() -> dict:
	pos_profile = get_pos_profile()
	settings = get_pos_settings()
	walk_in_customer = get_walk_in_customer(pos_profile)
	return {
		"pos_profile": pos_profile.name,
		"company": pos_profile.company,
		"warehouse": pos_profile.warehouse,
		"price_list": get_price_list(pos_profile),
		"currency": pos_profile.currency
		or frappe.get_cached_value("Company", pos_profile.company, "default_currency"),
		"walk_in_customer": walk_in_customer,
		"walk_in_customer_name": frappe.db.get_value("Customer", walk_in_customer, "customer_name")
		if walk_in_customer
		else None,
		"payment_modes": get_payment_modes(pos_profile),
		"allow_rate_change": cint(pos_profile.allow_rate_change),
		"rounds_total": not cint(pos_profile.disable_rounded_total)
		and not cint(frappe.db.get_single_value("Global Defaults", "disable_rounded_total")),
		"item_groups": get_item_groups(pos_profile),
		"favorites_item_group": settings.favorites_item_group,
		"number_format": str(get_number_format()),
		"user": frappe.session.user,
		"user_fullname": get_fullname(frappe.session.user),
		"can_open_commera": bool(COMMERA_ROLES.intersection(frappe.get_roles())),
	}


@frappe.whitelist(methods=["GET"])
def get_products(
	search: str = "",
	item_group: str | None = None,
	favorites: int = 0,
	start: int = 0,
	page_length: int = 40,
) -> dict:
	pos_profile = get_pos_profile()
	filters = get_sellable_item_filters(pos_profile)
	chosen_item_group = get_pos_settings().favorites_item_group if cint(favorites) else item_group
	if cint(favorites) and not chosen_item_group:
		return {"products": [], "total": 0}
	if chosen_item_group:
		allowed_item_groups = filters.get("item_group")
		if allowed_item_groups and chosen_item_group not in allowed_item_groups[1]:
			return {"products": [], "total": 0}
		filters["item_group"] = chosen_item_group

	or_filters = get_search_filters(cstr(search).strip())
	items = frappe.get_list(
		"Item",
		filters=filters,
		or_filters=or_filters,
		fields=get_item_fields(),
		order_by="item_name asc",
		limit_start=max(cint(start), 0),
		limit_page_length=min(max(cint(page_length), 1), MAX_PAGE_LENGTH),
	)
	total = frappe.get_list(
		"Item", filters=filters, or_filters=or_filters, fields=[{"COUNT": "*", "as": "total"}]
	)[0].total
	return {"products": build_products(items, pos_profile), "total": total}


@frappe.whitelist(methods=["GET"])
def get_product_by_barcode(barcode: str) -> dict:
	barcode = cstr(barcode).strip()
	pos_profile = get_pos_profile()
	barcode_row = frappe.db.get_value(
		"Item Barcode", {"barcode": barcode, "parenttype": "Item"}, ["parent", "uom"], as_dict=True
	)
	items = (
		frappe.get_list(
			"Item",
			filters={**get_sellable_item_filters(pos_profile), "name": barcode_row.parent},
			fields=get_item_fields(),
		)
		if barcode and barcode_row
		else []
	)
	if not items:
		frappe.throw(_("No item for barcode {0}").format(barcode), frappe.DoesNotExistError)

	product = build_products(items, pos_profile)[0]
	unit_names = {unit["uom"] for unit in product["uoms"]}
	product["scanned_uom"] = barcode_row.uom if barcode_row.uom in unit_names else None
	return product


@frappe.whitelist(methods=["GET"])
def search_customers(search: str = "", limit: int = 20) -> list[dict]:
	search = cstr(search).strip()
	or_filters = [[fieldname, "like", f"%{search}%"] for fieldname in CUSTOMER_FIELDS] if search else None
	return frappe.get_list(
		"Customer",
		filters={"disabled": 0},
		or_filters=or_filters,
		fields=CUSTOMER_FIELDS,
		order_by="customer_name asc",
		limit_page_length=min(max(cint(limit), 1), MAX_CUSTOMER_LIMIT),
	)


@frappe.whitelist(methods=["POST"])
def create_customer(customer_name: str, mobile_no: str | None = None) -> dict:
	customer_name = cstr(customer_name).strip()
	mobile_no = cstr(mobile_no).strip()
	if not customer_name:
		frappe.throw(_("Customer name is required."))
	if mobile_no:
		validate_phone_number(mobile_no, throw=True)

	frappe.has_permission("Customer", "create", throw=True)
	customer = frappe.new_doc("Customer")
	customer.customer_name = customer_name
	customer.customer_type = "Individual"
	customer.mobile_no = mobile_no or None
	customer.customer_group = frappe.db.get_single_value("Selling Settings", "customer_group")
	customer.territory = frappe.db.get_single_value("Selling Settings", "territory")
	customer.insert(ignore_permissions=True)
	return {fieldname: customer.get(fieldname) for fieldname in CUSTOMER_FIELDS}


def get_price_list(pos_profile) -> str:
	return pos_profile.selling_price_list or frappe.db.get_single_value(
		"Selling Settings", "selling_price_list"
	)


def get_payment_modes(pos_profile) -> list[dict]:
	mode_names = [row.mode_of_payment for row in pos_profile.payments]
	mode_types = dict(
		frappe.get_all(
			"Mode of Payment", filters={"name": ["in", mode_names]}, fields=["name", "type"], as_list=True
		)
	)
	return [
		{
			"mode_of_payment": row.mode_of_payment,
			"type": mode_types.get(row.mode_of_payment),
			"is_default": cint(row.default),
		}
		for row in pos_profile.payments
	]


def get_sellable_item_filters(pos_profile) -> dict:
	filters = dict(SELLABLE_ITEM_FILTERS)
	if allowed_item_groups := get_profile_item_groups(pos_profile.name):
		filters["item_group"] = ["in", allowed_item_groups]
	return filters


def get_item_groups(pos_profile) -> list[dict]:
	group_names = frappe.get_list(
		"Item",
		filters=get_sellable_item_filters(pos_profile),
		fields=["item_group"],
		distinct=True,
		pluck="item_group",
	)
	labels = dict(
		frappe.get_all(
			"Item Group",
			filters={"name": ["in", group_names]},
			fields=["name", "item_group_name"],
			as_list=True,
		)
	)
	return sorted(
		({"name": name, "label": labels.get(name) or name} for name in group_names if name),
		key=lambda item_group: item_group["label"].lower(),
	)


def get_search_filters(search: str) -> list | None:
	if not search:
		return None
	pattern = f"%{search}%"
	or_filters = [["item_name", "like", pattern], ["item_code", "like", pattern]]
	barcode_item_codes = frappe.get_all(
		"Item Barcode",
		filters={"parenttype": "Item", "barcode": ["like", pattern]},
		pluck="parent",
		distinct=True,
	)
	if barcode_item_codes:
		or_filters.append(["name", "in", barcode_item_codes])
	return or_filters


def get_item_fields() -> list[str]:
	fields = ["name", "item_name", "image", "variant_of", "item_group", "stock_uom", "sales_uom"]
	if frappe.get_meta("Item").has_field("allow_manual_price"):
		fields.append("allow_manual_price")
	return fields


def build_products(items: list[dict], pos_profile) -> list[dict]:
	item_codes = [item.name for item in items]
	if not item_codes:
		return []

	units_map = get_item_units_map(items, get_price_list(pos_profile))
	stock_map = get_stock_map(item_codes, pos_profile.warehouse)
	image_map = get_image_map(items)
	return [
		{
			"item_code": item.name,
			"item_name": item.item_name,
			"image": image_map.get(item.name),
			"item_group": item.item_group,
			"stock_qty": stock_map.get(item.name, 0.0),
			"allow_manual_price": bool(item.get("allow_manual_price")),
			**units_map[item.name],
		}
		for item in items
	]


def get_image_map(items: list[dict]) -> dict[str, str | None]:
	image_map = {item.name: item.image for item in items}
	missing = [item for item in items if not item.image]
	if not missing:
		return image_map

	templates = {item.variant_of for item in missing if item.get("variant_of")}
	template_images = (
		dict(
			frappe.get_all(
				"Item",
				filters={"name": ["in", list(templates)], "image": ["is", "set"]},
				fields=["name", "image"],
				as_list=True,
			)
		)
		if templates
		else {}
	)
	commera_images = get_commera_variant_images([item.name for item in missing])
	for item in missing:
		image_map[item.name] = template_images.get(item.get("variant_of")) or commera_images.get(item.name)
	return image_map


def get_commera_variant_images(item_codes: list[str]) -> dict[str, str]:
	size_row = frappe.qb.DocType("Color Size Item")
	photo = frappe.qb.DocType("Website Slideshow Item")
	rows = (
		frappe.qb.from_(size_row)
		.join(photo)
		.on((photo.parent == size_row.parent) & (photo.parenttype == size_row.parenttype))
		.select(size_row.item_code, photo.image)
		.where(
			(size_row.parenttype == "Style Attribute Variant")
			& size_row.item_code.isin(item_codes)
			& photo.image.isnotnull()
			& (photo.image != "")
		)
		.orderby(photo.idx)
		.run(as_dict=True)
	)
	images = {}
	for row in rows:
		images.setdefault(row.item_code, row.image)
	return images


def get_stock_map(item_codes: list[str], warehouse: str) -> dict[str, float]:
	return {
		row.item_code: flt(row.actual_qty)
		for row in frappe.get_all(
			"Bin",
			filters={"item_code": ["in", item_codes], "warehouse": warehouse},
			fields=["item_code", "actual_qty"],
		)
	}


def get_item_units_map(items: list[dict], price_list: str) -> dict:
	unit_rules = get_item_unit_rules(items)
	price_map = get_item_price_map(list(unit_rules), price_list)
	rate_precision = frappe.get_precision("Quotation Item", "rate")

	units_map = {}
	for item in items:
		rules = unit_rules[item.name]
		stock_uom = rules["stock_uom"]
		item_prices = price_map.get(item.name, {})
		stock_uom_rate = item_prices.get(stock_uom, item_prices.get("", 0.0))
		uoms = sorted(
			(
				{
					"uom": uom,
					"conversion_factor": conversion_factor,
					"rate": flt(item_prices.get(uom, stock_uom_rate * conversion_factor), rate_precision),
					"must_be_whole_number": rules["whole_number"][uom],
				}
				for uom, conversion_factor in rules["conversion_factors"].items()
			),
			key=lambda unit: (unit["conversion_factor"], unit["uom"]),
		)
		default_uom = rules["default_uom"]
		units_map[item.name] = {
			"stock_uom": stock_uom,
			"default_uom": default_uom,
			"rate": next(unit["rate"] for unit in uoms if unit["uom"] == default_uom),
			"uoms": uoms,
		}
	return units_map


def get_item_unit_rules(items: list[dict]) -> dict:
	conversion_map = {}
	for row in frappe.get_all(
		"UOM Conversion Detail",
		filters={"parenttype": "Item", "parent": ["in", [item.name for item in items]]},
		fields=["parent", "uom", "conversion_factor"],
	):
		conversion_map.setdefault(row.parent, {})[row.uom] = flt(row.conversion_factor)

	unit_rules = {}
	for item in items:
		conversion_factors = {**conversion_map.get(item.name, {}), item.stock_uom: 1.0}
		unit_rules[item.name] = {
			"stock_uom": item.stock_uom,
			"default_uom": item.sales_uom if item.sales_uom in conversion_factors else item.stock_uom,
			"conversion_factors": conversion_factors,
		}

	all_uoms = {uom for rules in unit_rules.values() for uom in rules["conversion_factors"]}
	whole_number_map = dict(
		frappe.get_all(
			"UOM",
			filters={"name": ["in", list(all_uoms)]},
			fields=["name", "must_be_whole_number"],
			as_list=True,
		)
	)
	for rules in unit_rules.values():
		rules["whole_number"] = {uom: cint(whole_number_map.get(uom)) for uom in rules["conversion_factors"]}
	return unit_rules


def get_item_price_map(item_codes: list[str], price_list: str) -> dict:
	price_map = {}
	# Item Price with an empty uom is the stock-UOM price; customer-specific prices never apply at the counter.
	for price in frappe.get_all(
		"Item Price",
		filters={"price_list": price_list, "item_code": ["in", item_codes], "customer": ["is", "not set"]},
		fields=["item_code", "uom", "price_list_rate"],
		order_by="modified asc",
	):
		price_map.setdefault(price.item_code, {})[price.uom or ""] = flt(price.price_list_rate)
	return price_map
