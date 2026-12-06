import frappe
from erpnext.stock.doctype.stock_entry.stock_entry_utils import make_stock_entry
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, flt, random_string

from commera_pos.api import bill, catalog, shift
from commera_pos.context import SETTINGS_DOCTYPE, get_pos_profile
from commera_pos.install import POS_CASHIER_ROLE, after_install
from commera_pos.tests.test_catalog import (
	add_customer,
	add_item_group,
	add_item_price,
	add_price_list,
	add_uom,
	add_user,
	add_warehouse,
	save_settings,
)
from commera_pos.voice.review import VOICE_LOG_DOCTYPE

PREFIX = f"TBIL{random_string(4).upper()}"


class TestBill(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.counter = add_counter(PREFIX)
		cls.cashier = cls.counter.cashier
		cls.rice = cls.counter.rice
		frappe.set_user(cls.cashier)
		cls.shift = shift.open_shift([{"mode_of_payment": "Cash", "amount": 500}])
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		super().tearDownClass()
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)

	def setUp(self):
		frappe.set_user(self.cashier)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_new_bill_is_a_walk_in_pos_quotation_priced_per_unit(self):
		saved = bill.save_bill(lines=self.rice_lines())

		quotation = frappe.get_doc("Quotation", saved["name"])
		self.assertEqual(quotation.order_type, "POS")
		self.assertEqual(quotation.quotation_to, "Customer")
		self.assertEqual(quotation.selling_price_list, self.counter.price_list)
		self.assertEqual({item.warehouse for item in quotation.items}, {self.counter.warehouse})
		self.assertEqual(saved["customer"], self.counter.walk_in_customer)
		self.assertTrue(saved["is_walk_in"])
		self.assertEqual(
			[(line["uom"], line["qty"], line["rate"], line["amount"]) for line in saved["lines"]],
			[(self.counter.kg, 1.5, 120, 180), (self.counter.bag, 1, 575, 575)],
		)
		self.assertEqual(saved["net_total"], 755)
		self.assertIsNone(saved["coupon_code"])

	def test_save_replaces_all_lines_and_customer(self):
		created = bill.save_bill(lines=self.rice_lines())
		updated = bill.save_bill(
			name=created["name"],
			customer=self.counter.regular_customer,
			lines=[{"item_code": self.rice, "uom": self.counter.kg, "qty": 2, "rate": None}],
		)

		self.assertEqual(updated["name"], created["name"])
		self.assertEqual([(line["qty"], line["amount"]) for line in updated["lines"]], [(2, 240)])
		self.assertEqual(updated["customer"], self.counter.regular_customer)
		self.assertFalse(updated["is_walk_in"])
		self.assertEqual(bill.get_bill(created["name"])["grand_total"], 240)

	def test_switching_customers_drops_the_previous_customers_contact(self):
		first = bill.save_bill(
			customer=add_customer_with_phone(f"{PREFIX} First", "9811100001"), lines=self.rice_lines()
		)
		second_customer = add_customer_with_phone(f"{PREFIX} Second", "9811100002")
		switched = bill.save_bill(
			name=first["name"], customer=second_customer, lines=self.rice_lines(), modified=first["modified"]
		)

		self.assertEqual(switched["customer"], second_customer)
		contact = frappe.db.get_value("Quotation", first["name"], "contact_person")
		self.assertEqual(
			frappe.db.get_value("Dynamic Link", {"parent": contact, "link_doctype": "Customer"}, "link_name"),
			second_customer,
		)

	def test_rapid_saves_of_one_new_bill_create_one_quotation(self):
		client_key = random_string(12)
		kg_line = {"item_code": self.rice, "uom": self.counter.kg, "qty": 1, "rate": None}
		saves = [bill.save_bill(client_key=client_key, lines=[{**kg_line, "qty": qty}]) for qty in (1, 2, 3)]

		self.assertEqual(len({saved["name"] for saved in saves}), 1)
		self.assertEqual([line["qty"] for line in saves[-1]["lines"]], [3])
		other = bill.save_bill(client_key=random_string(12), lines=[kg_line])
		self.assertNotEqual(other["name"], saves[0]["name"])

	def test_a_paid_bill_is_not_reused_for_its_client_key(self):
		client_key = random_string(12)
		created = bill.save_bill(client_key=client_key, lines=self.rice_lines())
		bill.pay_bill(created["name"], [{"mode_of_payment": "Cash", "amount": 755}])

		next_bill = bill.save_bill(client_key=client_key, lines=self.rice_lines())
		self.assertNotEqual(next_bill["name"], created["name"])

	def test_emptied_bill_stays_held(self):
		created = bill.save_bill(lines=self.rice_lines())
		emptied = bill.save_bill(name=created["name"], lines=[])

		self.assertEqual(emptied["lines"], [])
		self.assertEqual(emptied["grand_total"], 0)

	def test_counter_price_overrides_rate_and_keeps_list_price(self):
		saved = bill.save_bill(
			lines=[
				{"item_code": self.rice, "uom": self.counter.kg, "qty": 2, "rate": 100},
				{"item_code": self.rice, "uom": self.counter.bag, "qty": 1, "rate": 0},
			]
		)

		self.assertEqual(
			[(line["rate"], line["price_list_rate"], line["amount"]) for line in saved["lines"]],
			[(100, 120, 200), (0, 575, 0)],
		)
		self.assertEqual(saved["grand_total"], 200)

	def test_counter_price_is_refused_when_the_counter_disallows_it(self):
		self.set_allow_rate_change(0)
		self.addCleanup(self.set_allow_rate_change, 1)

		with self.assertRaisesRegex(frappe.PermissionError, "Price change is not allowed"):
			bill.save_bill(lines=[{"item_code": self.rice, "uom": self.counter.kg, "qty": 1, "rate": 100}])
		saved = bill.save_bill(lines=self.rice_lines())
		self.assertEqual(saved["net_total"], 755)

	def test_stale_bill_is_refused(self):
		created = bill.save_bill(lines=self.rice_lines())
		stale_modified = "2000-01-01 00:00:00.000000"

		with self.assertRaisesRegex(frappe.ValidationError, "changed on another screen"):
			bill.save_bill(name=created["name"], lines=self.rice_lines(), modified=stale_modified)
		with self.assertRaisesRegex(frappe.ValidationError, "changed on another screen"):
			bill.pay_bill(
				created["name"], [{"mode_of_payment": "Cash", "amount": 755}], modified=stale_modified
			)

		updated = bill.save_bill(name=created["name"], lines=self.rice_lines(), modified=created["modified"])
		paid = bill.pay_bill(
			created["name"], [{"mode_of_payment": "Cash", "amount": 755}], modified=updated["modified"]
		)
		self.assertEqual(paid["grand_total"], 755)

	def test_another_counter_cannot_touch_this_counters_bill(self):
		frappe.set_user("Administrator")
		other_profile = add_pos_profile(
			f"{PREFIX}B", self.counter.company, self.counter.warehouse, self.counter.price_list, ["Cash"]
		)
		other_cashier = f"{PREFIX.lower()}-other@example.com"
		add_user(other_cashier, [POS_CASHIER_ROLE, "Commera User"])
		add_profile_user(other_profile, other_cashier)
		frappe.set_user(self.cashier)
		saved = bill.save_bill(lines=self.rice_lines())
		frappe.set_user(other_cashier)

		self.assertNotIn(saved["name"], {row["name"] for row in bill.get_held_bills()})
		with self.assertRaises(frappe.DoesNotExistError):
			bill.get_bill(saved["name"])
		with self.assertRaises(frappe.DoesNotExistError):
			bill.save_bill(name=saved["name"], lines=self.rice_lines())
		with self.assertRaises(frappe.DoesNotExistError):
			bill.discard_bill(saved["name"])
		with self.assertRaises(frappe.DoesNotExistError):
			bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 755}])
		other_bill = bill.save_bill(lines=self.rice_lines())
		self.assertEqual(frappe.db.get_value("Quotation", other_bill["name"], "pos_profile"), other_profile)
		self.assertEqual(frappe.db.get_value("Quotation", saved["name"], "docstatus"), 0)

	def test_assigned_counter_wins_over_settings_and_strangers_are_refused(self):
		frappe.set_user("Administrator")
		other_profile = add_pos_profile(
			f"{PREFIX}C", self.counter.company, self.counter.warehouse, self.counter.price_list, ["Cash"]
		)
		assigned_cashier = f"{PREFIX.lower()}-assigned@example.com"
		stranger = f"{PREFIX.lower()}-stranger@example.com"
		add_user(assigned_cashier, [POS_CASHIER_ROLE, "Commera User"])
		add_user(stranger, [POS_CASHIER_ROLE, "Commera User"])
		add_profile_user(other_profile, assigned_cashier)

		frappe.set_user(assigned_cashier)
		self.assertEqual(get_pos_profile().name, other_profile)
		frappe.set_user(stranger)
		with self.assertRaisesRegex(frappe.PermissionError, "not a user of counter"):
			get_pos_profile()

	def test_cashier_cannot_submit_or_create_orders_and_invoices(self):
		permissions = {
			(doctype, permission_type): bool(
				frappe.has_permission(doctype, permission_type, user=self.cashier)
			)
			for doctype, permission_type in (
				("Quotation", "read"),
				("Quotation", "write"),
				("Quotation", "create"),
				("Quotation", "print"),
				("Quotation", "submit"),
				("Sales Order", "read"),
				("Sales Order", "create"),
				("Sales Order", "write"),
				("Sales Order", "submit"),
				("Sales Invoice", "read"),
				("Sales Invoice", "print"),
				("Sales Invoice", "create"),
				("Sales Invoice", "write"),
				("Sales Invoice", "submit"),
			)
		}

		self.assertEqual(
			[key for key, allowed in permissions.items() if allowed],
			[
				("Quotation", "read"),
				("Quotation", "write"),
				("Quotation", "create"),
				("Quotation", "print"),
				("Sales Order", "read"),
				("Sales Invoice", "read"),
				("Sales Invoice", "print"),
			],
		)

	def test_unit_rules_are_enforced(self):
		with self.assertRaisesRegex(frappe.ValidationError, "whole number"):
			bill.save_bill(lines=[{"item_code": self.rice, "uom": self.counter.bag, "qty": 1.5}])
		with self.assertRaisesRegex(frappe.ValidationError, "not set up"):
			bill.save_bill(lines=[{"item_code": self.rice, "uom": "Nos", "qty": 1}])
		with self.assertRaisesRegex(frappe.ValidationError, "greater than zero"):
			bill.save_bill(lines=[{"item_code": self.rice, "uom": self.counter.kg, "qty": 0}])
		with self.assertRaisesRegex(frappe.ValidationError, "not available"):
			bill.save_bill(lines=[{"item_code": f"{PREFIX}-MISSING", "qty": 1}])

	def test_list_rate_with_extra_decimals_matches_the_bill_rate(self):
		frappe.set_user("Administrator")
		atta = add_stock_item(
			f"{PREFIX}-ATTA", "Chakki Atta", add_item_group(f"{PREFIX} Flour"), self.counter.kg, []
		)
		add_item_price(self.counter.price_list, atta, self.counter.kg, 12)
		frappe.db.set_value(
			"Item Price",
			{"price_list": self.counter.price_list, "item_code": atta},
			"price_list_rate",
			12.345,
		)
		frappe.set_user(self.cashier)

		product = catalog.get_products(search=atta)["products"][0]
		saved = bill.save_bill(lines=[{"item_code": atta, "uom": self.counter.kg, "qty": 3, "rate": None}])

		self.assertEqual(product["rate"], saved["lines"][0]["rate"])
		self.assertEqual(saved["lines"][0]["amount"], flt(3 * product["rate"], 2))

	def test_held_bills_list_only_open_pos_bills(self):
		held = bill.save_bill(lines=self.rice_lines())
		paid = bill.save_bill(lines=self.rice_lines())
		bill.pay_bill(paid["name"], [{"mode_of_payment": "Cash", "amount": 755}])
		frappe.set_user("Administrator")
		sales_quotation = add_sales_quotation(self.counter)
		frappe.set_user(self.cashier)

		held_bills = {row["name"]: row for row in bill.get_held_bills()}

		self.assertIn(held["name"], held_bills)
		self.assertEqual(held_bills[held["name"]]["item_count"], 2)
		self.assertEqual(held_bills[held["name"]]["grand_total"], 755)
		self.assertNotIn(paid["name"], held_bills)
		self.assertNotIn(sales_quotation, held_bills)
		with self.assertRaises(frappe.DoesNotExistError):
			bill.get_bill(sales_quotation)

	def test_discard_deletes_the_draft(self):
		saved = bill.save_bill(lines=self.rice_lines())

		self.assertEqual(bill.discard_bill(saved["name"]), {"name": saved["name"]})
		self.assertFalse(frappe.db.exists("Quotation", saved["name"]))

	def test_discard_keeps_the_voice_log_of_the_bill(self):
		saved = bill.save_bill(lines=self.rice_lines())
		voice_log = frappe.new_doc(VOICE_LOG_DOCTYPE)
		voice_log.user = frappe.session.user
		voice_log.bill = saved["name"]
		voice_log.insert(ignore_permissions=True)

		bill.discard_bill(saved["name"])

		self.assertFalse(frappe.db.exists("Quotation", saved["name"]))
		self.assertIsNone(frappe.db.get_value(VOICE_LOG_DOCTYPE, voice_log.name, "bill"))

	def test_discard_all_held_bills_deletes_each_or_none(self):
		first = bill.save_bill(lines=self.rice_lines())
		second = bill.save_bill(lines=self.rice_lines())

		self.assertEqual(
			bill.discard_held_bills([first["name"], second["name"]]), [first["name"], second["name"]]
		)
		self.assertFalse(frappe.db.exists("Quotation", {"name": ["in", [first["name"], second["name"]]]}))

		kept = bill.save_bill(lines=self.rice_lines())
		with self.assertRaises(frappe.DoesNotExistError):
			bill.discard_held_bills(frappe.as_json([kept["name"], "SAL-QTN-NOT-A-BILL"]))
		self.assertTrue(frappe.db.exists("Quotation", kept["name"]))

	def test_paid_bill_cannot_be_read_edited_or_discarded(self):
		saved = bill.save_bill(lines=self.rice_lines())
		bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 755}])

		with self.assertRaisesRegex(frappe.ValidationError, "already paid"):
			bill.save_bill(name=saved["name"], lines=self.rice_lines())
		with self.assertRaisesRegex(frappe.ValidationError, "already paid"):
			bill.get_bill(saved["name"])
		with self.assertRaisesRegex(frappe.ValidationError, "already paid"):
			bill.discard_bill(saved["name"])
		with self.assertRaisesRegex(frappe.ValidationError, "already paid"):
			bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 755}])

	def test_pay_completes_order_moves_stock_and_gives_change(self):
		stock_before = get_stock(self.rice, self.counter.warehouse)
		emails_before = frappe.db.count("Email Queue")
		saved = bill.save_bill(lines=self.rice_lines())

		result = bill.pay_bill(
			saved["name"],
			[
				{"mode_of_payment": "Cash", "amount": 500},
				{"mode_of_payment": self.counter.upi, "amount": 300},
			],
		)

		self.assertEqual(result["grand_total"], 755)
		self.assertEqual(result["paid_amount"], 800)
		self.assertEqual(result["change_amount"], 45)
		self.assertEqual(frappe.db.get_value("Quotation", saved["name"], "docstatus"), 1)
		sales_order = frappe.db.get_value(
			"Sales Order",
			result["sales_order"],
			["status", "order_type", "per_delivered", "per_billed", "docstatus"],
			as_dict=True,
		)
		self.assertEqual(
			sales_order,
			{
				"status": "Completed",
				"order_type": "POS",
				"per_delivered": 100,
				"per_billed": 100,
				"docstatus": 1,
			},
		)
		sales_invoice = frappe.get_doc("Sales Invoice", result["sales_invoice"])
		self.assertEqual(sales_invoice.status, "Paid")
		self.assertEqual(sales_invoice.outstanding_amount, 0)
		self.assertEqual((sales_invoice.is_pos, sales_invoice.update_stock), (1, 1))
		self.assertEqual(sales_invoice.pos_profile, self.counter.pos_profile)
		self.assertEqual(
			{row.mode_of_payment: row.amount for row in sales_invoice.payments if row.amount},
			{"Cash": 500, self.counter.upi: 300},
		)
		self.assertEqual(get_stock(self.rice, self.counter.warehouse), flt(stock_before - 6.5))
		self.assertEqual(frappe.db.count("Email Queue"), emails_before)

	def test_non_round_bill_is_paid_against_the_rounded_total(self):
		saved = bill.save_bill(
			lines=[
				{"item_code": self.rice, "uom": self.counter.kg, "qty": 1.5, "rate": None},
				{"item_code": self.rice, "uom": self.counter.bag, "qty": 1, "rate": 574.6},
			]
		)
		self.assertEqual((saved["grand_total"], saved["rounded_total"]), (754.6, 755))

		with self.assertRaisesRegex(frappe.ValidationError, "less than the bill"):
			bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 754.6}])
		result = bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 1000.004}])

		self.assertEqual(
			(result["grand_total"], result["paid_amount"], result["change_amount"]), (755, 1000, 245)
		)
		sales_invoice = frappe.get_doc("Sales Invoice", result["sales_invoice"])
		self.assertEqual((sales_invoice.grand_total, sales_invoice.rounding_adjustment), (754.6, 0.4))
		self.assertEqual(sales_invoice.outstanding_amount, 0)
		self.assertEqual(sales_invoice.owner, self.cashier)

	def test_pay_needs_sales_invoice_as_the_pos_invoice_type(self):
		saved = bill.save_bill(lines=self.rice_lines())
		frappe.db.set_single_value("POS Settings", "invoice_type", "POS Invoice")
		try:
			with self.assertRaisesRegex(frappe.ValidationError, "Invoice Type to Sales Invoice"):
				bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 755}])
		finally:
			frappe.db.set_single_value("POS Settings", "invoice_type", "Sales Invoice")
		self.assertEqual(frappe.db.get_value("Quotation", saved["name"], "docstatus"), 0)

	def test_pay_refuses_a_shift_from_an_earlier_day(self):
		saved = bill.save_bill(lines=self.rice_lines())
		started = frappe.db.get_value("POS Opening Entry", self.shift["name"], "period_start_date")
		frappe.db.set_value(
			"POS Opening Entry", self.shift["name"], "period_start_date", add_days(started, -1)
		)
		try:
			with self.assertRaisesRegex(frappe.ValidationError, "Close it and open a new shift"):
				bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 755}])
		finally:
			frappe.db.set_value("POS Opening Entry", self.shift["name"], "period_start_date", started)

	def test_underpay_and_non_cash_overpay_are_rejected(self):
		saved = bill.save_bill(lines=self.rice_lines())

		with self.assertRaisesRegex(frappe.ValidationError, "less than the bill"):
			bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 700}])
		with self.assertRaisesRegex(frappe.ValidationError, "Only cash can give change"):
			bill.pay_bill(
				saved["name"],
				[
					{"mode_of_payment": "Cash", "amount": 100},
					{"mode_of_payment": self.counter.upi, "amount": 800},
				],
			)
		with self.assertRaisesRegex(frappe.ValidationError, "not allowed"):
			bill.pay_bill(saved["name"], [{"mode_of_payment": "Cheque", "amount": 755}])
		with self.assertRaisesRegex(frappe.ValidationError, "negative"):
			bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": -1}])
		self.assertEqual(frappe.db.get_value("Quotation", saved["name"], "docstatus"), 0)

	def test_change_is_refused_when_a_non_cash_mode_posts_to_the_cash_account(self):
		frappe.set_user("Administrator")
		cash_account = frappe.get_cached_value("Company", self.counter.company, "default_cash_account")
		shared_mode = add_mode_of_payment(f"{PREFIX} Wallet", self.counter.company, cash_account)
		pos_profile = frappe.get_doc("POS Profile", self.counter.pos_profile)
		pos_profile.append("payments", {"mode_of_payment": shared_mode})
		pos_profile.save()
		frappe.set_user(self.cashier)
		saved = bill.save_bill(lines=self.rice_lines())

		with self.assertRaisesRegex(frappe.ValidationError, "change cannot be given"):
			bill.pay_bill(
				saved["name"],
				[{"mode_of_payment": "Cash", "amount": 500}, {"mode_of_payment": shared_mode, "amount": 300}],
			)

	def test_pay_needs_an_open_shift(self):
		frappe.set_user(self.counter.second_cashier)
		saved = bill.save_bill(lines=self.rice_lines())

		with self.assertRaisesRegex(frappe.ValidationError, "Open a shift"):
			bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 755}])

	def test_missing_walk_in_customer_is_a_clear_error(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value(SETTINGS_DOCTYPE, "walk_in_customer", None)
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)
		frappe.set_user(self.cashier)
		try:
			with self.assertRaisesRegex(frappe.ValidationError, "walk-in customer"):
				bill.save_bill(lines=self.rice_lines())
		finally:
			frappe.set_user("Administrator")
			save_settings(self.counter.pos_profile, self.counter.walk_in_customer, None)

	def test_discount_codes_are_refused_until_commera_supports_pos(self):
		with self.assertRaisesRegex(frappe.ValidationError, "Discount codes"):
			bill.save_bill(lines=self.rice_lines(), coupon_code="WELCOME10")

	def test_receipt_shows_fractional_qty_with_unit(self):
		saved = bill.save_bill(
			lines=[
				{"item_code": self.rice, "uom": self.counter.kg, "qty": 1.5, "rate": 100},
				{"item_code": self.rice, "uom": self.counter.bag, "qty": 1, "rate": None},
			]
		)
		result = bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 1000}])

		receipt = bill.get_receipt_html(result["sales_invoice"])

		self.assertIn(f"1.5 {self.counter.kg}", receipt["html"])
		self.assertIn(f"1 {self.counter.bag}", receipt["html"])
		self.assertIn(result["sales_invoice"], receipt["html"])
		self.assertIn("You saved INR 30.00", receipt["html"])
		self.assertIn("Change", receipt["html"])

	def test_estimate_prints_an_open_bill_without_payment_lines(self):
		saved = bill.save_bill(customer=self.counter.regular_customer, lines=self.rice_lines())

		estimate = bill.get_estimate_html(saved["name"])["html"]

		self.assertIn("ESTIMATE", estimate)
		self.assertIn(saved["name"], estimate)
		self.assertIn("Sona Rice", estimate)
		self.assertIn(f"1.5 {self.counter.kg}", estimate)
		self.assertIn(f"1 {self.counter.bag}", estimate)
		self.assertIn("INR 755.00", estimate)
		self.assertNotIn("Qty 2.5", estimate)
		self.assertIn(f"{PREFIX} Regular", estimate)
		for receipt_word in ("Paid", "Change", "TAX INVOICE", "Cash"):
			self.assertNotIn(receipt_word, estimate)
		self.assertEqual(frappe.db.get_value("Quotation", saved["name"], "docstatus"), 0)

	def test_estimate_leaves_out_the_walk_in_customer(self):
		saved = bill.save_bill(lines=self.rice_lines())

		estimate = bill.get_estimate_html(saved["name"])["html"]

		self.assertNotIn(f"{PREFIX} Walk In", estimate)
		self.assertNotIn("Customer:", estimate)

	def test_estimate_is_refused_for_other_counters_sales_quotations_and_paid_bills(self):
		frappe.set_user("Administrator")
		other_profile = add_pos_profile(
			f"{PREFIX}E", self.counter.company, self.counter.warehouse, self.counter.price_list, ["Cash"]
		)
		other_cashier = f"{PREFIX.lower()}-estimate@example.com"
		add_user(other_cashier, [POS_CASHIER_ROLE, "Commera User"])
		add_profile_user(other_profile, other_cashier)
		sales_quotation = add_sales_quotation(self.counter)
		frappe.set_user(self.cashier)
		saved = bill.save_bill(lines=self.rice_lines())

		with self.assertRaises(frappe.DoesNotExistError):
			bill.get_estimate_html(sales_quotation)
		frappe.set_user(other_cashier)
		with self.assertRaises(frappe.DoesNotExistError):
			bill.get_estimate_html(saved["name"])
		frappe.set_user(self.cashier)
		bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 755}])
		with self.assertRaisesRegex(frappe.ValidationError, "already paid"):
			bill.get_estimate_html(saved["name"])

	def set_allow_rate_change(self, value: int):
		frappe.set_user("Administrator")
		pos_profile = frappe.get_doc("POS Profile", self.counter.pos_profile)
		pos_profile.allow_rate_change = value
		pos_profile.save()
		frappe.set_user(self.cashier)

	def rice_lines(self) -> list[dict]:
		return [
			{"item_code": self.rice, "uom": self.counter.kg, "qty": 1.5, "rate": None},
			{"item_code": self.rice, "uom": self.counter.bag, "qty": 1, "rate": None},
		]


