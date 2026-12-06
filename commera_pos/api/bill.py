import frappe
from erpnext.selling.doctype.quotation.mapper import _make_sales_order
from erpnext.selling.doctype.sales_order.mapper import make_sales_invoice
from frappe import _
from frappe.utils import cint, cstr, flt, get_datetime, getdate, nowdate
from frappe.www.printview import get_html_and_style

from commera_pos.api.catalog import get_item_unit_rules, get_price_list, get_sellable_item_filters
from commera_pos.api.shift import get_open_shift
from commera_pos.context import get_pos_profile, get_walk_in_customer
from commera_pos.install import POS_ORDER_TYPE
from commera_pos.voice.review import VOICE_LOG_DOCTYPE, save_billed_lines

RECEIPT_PRINT_FORMAT = "Commera POS Receipt"
ESTIMATE_PRINT_FORMAT = "Commera POS Estimate"
POS_INVOICE_TYPE = "Sales Invoice"
HELD_BILL_LIMIT = 100
NEW_BILL_KEY_TTL = 24 * 60 * 60
EMPTY_BILL_TOTAL_FIELDS = (
	"total_qty",
	"total",
	"net_total",
	"discount_amount",
	"total_taxes_and_charges",
	"grand_total",
	"rounding_adjustment",
	"rounded_total",
	"base_total",
	"base_net_total",
	"base_discount_amount",
	"base_total_taxes_and_charges",
	"base_grand_total",
	"base_rounding_adjustment",
	"base_rounded_total",
)

PARTY_DETAIL_FIELDS = (
	"contact_person",
	"contact_display",
	"contact_mobile",
	"contact_email",
	"customer_address",
	"address_display",
	"shipping_address_name",
	"shipping_address",
)


@frappe.whitelist(methods=["POST"])
def save_bill(
	name: str | None = None,
	customer: str | None = None,
	lines: list | str | None = None,
	coupon_code: str | None = None,
	modified: str | None = None,
	client_key: str | None = None,
) -> dict:
	if cstr(coupon_code).strip():
		frappe.throw(_("Discount codes cannot be used at the counter yet."))

	pos_profile = get_pos_profile()
	if not name and client_key:
		name = get_bill_for_client_key(client_key)
		modified = None
	if name:
		quotation = get_pos_quotation(name, pos_profile, "write")
		validate_not_modified(quotation, modified)
	else:
		frappe.has_permission("Quotation", "create", throw=True)
		quotation = frappe.new_doc("Quotation")
		quotation.quotation_to = "Customer"
		quotation.order_type = POS_ORDER_TYPE
		quotation.company = pos_profile.company
		quotation.pos_profile = pos_profile.name

	customer = get_bill_customer(customer, pos_profile)
	if quotation.party_name and quotation.party_name != customer.name:
		for fieldname in PARTY_DETAIL_FIELDS:
			quotation.set(fieldname, None)
	quotation.party_name = customer.name
	quotation.customer_name = customer.customer_name
	quotation.transaction_date = nowdate()
	quotation.valid_till = quotation.transaction_date
	quotation.selling_price_list = get_price_list(pos_profile)
	quotation.currency = pos_profile.currency or frappe.get_cached_value(
		"Company", pos_profile.company, "default_currency"
	)
	quotation.ignore_pricing_rule = cint(pos_profile.ignore_pricing_rule)
	set_bill_lines(quotation, get_line_rows(lines, pos_profile))
	quotation.save()
	if client_key:
		frappe.cache.set_value(
			get_client_key_cache_key(client_key), quotation.name, expires_in_sec=NEW_BILL_KEY_TTL
		)
	return format_bill(quotation, pos_profile)


def get_client_key_cache_key(client_key: str) -> str:
	return f"commera_pos:new_bill:{frappe.session.user}:{cstr(client_key)[:64]}"


def get_bill_for_client_key(client_key: str) -> str | None:
	name = frappe.cache.get_value(get_client_key_cache_key(client_key))
	if name and frappe.db.exists("Quotation", {"name": name, "docstatus": 0, "order_type": POS_ORDER_TYPE}):
		return name
	return None


@frappe.whitelist(methods=["GET"])
def get_bill(name: str) -> dict:
	pos_profile = get_pos_profile()
	return format_bill(get_pos_quotation(name, pos_profile, "read"), pos_profile)


