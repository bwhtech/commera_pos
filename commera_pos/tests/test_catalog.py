import frappe
from erpnext.controllers.item_variant import create_variant
from erpnext.stock.doctype.stock_entry.stock_entry_utils import make_stock_entry
from frappe.tests import IntegrationTestCase
from frappe.utils import random_string

from commera_pos.api import catalog
from commera_pos.context import SETTINGS_DOCTYPE
from commera_pos.install import POS_CASHIER_ROLE, after_install

PREFIX = f"TPOS{random_string(4).upper()}"
CASHIER = "test-pos-cashier@example.com"
OUTSIDER = "test-pos-outsider@example.com"
CUSTOMER_SEARCH_COUNT = 65


class TestCatalog(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		after_install()
		cls.company = frappe.defaults.get_global_default("company")
		cls.warehouse = add_warehouse(cls.company, f"{PREFIX} Counter")
		cls.other_warehouse = add_warehouse(cls.company, f"{PREFIX} Backroom")
		cls.price_list = add_price_list(f"{PREFIX} Selling")
		cls.item_group = add_item_group(f"{PREFIX} Snacks")
		cls.favorites_group = add_item_group(f"{PREFIX} Favorites")
		add_uom(f"{PREFIX} Box", whole_number=1)
		add_uom(f"{PREFIX} Crate", whole_number=1)

		cls.chips = add_item(
			"CHIPS",
			"Masala Chips",
			cls.item_group,
			barcodes=[(f"{PREFIX}0001", None), (f"{PREFIX}0002", f"{PREFIX} Box")],
			uoms=[(f"{PREFIX} Box", 10), (f"{PREFIX} Crate", 50)],
		)
		cls.cola = add_item(
			"COLA", "Cola Can", cls.favorites_group, uoms=[(f"{PREFIX} Box", 12)], sales_uom=f"{PREFIX} Box"
		)
		cls.disabled_item = add_item("OLD", "Masala Old", cls.item_group, disabled=1)
		add_item_price(cls.price_list, cls.chips, None, 20)
		add_item_price(cls.price_list, cls.chips, f"{PREFIX} Crate", 900)
		add_item_price(cls.price_list, cls.cola, "Nos", 40)
		add_item_price(cls.price_list, cls.cola, f"{PREFIX} Box", 450)

		make_stock_entry(item_code=cls.chips, target=cls.warehouse, qty=7, rate=10, company=cls.company)
		make_stock_entry(
			item_code=cls.chips, target=cls.other_warehouse, qty=100, rate=10, company=cls.company
		)

		cls.pos_profile = add_pos_profile(cls.company, cls.warehouse, cls.price_list)
		cls.walk_in_customer = add_customer(f"{PREFIX} Walk In")
		save_settings(cls.pos_profile, cls.walk_in_customer, cls.favorites_group)
		add_user(CASHIER, [POS_CASHIER_ROLE, "Commera User"])
		add_user(OUTSIDER, [])

	@classmethod
	def tearDownClass(cls):
		super().tearDownClass()
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)

	def setUp(self):
		frappe.set_user(CASHIER)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_context_comes_from_the_pos_profile(self):
		context = catalog.get_pos_context()

		self.assertEqual(context["pos_profile"], self.pos_profile)
		self.assertEqual(context["warehouse"], self.warehouse)
		self.assertEqual(context["price_list"], self.price_list)
		self.assertEqual(context["walk_in_customer"], self.walk_in_customer)
		self.assertEqual(context["walk_in_customer_name"], f"{PREFIX} Walk In")
		self.assertEqual(context["favorites_item_group"], self.favorites_group)
		self.assertEqual(context["allow_rate_change"], 0)
		self.assertIsInstance(context["rounds_total"], bool)
		self.assertEqual(
			context["payment_modes"], [{"mode_of_payment": "Cash", "type": "Cash", "is_default": 1}]
		)
		group_names = [item_group["name"] for item_group in context["item_groups"]]
		self.assertIn(self.item_group, group_names)
		self.assertIn(self.favorites_group, group_names)

	def test_search_matches_name_code_and_barcode(self):
		frappe.set_user(CASHIER)
		by_name = catalog.get_products(search="masala chips")
		by_code = catalog.get_products(search=f"{PREFIX}-CHIPS")
		by_barcode = catalog.get_products(search=f"{PREFIX}0002")

		for result in (by_name, by_code, by_barcode):
			self.assertEqual([product["item_code"] for product in result["products"]], [self.chips])
			self.assertEqual(result["total"], 1)

	def test_disabled_items_are_hidden(self):
		result = catalog.get_products(search="masala")
		self.assertNotIn(self.disabled_item, [product["item_code"] for product in result["products"]])

	def test_item_group_and_favorites_filter(self):
		by_group = catalog.get_products(item_group=self.item_group)
		favorites = catalog.get_products(item_group=self.item_group, favorites=1)

		self.assertEqual([product["item_code"] for product in by_group["products"]], [self.chips])
		self.assertEqual([product["item_code"] for product in favorites["products"]], [self.cola])

	def test_counter_item_groups_limit_what_is_sold(self):
		save_counter_item_groups(self.pos_profile, [self.item_group])
		self.addCleanup(save_counter_item_groups, self.pos_profile, [])

		shown = [product["item_code"] for product in catalog.get_products(search=PREFIX)["products"]]
		group_names = [item_group["name"] for item_group in catalog.get_pos_context()["item_groups"]]

		self.assertEqual(shown, [self.chips])
		self.assertEqual(catalog.get_products(item_group=self.favorites_group)["total"], 0)
		self.assertNotIn(self.favorites_group, group_names)

	def test_paging_reports_the_full_total(self):
		first_page = catalog.get_products(search=PREFIX, page_length=1)
		second_page = catalog.get_products(search=PREFIX, start=1, page_length=1)

		self.assertEqual(first_page["total"], 2)
		self.assertEqual(len(first_page["products"]), 1)
		self.assertNotEqual(first_page["products"][0]["item_code"], second_page["products"][0]["item_code"])

	def test_uom_price_is_own_price_else_stock_price_times_factor(self):
		chips = get_product(self.chips)
		rates = {unit["uom"]: unit["rate"] for unit in chips["uoms"]}

		self.assertEqual(chips["default_uom"], "Nos")
		self.assertEqual(chips["rate"], 20)
		self.assertEqual(rates, {"Nos": 20, f"{PREFIX} Box": 200, f"{PREFIX} Crate": 900})
		self.assertEqual([unit["uom"] for unit in chips["uoms"]], ["Nos", f"{PREFIX} Box", f"{PREFIX} Crate"])
		self.assertEqual(
			{unit["uom"]: unit["must_be_whole_number"] for unit in chips["uoms"]}[f"{PREFIX} Box"], 1
		)

	def test_rate_is_for_the_sales_uom(self):
		cola = get_product(self.cola)

		self.assertEqual(cola["default_uom"], f"{PREFIX} Box")
		self.assertEqual(cola["rate"], 450)

	def test_stock_is_from_the_pos_profile_warehouse(self):
		self.assertEqual(get_product(self.chips)["stock_qty"], 7)
		self.assertEqual(get_product(self.cola)["stock_qty"], 0)

	def test_barcode_returns_product_and_scanned_uom(self):
		frappe.set_user(CASHIER)
		with_uom = catalog.get_product_by_barcode(f"{PREFIX}0002")
		without_uom = catalog.get_product_by_barcode(f" {PREFIX}0001 ")

		self.assertEqual(with_uom["item_code"], self.chips)
		self.assertEqual(with_uom["scanned_uom"], f"{PREFIX} Box")
		self.assertEqual(with_uom["stock_qty"], 7)
		self.assertIsNone(without_uom["scanned_uom"])

	def test_unknown_barcode_throws(self):
		with self.assertRaises(frappe.DoesNotExistError):
			catalog.get_product_by_barcode(f"{PREFIX}9999")

	def test_customer_search_finds_rows_beyond_the_first_sixty(self):
		for index in range(CUSTOMER_SEARCH_COUNT):
			add_customer(f"{PREFIX} Customer {index:03d}", mobile_no=f"98765{index:05d}")
		frappe.set_user(CASHIER)

		by_mobile = catalog.search_customers(search=f"98765{CUSTOMER_SEARCH_COUNT - 1:05d}")
		by_name = catalog.search_customers(search=f"{PREFIX} Customer 064")
		limited = catalog.search_customers(search=f"{PREFIX} Customer", limit=5)

		self.assertEqual([row["customer_name"] for row in by_mobile], [f"{PREFIX} Customer 064"])
		self.assertEqual([row["mobile_no"] for row in by_name], [f"98765{CUSTOMER_SEARCH_COUNT - 1:05d}"])
		self.assertEqual(len(limited), 5)

	def test_create_customer_strips_input_and_saves_mobile(self):
		frappe.set_user(CASHIER)
		customer = catalog.create_customer(f"  {PREFIX} Asha  ", "  +91 98765 43210 ")

		self.assertEqual(customer["customer_name"], f"{PREFIX} Asha")
		self.assertEqual(customer["mobile_no"], "+91 98765 43210")
		self.assertEqual(frappe.db.get_value("Customer", customer["name"], "mobile_no"), "+91 98765 43210")
		self.assertTrue(frappe.db.get_value("Customer", customer["name"], "customer_primary_contact"))

	def test_create_customer_rejects_bad_input(self):
		with self.assertRaises(frappe.InvalidPhoneNumberError):
			catalog.create_customer(f"{PREFIX} Ravi", "call me maybe")
		with self.assertRaises(frappe.ValidationError):
			catalog.create_customer("   ")

	def test_create_customer_needs_create_permission(self):
		frappe.set_user(OUTSIDER)
		with self.assertRaises(frappe.PermissionError):
			catalog.create_customer(f"{PREFIX} Nobody")

	def test_variant_image_falls_back_to_template_then_commera_photo(self):
		frappe.set_user("Administrator")
		size = add_item_attribute(f"{PREFIX} Size", ["S", "M"])
		shirt = add_variant(add_template("TEE", self.item_group, size, image="/files/pos-tee.png"), size, "S")
		cap = add_variant(add_template("CAP", self.item_group, size), size, "M")
		color_option = f"{PREFIX} Cap - Red"
		add_child_row("Color Size Item", color_option, "sizes", 1, item_code=cap, size="M")
		add_child_row("Website Slideshow Item", color_option, "images", 2, image="/files/pos-cap-back.png")
		add_child_row("Website Slideshow Item", color_option, "images", 1, image="/files/pos-cap-front.png")
		frappe.set_user(CASHIER)

		self.assertEqual(get_product(shirt)["image"], "/files/pos-tee.png")
		self.assertEqual(get_product(cap)["image"], "/files/pos-cap-front.png")

	def test_missing_pos_profile_throws(self):
		frappe.db.set_single_value(SETTINGS_DOCTYPE, "pos_profile", None)
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)
		frappe.set_user(OUTSIDER)
		try:
			with self.assertRaisesRegex(frappe.ValidationError, "No POS Profile"):
				catalog.get_pos_context()
		finally:
			frappe.set_user("Administrator")
			save_settings(self.pos_profile, self.walk_in_customer, self.favorites_group)