def add_counter(prefix: str) -> frappe._dict:
	after_install()
	company = frappe.defaults.get_global_default("company")
	frappe.db.set_single_value("POS Settings", "invoice_type", "Sales Invoice")
	kg = f"{prefix} Kg"
	bag = f"{prefix} Bag"
	add_uom(kg, whole_number=0)
	add_uom(bag, whole_number=1)
	warehouse = add_warehouse(company, f"{prefix} Counter")
	price_list = add_price_list(f"{prefix} Selling")
	rice = add_stock_item(f"{prefix}-RICE", "Sona Rice", add_item_group(f"{prefix} Grains"), kg, [(bag, 5)])
	add_item_price(price_list, rice, kg, 120)
	add_item_price(price_list, rice, bag, 575)
	make_stock_entry(item_code=rice, target=warehouse, qty=100, rate=50, company=company)

	upi = add_mode_of_payment(f"{prefix} UPI", company)
	pos_profile = add_pos_profile(prefix, company, warehouse, price_list, ["Cash", upi], allow_rate_change=1)
	walk_in_customer = add_customer(f"{prefix} Walk In")
	save_settings(pos_profile, walk_in_customer, None)
	cashier = f"{prefix.lower()}-cashier@example.com"
	second_cashier = f"{prefix.lower()}-second@example.com"
	add_user(cashier, [POS_CASHIER_ROLE, "Commera User"])
	add_user(second_cashier, [POS_CASHIER_ROLE, "Commera User"])
	add_profile_user(pos_profile, cashier)
	add_profile_user(pos_profile, second_cashier)
	return frappe._dict(
		company=company,
		warehouse=warehouse,
		price_list=price_list,
		rice=rice,
		kg=kg,
		bag=bag,
		upi=upi,
		pos_profile=pos_profile,
		walk_in_customer=walk_in_customer,
		regular_customer=add_customer(f"{prefix} Regular"),
		cashier=cashier,
		second_cashier=second_cashier,
	)