@frappe.whitelist(methods=["GET"])
def get_held_bills() -> list[dict]:
	pos_profile = get_pos_profile()
	bills = frappe.get_list(
		"Quotation",
		filters={"order_type": POS_ORDER_TYPE, "docstatus": 0, "pos_profile": pos_profile.name},
		fields=["name", "customer_name", "grand_total", "rounded_total", "modified"],
		order_by="modified desc",
		limit_page_length=HELD_BILL_LIMIT,
	)
	if not bills:
		return []

	item_counts = dict(
		frappe.get_all(
			"Quotation Item",
			filters={"parenttype": "Quotation", "parent": ["in", [bill.name for bill in bills]]},
			fields=["parent", {"COUNT": "*", "as": "item_count"}],
			group_by="parent",
			as_list=True,
		)
	)
	return [
		{
			"name": bill.name,
			"customer_name": bill.customer_name,
			"item_count": item_counts.get(bill.name, 0),
			"grand_total": flt(bill.rounded_total) or flt(bill.grand_total),
			"modified": bill.modified,
		}
		for bill in bills
	]


@frappe.whitelist(methods=["POST"])
def discard_bill(name: str) -> dict:
	quotation = get_pos_quotation(name, get_pos_profile(), "write")
	delete_pos_bill(quotation)
	return {"name": quotation.name}


@frappe.whitelist(methods=["POST"])
def discard_held_bills(names: list | str) -> list[str]:
	pos_profile = get_pos_profile()
	# every bill passes the same counter and write checks as a single discard before any is deleted
	quotations = [get_pos_quotation(name, pos_profile, "write") for name in frappe.parse_json(names)]
	for quotation in quotations:
		delete_pos_bill(quotation)
	return [quotation.name for quotation in quotations]


