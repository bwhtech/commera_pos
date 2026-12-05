import frappe
from frappe.utils import flt, get_fullname

from commera_pos.install import POS_ORDER_TYPE


@frappe.whitelist(methods=["GET"])
def get_pos_sale(sales_order: str) -> dict | None:
	frappe.has_permission("Sales Order", "read", doc=sales_order, throw=True)
	if frappe.db.get_value("Sales Order", sales_order, "order_type") != POS_ORDER_TYPE:
		return None

	invoice = get_pos_invoice(sales_order)
	if not invoice:
		return None
	frappe.has_permission("Sales Invoice", "read", doc=invoice.name, throw=True)

	return {
		"sales_invoice": invoice.name,
		"cashier": invoice.owner,
		"cashier_name": get_fullname(invoice.owner),
		"pos_profile": invoice.pos_profile,
		"shift": get_shift_name(invoice),
		"grand_total": flt(invoice.rounded_total) or flt(invoice.grand_total),
		"paid_amount": flt(invoice.paid_amount),
		"change_amount": flt(invoice.change_amount),
		"payments": frappe.get_all(
			"Sales Invoice Payment",
			filters={"parenttype": "Sales Invoice", "parent": invoice.name, "amount": ["!=", 0]},
			fields=["mode_of_payment", "amount"],
			order_by="idx asc",
		),
	}


def get_pos_invoice(sales_order: str) -> frappe._dict | None:
	invoices = frappe.get_all(
		"Sales Invoice",
		filters=[
			["Sales Invoice", "is_pos", "=", 1],
			["Sales Invoice", "docstatus", "=", 1],
			["Sales Invoice Item", "sales_order", "=", sales_order],
		],
		fields=[
			"name",
			"owner",
			"creation",
			"pos_profile",
			"grand_total",
			"rounded_total",
			"paid_amount",
			"change_amount",
		],
		order_by="creation desc",
		limit=1,
	)
	return invoices[0] if invoices else None


def get_shift_name(invoice) -> str | None:
	shifts = frappe.get_all(
		"POS Opening Entry",
		filters={
			"pos_profile": invoice.pos_profile,
			"user": invoice.owner,
			"docstatus": 1,
			"period_start_date": ["<=", invoice.creation],
		},
		order_by="period_start_date desc",
		limit=1,
		pluck="name",
	)
	return shifts[0] if shifts else None