def add_stock_item(item_code: str, item_name: str, item_group: str, stock_uom: str, uoms) -> str:
	item = frappe.new_doc("Item")
	item.item_code = item_code
	item.item_name = item_name
	item.item_group = item_group
	item.stock_uom = stock_uom
	item.is_stock_item = 1
	for uom, conversion_factor in uoms:
		item.append("uoms", {"uom": uom, "conversion_factor": conversion_factor})
	item.insert()
	return item.name


def add_mode_of_payment(mode_name: str, company: str, account: str | None = None) -> str:
	mode_of_payment = frappe.new_doc("Mode of Payment")
	mode_of_payment.mode_of_payment = mode_name
	mode_of_payment.type = "Bank"
	mode_of_payment.append(
		"accounts", {"company": company, "default_account": account or add_bank_account(mode_name, company)}
	)
	mode_of_payment.insert()
	return mode_of_payment.name


def add_bank_account(account_name: str, company: str) -> str:
	account = frappe.new_doc("Account")
	account.account_name = account_name
	account.company = company
	account.parent_account = frappe.db.get_value(
		"Account", {"company": company, "account_type": "Bank", "is_group": 1}
	)
	account.account_type = "Bank"
	account.insert()
	return account.name


def add_pos_profile(
	prefix: str,
	company: str,
	warehouse: str,
	price_list: str,
	modes: list[str],
	allow_rate_change: int = 0,
) -> str:
	company_details = frappe.db.get_value(
		"Company", company, ["default_currency", "write_off_account", "cost_center"], as_dict=True
	)
	pos_profile = frappe.new_doc("POS Profile")
	pos_profile.__newname = f"{prefix} Counter"
	pos_profile.company = company
	pos_profile.warehouse = warehouse
	pos_profile.currency = company_details.default_currency
	pos_profile.selling_price_list = price_list
	pos_profile.update_stock = 1
	pos_profile.allow_rate_change = allow_rate_change
	pos_profile.write_off_account = company_details.write_off_account
	pos_profile.write_off_cost_center = company_details.cost_center
	pos_profile.cost_center = company_details.cost_center
	for index, mode_of_payment in enumerate(modes):
		pos_profile.append("payments", {"mode_of_payment": mode_of_payment, "default": int(index == 0)})
	pos_profile.insert()
	return pos_profile.name


def add_profile_user(pos_profile: str, user: str):
	profile = frappe.get_doc("POS Profile", pos_profile)
	profile.append("applicable_for_users", {"user": user, "default": 1})
	profile.save()


def add_sales_quotation(counter) -> str:
	quotation = frappe.new_doc("Quotation")
	quotation.quotation_to = "Customer"
	quotation.party_name = counter.regular_customer
	quotation.order_type = "Sales"
	quotation.company = counter.company
	quotation.selling_price_list = counter.price_list
	quotation.append("items", {"item_code": counter.rice, "uom": counter.kg, "qty": 1})
	quotation.insert()
	return quotation.name


def get_stock(item_code: str, warehouse: str) -> float:
	return flt(frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "actual_qty"))


def add_customer_with_phone(customer_name: str, mobile_no: str) -> str:
	return catalog.create_customer(customer_name, mobile_no)["name"]