def get_product(item_code: str) -> dict:
	return catalog.get_products(search=item_code)["products"][0]


def add_warehouse(company: str, warehouse_name: str) -> str:
	warehouse = frappe.new_doc("Warehouse")
	warehouse.warehouse_name = warehouse_name
	warehouse.company = company
	warehouse.insert()
	return warehouse.name


def add_price_list(price_list_name: str) -> str:
	price_list = frappe.new_doc("Price List")
	price_list.price_list_name = price_list_name
	price_list.currency = frappe.db.get_value(
		"Company", frappe.defaults.get_global_default("company"), "default_currency"
	)
	price_list.selling = 1
	price_list.insert()
	return price_list.name


def add_item_group(item_group_name: str) -> str:
	item_group = frappe.new_doc("Item Group")
	item_group.item_group_name = item_group_name
	item_group.parent_item_group = "All Item Groups"
	item_group.insert()
	return item_group.name


def add_uom(uom_name: str, whole_number: int):
	uom = frappe.new_doc("UOM")
	uom.uom_name = uom_name
	uom.must_be_whole_number = whole_number
	uom.insert()


def add_item(
	code: str,
	item_name: str,
	item_group: str,
	barcodes=(),
	uoms=(),
	sales_uom: str | None = None,
	disabled: int = 0,
) -> str:
	item = frappe.new_doc("Item")
	item.item_code = f"{PREFIX}-{code}"
	item.item_name = item_name
	item.item_group = item_group
	item.stock_uom = "Nos"
	item.is_stock_item = 1
	item.disabled = disabled
	for barcode, uom in barcodes:
		item.append("barcodes", {"barcode": barcode, "uom": uom})
	for uom, conversion_factor in uoms:
		item.append("uoms", {"uom": uom, "conversion_factor": conversion_factor})
	item.sales_uom = sales_uom
	item.insert()
	return item.name


