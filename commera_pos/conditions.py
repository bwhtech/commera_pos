import frappe

from commera_pos.install import POS_ORDER_TYPE


def is_pos_order(doctype: str, name: str) -> bool:
	return frappe.db.get_value("Sales Order", name, "order_type") == POS_ORDER_TYPE
