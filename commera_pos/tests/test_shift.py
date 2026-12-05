import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import random_string

from commera_pos.api import bill, shift
from commera_pos.context import SETTINGS_DOCTYPE
from commera_pos.tests.test_bill import add_counter

PREFIX = f"TSFT{random_string(4).upper()}"


class TestShift(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.counter = add_counter(PREFIX)

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		super().tearDownClass()
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)

	def setUp(self):
		frappe.set_user(self.counter.cashier)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_shift_lifecycle(self):
		self.assertIsNone(shift.get_shift())
		with self.assertRaisesRegex(frappe.ValidationError, "No shift is open"):
			shift.get_shift_summary()
		with self.assertRaisesRegex(frappe.ValidationError, "not allowed"):
			shift.open_shift([{"mode_of_payment": "Cheque", "amount": 10}])

		opened = shift.open_shift([{"mode_of_payment": "Cash", "amount": 500}])

		self.assertEqual(shift.get_shift()["name"], opened["name"])
		self.assertEqual(
			opened["opening_balances"],
			[{"mode_of_payment": "Cash", "amount": 500}, {"mode_of_payment": self.counter.upi, "amount": 0}],
		)
		with self.assertRaisesRegex(frappe.ValidationError, "open"):
			shift.open_shift([{"mode_of_payment": "Cash", "amount": 100}])

		self.pay([{"mode_of_payment": "Cash", "amount": 1000}])
		self.pay(
			[{"mode_of_payment": "Cash", "amount": 455}, {"mode_of_payment": self.counter.upi, "amount": 300}]
		)

		summary = shift.get_shift_summary()
		self.assertEqual(summary["name"], opened["name"])
		self.assertEqual(summary["invoice_count"], 2)
		self.assertEqual(summary["grand_total"], 1510)
		self.assertEqual(
			summary["rows"],
			[
				{"mode_of_payment": "Cash", "opening": 500, "sales": 1210, "expected": 1710},
				{"mode_of_payment": self.counter.upi, "opening": 0, "sales": 300, "expected": 300},
			],
		)

		with self.assertRaisesRegex(frappe.ValidationError, "Count the cash"):
			shift.close_shift([{"mode_of_payment": self.counter.upi, "amount": 300}])
		closed = shift.close_shift([{"mode_of_payment": "Cash", "amount": 1700.004}])

		closing_entry = frappe.get_doc("POS Closing Entry", closed["pos_closing_entry"])
		self.assertEqual(closing_entry.docstatus, 1)
		self.assertEqual(len(closing_entry.sales_invoices), 2)
		self.assertEqual(
			[
				(
					row.mode_of_payment,
					row.opening_amount,
					row.expected_amount,
					row.closing_amount,
					row.difference,
				)
				for row in closing_entry.payment_reconciliation
			],
			[("Cash", 500, 1710, 1700, -10), (self.counter.upi, 0, 300, 300, 0)],
		)
		self.assertEqual(frappe.db.get_value("POS Opening Entry", opened["name"], "status"), "Closed")
		self.assertIsNone(shift.get_shift())

	def pay(self, payments: list[dict]):
		saved = bill.save_bill(
			lines=[
				{"item_code": self.counter.rice, "uom": self.counter.kg, "qty": 1.5, "rate": None},
				{"item_code": self.counter.rice, "uom": self.counter.bag, "qty": 1, "rate": None},
			]
		)
		bill.pay_bill(saved["name"], payments)
