import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import random_string

from commera_pos.api import bill, order, shift
from commera_pos.conditions import is_pos_order
from commera_pos.context import SETTINGS_DOCTYPE
from commera_pos.tests.test_bill import add_counter
from commera_pos.tests.test_catalog import add_user

PREFIX = f"TORD{random_string(4).upper()}"


class TestPosSale(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.counter = add_counter(PREFIX)
		frappe.set_user(cls.counter.cashier)
		cls.shift = shift.open_shift([{"mode_of_payment": "Cash", "amount": 500}])
		saved = bill.save_bill(
			lines=[
				{"item_code": cls.counter.rice, "uom": cls.counter.kg, "qty": 1.5, "rate": None},
				{"item_code": cls.counter.rice, "uom": cls.counter.bag, "qty": 1, "rate": None},
			]
		)
		cls.paid = bill.pay_bill(
			saved["name"],
			[
				{"mode_of_payment": "Cash", "amount": 500},
				{"mode_of_payment": cls.counter.upi, "amount": 300},
			],
		)
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		super().tearDownClass()
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_pos_sale_shows_cashier_shift_and_payments(self):
		sale = order.get_pos_sale(self.paid["sales_order"])

		self.assertTrue(is_pos_order("Sales Order", self.paid["sales_order"]))
		self.assertEqual(sale["sales_invoice"], self.paid["sales_invoice"])
		self.assertEqual(sale["cashier"], self.counter.cashier)
		self.assertEqual(sale["cashier_name"], self.counter.cashier.split("@")[0])
		self.assertEqual(sale["pos_profile"], self.counter.pos_profile)
		self.assertEqual(sale["shift"], self.shift["name"])
		self.assertEqual((sale["grand_total"], sale["paid_amount"], sale["change_amount"]), (755, 800, 45))
		self.assertEqual(
			{row.mode_of_payment: row.amount for row in sale["payments"]},
			{"Cash": 500, self.counter.upi: 300},
		)

	def test_non_pos_order_has_no_pos_sale(self):
		frappe.db.set_value("Sales Order", self.paid["sales_order"], "order_type", "Sales")
		self.addCleanup(frappe.db.set_value, "Sales Order", self.paid["sales_order"], "order_type", "POS")

		self.assertIsNone(order.get_pos_sale(self.paid["sales_order"]))
		self.assertFalse(is_pos_order("Sales Order", self.paid["sales_order"]))

	def test_pos_sale_needs_sales_order_read_permission(self):
		outsider = f"{PREFIX.lower()}-outsider@example.com"
		add_user(outsider, [])
		frappe.set_user(outsider)

		with self.assertRaises(frappe.PermissionError):
			order.get_pos_sale(self.paid["sales_order"])
