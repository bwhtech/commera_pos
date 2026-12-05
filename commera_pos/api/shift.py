import frappe
from erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry import (
	get_invoices,
	make_closing_entry_from_opening,
)
from frappe import _
from frappe.utils import cstr, flt, getdate, now_datetime, nowdate

from commera_pos.context import get_pos_profile


@frappe.whitelist(methods=["GET"])
def get_shift() -> dict | None:
	shift = get_open_shift(get_pos_profile())
	return format_shift(shift) if shift else None


@frappe.whitelist(methods=["POST"])
def open_shift(balances: list | str | None = None) -> dict:
	pos_profile = get_pos_profile()
	frappe.has_permission("POS Opening Entry", "submit", throw=True)
	opening_amounts = get_amounts_by_mode(balances, pos_profile)

	opening_entry = frappe.new_doc("POS Opening Entry")
	opening_entry.pos_profile = pos_profile.name
	opening_entry.company = pos_profile.company
	opening_entry.user = frappe.session.user
	opening_entry.period_start_date = now_datetime()
	opening_entry.posting_date = nowdate()
	for row in pos_profile.payments:
		opening_entry.append(
			"balance_details",
			{
				"mode_of_payment": row.mode_of_payment,
				"opening_amount": opening_amounts.get(row.mode_of_payment, 0.0),
			},
		)
	opening_entry.insert()
	opening_entry.submit()
	return format_shift(opening_entry)


@frappe.whitelist(methods=["GET"])
def get_shift_summary() -> dict:
	pos_profile = get_pos_profile()
	return get_summary(get_required_shift(pos_profile), pos_profile)


@frappe.whitelist(methods=["POST"])
def close_shift(counted: list | str | None = None) -> dict:
	pos_profile = get_pos_profile()
	frappe.has_permission("POS Closing Entry", "submit", throw=True)
	shift = get_required_shift(pos_profile)
	counted_amounts = get_amounts_by_mode(counted, pos_profile)
	validate_cash_counted(counted_amounts, pos_profile)
	summary = get_summary(shift, pos_profile)
	precision = frappe.get_precision("POS Closing Entry Detail", "difference", currency=pos_profile.currency)

	closing_entry = make_closing_entry_from_opening(shift)
	closing_entry.set("payment_reconciliation", [])
	for row in summary["rows"]:
		closing_amount = flt(counted_amounts.get(row["mode_of_payment"], row["expected"]), precision)
		closing_entry.append(
			"payment_reconciliation",
			{
				"mode_of_payment": row["mode_of_payment"],
				"opening_amount": row["opening"],
				"expected_amount": row["expected"],
				"closing_amount": closing_amount,
				"difference": flt(closing_amount - row["expected"], precision),
			},
		)
	closing_entry.insert()
	closing_entry.submit()
	return {"pos_closing_entry": closing_entry.name}


def get_open_shift(pos_profile):
	shift_name = frappe.db.get_value(
		"POS Opening Entry",
		{"pos_profile": pos_profile.name, "user": frappe.session.user, "status": "Open", "docstatus": 1},
		"name",
		order_by="period_start_date desc",
	)
	return frappe.get_doc("POS Opening Entry", shift_name) if shift_name else None


def get_required_shift(pos_profile):
	shift = get_open_shift(pos_profile)
	if not shift:
		frappe.throw(_("No shift is open at this counter."), title=_("No open shift"))
	return shift


def validate_cash_counted(counted_amounts: dict[str, float], pos_profile):
	cash_modes = frappe.get_all(
		"Mode of Payment",
		filters={"name": ["in", [row.mode_of_payment for row in pos_profile.payments]], "type": "Cash"},
		pluck="name",
	)
	uncounted_modes = [
		mode_of_payment for mode_of_payment in cash_modes if mode_of_payment not in counted_amounts
	]
	if uncounted_modes:
		frappe.throw(
			_("Count the cash in {0} before closing the shift.").format(", ".join(uncounted_modes)),
			title=_("Cash not counted"),
		)


def get_amounts_by_mode(rows: list | str | None, pos_profile) -> dict[str, float]:
	rows = frappe.parse_json(rows) or []
	if not isinstance(rows, list):
		frappe.throw(_("Amounts must be a list of mode_of_payment and amount rows."))

	profile_modes = {row.mode_of_payment for row in pos_profile.payments}
	amounts = {}
	for row in rows:
		mode_of_payment = cstr(row.get("mode_of_payment"))
		if mode_of_payment not in profile_modes:
			frappe.throw(
				_("Mode of Payment {0} is not allowed at counter {1}.").format(
					mode_of_payment or "?", pos_profile.name
				)
			)
		if flt(row.get("amount")) < 0:
			frappe.throw(_("Amount for {0} cannot be negative.").format(mode_of_payment))
		amounts[mode_of_payment] = flt(amounts.get(mode_of_payment)) + flt(row.get("amount"))
	return amounts


def get_summary(shift, pos_profile) -> dict:
	session = get_invoices(shift.period_start_date, now_datetime(), pos_profile.name, shift.user)
	opening_amounts = {row.mode_of_payment: flt(row.opening_amount) for row in shift.balance_details}
	sales_amounts = {row.mode_of_payment: flt(row.amount) for row in session["payments"]}
	modes = list(dict.fromkeys([row.mode_of_payment for row in pos_profile.payments] + list(sales_amounts)))
	return {
		"name": shift.name,
		"rows": [
			{
				"mode_of_payment": mode_of_payment,
				"opening": opening_amounts.get(mode_of_payment, 0.0),
				"sales": sales_amounts.get(mode_of_payment, 0.0),
				"expected": flt(
					opening_amounts.get(mode_of_payment, 0.0) + sales_amounts.get(mode_of_payment, 0.0)
				),
			}
			for mode_of_payment in modes
		],
		"invoice_count": len(session["invoices"]),
		"grand_total": get_bill_total([invoice.name for invoice in session["invoices"]]),
	}


def get_bill_total(sales_invoices: list[str]) -> float:
	if not sales_invoices:
		return 0.0
	invoices = frappe.get_all(
		"Sales Invoice",
		filters={"name": ["in", sales_invoices]},
		fields=["grand_total", "rounded_total"],
	)
	return flt(sum(flt(invoice.rounded_total) or flt(invoice.grand_total) for invoice in invoices))


def format_shift(shift) -> dict:
	return {
		"name": shift.name,
		"period_start_date": shift.period_start_date,
		"is_outdated": getdate(shift.period_start_date) != getdate(),
		"opening_balances": [
			{"mode_of_payment": row.mode_of_payment, "amount": flt(row.opening_amount)}
			for row in shift.balance_details
		],
	}