def add_item_price(price_list: str, item_code: str, uom: str | None, rate: float):
	item_price = frappe.new_doc("Item Price")
	item_price.price_list = price_list
	item_price.item_code = item_code
	item_price.uom = uom
	item_price.price_list_rate = rate
	item_price.insert()


def add_pos_profile(company: str, warehouse: str, price_list: str) -> str:
	company_details = frappe.db.get_value(
		"Company", company, ["default_currency", "write_off_account", "cost_center"], as_dict=True
	)
	pos_profile = frappe.new_doc("POS Profile")
	pos_profile.__newname = f"{PREFIX} Counter"
	pos_profile.company = company
	pos_profile.warehouse = warehouse
	pos_profile.currency = company_details.default_currency
	pos_profile.selling_price_list = price_list
	pos_profile.write_off_account = company_details.write_off_account
	pos_profile.write_off_cost_center = company_details.cost_center
	pos_profile.cost_center = company_details.cost_center
	pos_profile.append("payments", {"mode_of_payment": "Cash", "default": 1})
	pos_profile.insert()
	return pos_profile.name


def add_customer(customer_name: str, mobile_no: str | None = None) -> str:
	customer = frappe.new_doc("Customer")
	customer.customer_name = customer_name
	customer.customer_type = "Individual"
	customer.mobile_no = mobile_no
	customer.insert()
	return customer.name