def delete_pos_bill(quotation):
	# voice and photo logs outlive the bill; without this the delete fails with LinkExistsError
	frappe.db.set_value(VOICE_LOG_DOCTYPE, {"bill": quotation.name}, "bill", None, update_modified=False)
	frappe.delete_doc("Quotation", quotation.name, ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def pay_bill(name: str, payments: list | str | None = None, modified: str | None = None) -> dict:
	pos_profile = get_pos_profile()
	quotation = get_pos_quotation(name, pos_profile, "write", for_update=True)
	validate_open_shift(pos_profile)
	validate_invoice_type()
	validate_not_modified(quotation, modified)
	if not quotation.items:
		frappe.throw(_("Add an item to the bill before taking payment."))
	payment_rows = get_payment_rows(payments, pos_profile)
	validate_payments_against_total(quotation, payment_rows)
	return complete_sale(quotation, pos_profile, payment_rows)


def complete_sale(quotation, pos_profile, payment_rows: list[dict]) -> dict:
	quotation.transaction_date = nowdate()
	quotation.valid_till = quotation.transaction_date
	quotation.flags.ignore_permissions = True
	quotation.submit()

	sales_order = _make_sales_order(quotation.name, ignore_permissions=True, args={})
	sales_order.delivery_date = nowdate()
	sales_order.set_warehouse = pos_profile.warehouse
	for item in sales_order.items:
		item.delivery_date = sales_order.delivery_date
		item.warehouse = pos_profile.warehouse
	sales_order.flags.ignore_permissions = True
	sales_order.insert()
	sales_order.submit()

	sales_invoice = make_sales_invoice(sales_order.name, ignore_permissions=True)
	sales_invoice.is_pos = 1
	sales_invoice.is_created_using_pos = 1
	sales_invoice.pos_profile = pos_profile.name
	sales_invoice.update_stock = 1
	sales_invoice.set_warehouse = pos_profile.warehouse
	for item in sales_invoice.items:
		item.warehouse = pos_profile.warehouse
	sales_invoice.set("payments", [])
	for row in payment_rows:
		sales_invoice.append("payments", {"mode_of_payment": row["mode_of_payment"], "amount": row["amount"]})
	validate_payments_against_total(sales_invoice, payment_rows)
	sales_invoice.flags.ignore_permissions = True
	sales_invoice.insert()
	validate_change_account(sales_invoice)
	sales_invoice.submit()
	save_billed_lines(quotation.name, sales_invoice)

	return {
		"sales_invoice": sales_invoice.name,
		"sales_order": sales_order.name,
		"grand_total": flt(sales_invoice.rounded_total) or flt(sales_invoice.grand_total),
		"paid_amount": flt(sales_invoice.paid_amount),
		"change_amount": flt(sales_invoice.change_amount),
	}


@frappe.whitelist(methods=["GET"])
def get_receipt_html(sales_invoice: str) -> dict:
	pos_profile = get_pos_profile()
	if frappe.db.get_value("Sales Invoice", sales_invoice, "pos_profile") != pos_profile.name:
		frappe.throw(
			_("Sales Invoice {0} was not billed at this counter.").format(sales_invoice),
			frappe.DoesNotExistError,
		)
	frappe.has_permission("Sales Invoice", "print", doc=sales_invoice, throw=True)
	return get_html_and_style(
		"Sales Invoice", sales_invoice, print_format=RECEIPT_PRINT_FORMAT, no_letterhead=1
	)


@frappe.whitelist(methods=["GET"])
def get_estimate_html(name: str) -> dict:
	quotation = get_pos_quotation(name, get_pos_profile(), "read")
	frappe.has_permission("Quotation", "print", doc=quotation, throw=True)
	return get_html_and_style(
		"Quotation", quotation.name, print_format=ESTIMATE_PRINT_FORMAT, no_letterhead=1
	)


def get_pos_quotation(name: str, pos_profile, permission_type: str, for_update: bool = False):
	quotation = frappe.get_doc("Quotation", name, for_update=for_update)
	if quotation.order_type != POS_ORDER_TYPE or quotation.get("pos_profile") != pos_profile.name:
		frappe.throw(_("Quotation {0} is not a counter bill.").format(name), frappe.DoesNotExistError)
	if quotation.docstatus != 0:
		frappe.throw(_("Bill {0} is already paid or cancelled.").format(name))
	quotation.check_permission(permission_type)
	return quotation


def validate_not_modified(quotation, modified: str | None):
	if modified and get_datetime(modified) != get_datetime(quotation.modified):
		frappe.throw(_("This bill changed on another screen. Reload it."), title=_("Bill changed"))


def validate_open_shift(pos_profile):
	shift = get_open_shift(pos_profile)
	if not shift:
		frappe.throw(_("Open a shift before taking payment."), title=_("No open shift"))
	if getdate(shift.period_start_date) != getdate():
		frappe.throw(
			_("This shift started on {0}. Close it and open a new shift before taking payment.").format(
				frappe.format(getdate(shift.period_start_date), "Date")
			),
			title=_("Outdated shift"),
		)


def validate_invoice_type():
	if frappe.db.get_single_value("POS Settings", "invoice_type") != POS_INVOICE_TYPE:
		frappe.throw(
			_("Set Invoice Type to Sales Invoice in POS Settings before taking payment."),
			title=_("POS Settings"),
		)


def get_bill_customer(customer: str | None, pos_profile) -> frappe._dict:
	customer = cstr(customer).strip() or get_walk_in_customer(pos_profile)
	if not customer:
		frappe.throw(
			_("Pick a customer, or set a walk-in customer in Commera POS Settings."),
			title=_("Customer missing"),
		)
	customer_details = frappe.db.get_value(
		"Customer", customer, ["name", "customer_name", "disabled"], as_dict=True
	)
	if not customer_details:
		frappe.throw(_("Customer {0} does not exist.").format(customer), frappe.DoesNotExistError)
	if cint(customer_details.disabled):
		frappe.throw(_("Customer {0} is disabled.").format(customer))
	return customer_details


def get_line_rows(lines: list | str | None, pos_profile) -> list[dict]:
	lines = frappe.parse_json(lines) or []
	if not isinstance(lines, list):
		frappe.throw(_("lines must be a list of item_code, uom, qty and rate rows."))

	item_codes = list({cstr(line.get("item_code")) for line in lines})
	if not item_codes:
		return []
	items = frappe.get_all(
		"Item",
		filters={**get_sellable_item_filters(pos_profile), "name": ["in", item_codes]},
		fields=["name", "item_name", "stock_uom", "sales_uom"],
	)
	unit_rules = get_item_unit_rules(items)
	return [get_line_row(line, unit_rules, pos_profile) for line in lines]


def get_line_row(line: dict, unit_rules: dict, pos_profile) -> dict:
	item_code = cstr(line.get("item_code"))
	if item_code not in unit_rules:
		frappe.throw(_("Item {0} is not available for sale.").format(item_code or "?"))

	qty = flt(line.get("qty"))
	if qty <= 0:
		frappe.throw(_("Quantity of {0} must be greater than zero.").format(item_code))

	rules = unit_rules[item_code]
	uom = line.get("uom") or rules["default_uom"]
	conversion_factor = rules["conversion_factors"].get(uom)
	if conversion_factor is None:
		frappe.throw(_("Unit {0} is not set up for item {1}.").format(uom, item_code))
	if rules["whole_number"][uom] and qty != cint(qty):
		frappe.throw(_("Quantity of {0} must be a whole number of {1}.").format(item_code, uom))

	rate = line.get("rate")
	if rate is not None and not cint(pos_profile.allow_rate_change):
		frappe.throw(
			_("Price change is not allowed at counter {0}.").format(pos_profile.name),
			frappe.PermissionError,
		)
	if rate is not None and flt(rate) < 0:
		frappe.throw(_("Price of {0} cannot be negative.").format(item_code))

	return {
		"item_code": item_code,
		"qty": qty,
		"uom": uom,
		"conversion_factor": conversion_factor,
		"warehouse": pos_profile.warehouse,
		"rate": None if rate is None else flt(rate),
	}


def set_bill_lines(quotation, line_rows: list[dict]):
	quotation.set("items", [])
	for row in line_rows:
		quotation.append("items", {key: value for key, value in row.items() if key != "rate"})
	if not line_rows:
		quotation.flags.ignore_mandatory = True
		for fieldname in EMPTY_BILL_TOTAL_FIELDS:
			quotation.set(fieldname, 0)
		return

	quotation.set_missing_values()
	for item, row in zip(quotation.items, line_rows, strict=True):
		if row["rate"] is None:
			continue
		item.rate = row["rate"]
		item.discount_percentage = 100 if not row["rate"] and flt(item.price_list_rate) else 0
		item.discount_amount = 0


def get_payment_rows(payments: list | str | None, pos_profile) -> list[dict]:
	payments = frappe.parse_json(payments) or []
	if not isinstance(payments, list):
		frappe.throw(_("payments must be a list of mode_of_payment and amount rows."))

	profile_modes = {row.mode_of_payment for row in pos_profile.payments}
	precision = frappe.get_precision("Sales Invoice Payment", "amount", currency=pos_profile.currency)
	amount_by_mode = {}
	for payment in payments:
		mode_of_payment = cstr(payment.get("mode_of_payment"))
		amount = payment.get("amount")
		if mode_of_payment not in profile_modes:
			frappe.throw(
				_("Mode of Payment {0} is not allowed at counter {1}.").format(
					mode_of_payment or "?", pos_profile.name
				)
			)
		if amount is None or flt(amount) < 0:
			frappe.throw(_("Payment amount for {0} cannot be negative.").format(mode_of_payment))
		if flt(amount, precision):
			amount_by_mode[mode_of_payment] = flt(
				flt(amount_by_mode.get(mode_of_payment)) + flt(amount, precision), precision
			)

	mode_types = dict(
		frappe.get_all(
			"Mode of Payment",
			filters={"name": ["in", list(amount_by_mode) or [""]]},
			fields=["name", "type"],
			as_list=True,
		)
	)
	return [
		{"mode_of_payment": mode_of_payment, "amount": amount, "type": mode_types.get(mode_of_payment)}
		for mode_of_payment, amount in amount_by_mode.items()
	]


def validate_payments_against_total(transaction, payment_rows: list[dict]):
	precision = transaction.precision("grand_total")
	required_amount = flt(transaction.rounded_total or transaction.grand_total, precision)
	total_paid = flt(sum(row["amount"] for row in payment_rows), precision)
	non_cash_paid = flt(sum(row["amount"] for row in payment_rows if row["type"] != "Cash"), precision)

	if flt(non_cash_paid - required_amount, precision) > 0:
		frappe.throw(
			_("Non-cash payments {0} cannot be more than the bill {1}. Only cash can give change.").format(
				non_cash_paid, required_amount
			)
		)
	if flt(required_amount - total_paid, precision) > 0:
		frappe.throw(_("Payments {0} are less than the bill {1}.").format(total_paid, required_amount))


def validate_change_account(sales_invoice):
	if not flt(sales_invoice.change_amount):
		return
	shared_modes = [
		row.mode_of_payment
		for row in sales_invoice.payments
		if flt(row.amount) and row.type != "Cash" and row.account == sales_invoice.account_for_change_amount
	]
	if shared_modes:
		frappe.throw(
			_(
				"{0} posts to the cash account {1}, so change cannot be given with it. Give {0} its own account."
			).format(", ".join(shared_modes), sales_invoice.account_for_change_amount)
		)


def format_bill(quotation, pos_profile) -> dict:
	return {
		"name": quotation.name,
		"customer": quotation.party_name,
		"customer_name": quotation.customer_name,
		"is_walk_in": quotation.party_name == get_walk_in_customer(pos_profile),
		"lines": [
			{
				"item_code": item.item_code,
				"item_name": item.item_name,
				"image": item.image,
				"uom": item.uom,
				"qty": flt(item.qty),
				"rate": flt(item.rate),
				"price_list_rate": flt(item.price_list_rate),
				"amount": flt(item.amount),
				"conversion_factor": flt(item.conversion_factor),
				"stock_uom": item.stock_uom,
			}
			for item in quotation.items
		],
		"total_qty": flt(quotation.total_qty),
		"net_total": flt(quotation.net_total),
		"discount_amount": flt(quotation.discount_amount),
		"tax_total": flt(quotation.total_taxes_and_charges),
		"grand_total": flt(quotation.grand_total),
		"rounded_total": flt(quotation.rounded_total),
		"coupon_code": None,
		"modified": quotation.modified,
	}