def save_settings(pos_profile: str, walk_in_customer: str, favorites_item_group: str):
	settings = frappe.get_single(SETTINGS_DOCTYPE)
	settings.pos_profile = pos_profile
	settings.walk_in_customer = walk_in_customer
	settings.favorites_item_group = favorites_item_group
	settings.save()


def add_user(email: str, roles: list[str]):
	if not frappe.db.exists("User", email):
		user = frappe.new_doc("User")
		user.email = email
		user.first_name = email.split("@")[0]
		user.send_welcome_email = 0
		user.insert()
	user = frappe.get_doc("User", email)
	user.set("roles", [])
	user.add_roles(*roles)


def add_item_attribute(attribute_name: str, values: list[str]) -> str:
	attribute = frappe.new_doc("Item Attribute")
	attribute.attribute_name = attribute_name
	for value in values:
		attribute.append("item_attribute_values", {"attribute_value": value, "abbr": value})
	attribute.insert()
	return attribute.name


def add_template(code: str, item_group: str, attribute: str, image: str | None = None) -> str:
	template = frappe.new_doc("Item")
	template.item_code = f"{PREFIX}-{code}"
	template.item_group = item_group
	template.stock_uom = "Nos"
	template.has_variants = 1
	template.image = image
	template.append("attributes", {"attribute": attribute})
	template.insert()
	return template.name


def add_variant(template: str, attribute: str, value: str) -> str:
	variant = create_variant(template, {attribute: value})
	variant.insert()
	return variant.name


def add_child_row(doctype: str, parent: str, parentfield: str, idx: int, **values):
	row = frappe.new_doc(doctype)
	row.update(
		{
			"parent": parent,
			"parenttype": "Style Attribute Variant",
			"parentfield": parentfield,
			"idx": idx,
			**values,
		}
	)
	row.db_insert()


def save_counter_item_groups(pos_profile_name: str, item_groups: list[str]):
	user = frappe.session.user
	frappe.set_user("Administrator")
	pos_profile = frappe.get_doc("POS Profile", pos_profile_name)
	pos_profile.set("item_groups", [{"item_group": item_group} for item_group in item_groups])
	pos_profile.save()
	frappe.set_user(user)
