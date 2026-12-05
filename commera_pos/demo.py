import frappe
from frappe.utils import flt
from frappe.utils.password import update_password

from commera_pos.install import POS_CASHIER_ROLE

COMPANY = "Lifestyle Demo"
WAREHOUSE = "Stores - LSD"
POS_PROFILE = "Main Counter"
WALK_IN_CUSTOMER = "Walk-in Customer"
GROCERIES = "Groceries"
CASH = "Cash"
UPI = "UPI"
UPI_ACCOUNT = "UPI Collections"
BAG_UOM = "Bag 5 Kg"
CASHIER_EMAIL = "cashier@pos.localhost"
CASHIER_PASSWORD = "cashier"
OPENING_QTY = 50

GROCERY_ITEMS = [
	{
		"item_code": "POS-RICE",
		"item_name": "Basmati Rice",
		"stock_uom": "Kg",
		"barcode": "8901234567890",
		"rate": 120,
	},
	{
		"item_code": "POS-SUGAR",
		"item_name": "Sugar",
		"stock_uom": "Kg",
		"barcode": "8901234567891",
		"rate": 48,
	},
	{
		"item_code": "POS-MILK",
		"item_name": "Milk 1 L",
		"stock_uom": "Nos",
		"barcode": "8901234567892",
		"rate": 64,
	},
	{
		"item_code": "POS-BREAD",
		"item_name": "Brown Bread",
		"stock_uom": "Nos",
		"barcode": "8901234567893",
		"rate": 45,
	},
	{
		"item_code": "POS-EGGS",
		"item_name": "Eggs (12)",
		"stock_uom": "Nos",
		"barcode": "8901234567894",
		"rate": 84,
	},
	{
		"item_code": "POS-TEA",
		"item_name": "Tea 250 g",
		"stock_uom": "Nos",
		"barcode": "8901234567895",
		"rate": 140,
	},
]
RICE_BAG = {"item_code": "POS-RICE", "uom": BAG_UOM, "conversion_factor": 5, "rate": 575}


def setup_demo():
	price_list = get_selling_price_list()
	add_uoms()
	add_item_group()
	add_grocery_items(price_list)
	add_item_images()
	add_upi_mode_of_payment()
	add_walk_in_customer()
	add_cashier()
	add_pos_profile(price_list)
	save_pos_settings()
	add_opening_stock(price_list)
	frappe.db.commit()


def get_selling_price_list() -> str:
	return frappe.db.get_single_value("Commera Settings", "default_price_list") or frappe.db.get_single_value(
		"Selling Settings", "selling_price_list"
	)


def add_uoms():
	if not frappe.db.exists("UOM", BAG_UOM):
		uom = frappe.new_doc("UOM")
		uom.uom_name = BAG_UOM
		uom.must_be_whole_number = 1
		uom.insert()
	frappe.db.set_value("UOM", "Kg", "must_be_whole_number", 0)


def add_item_group():
	if frappe.db.exists("Item Group", GROCERIES):
		return
	item_group = frappe.new_doc("Item Group")
	item_group.item_group_name = GROCERIES
	item_group.parent_item_group = "All Item Groups"
	item_group.insert()


def add_grocery_items(price_list: str):
	existing_items = set(
		frappe.get_all(
			"Item", filters={"name": ["in", [row["item_code"] for row in GROCERY_ITEMS]]}, pluck="name"
		)
	)
	for row in GROCERY_ITEMS:
		if row["item_code"] in existing_items:
			continue
		item = frappe.new_doc("Item")
		item.item_code = row["item_code"]
		item.item_name = row["item_name"]
		item.item_group = GROCERIES
		item.stock_uom = row["stock_uom"]
		item.is_stock_item = 1
		item.valuation_rate = flt(row["rate"]) * 0.7
		item.append("barcodes", {"barcode": row["barcode"]})
		if row["item_code"] == RICE_BAG["item_code"]:
			item.append("uoms", {"uom": BAG_UOM, "conversion_factor": RICE_BAG["conversion_factor"]})
		item.insert()

	prices = [
		{"item_code": row["item_code"], "uom": row["stock_uom"], "rate": row["rate"]} for row in GROCERY_ITEMS
	]
	prices.append(RICE_BAG)
	existing_prices = {
		(price.item_code, price.uom)
		for price in frappe.get_all(
			"Item Price",
			filters={"price_list": price_list, "item_code": ["in", [price["item_code"] for price in prices]]},
			fields=["item_code", "uom"],
		)
	}
	for price in prices:
		if (price["item_code"], price["uom"]) in existing_prices:
			continue
		item_price = frappe.new_doc("Item Price")
		item_price.price_list = price_list
		item_price.item_code = price["item_code"]
		item_price.uom = price["uom"]
		item_price.price_list_rate = price["rate"]
		item_price.insert()


def add_item_images():
	items_without_image = frappe.get_all(
		"Item",
		filters={"name": ["in", [row["item_code"] for row in GROCERY_ITEMS]], "image": ["is", "not set"]},
		pluck="name",
	)
	for item_code in items_without_image:
		file_name = f"{frappe.scrub(item_code)}.webp"
		with open(frappe.get_app_path("commera_pos", "demo_images", file_name), "rb") as image_file:
			content = image_file.read()
		file = frappe.new_doc("File")
		file.file_name = file_name
		file.content = content
		file.is_private = 0
		file.attached_to_doctype = "Item"
		file.attached_to_name = item_code
		file.attached_to_field = "image"
		file.insert()
		frappe.db.set_value("Item", item_code, "image", file.file_url)


def add_upi_mode_of_payment():
	upi_account = add_upi_account()
	if frappe.db.exists("Mode of Payment", UPI):
		mode_of_payment = frappe.get_doc("Mode of Payment", UPI)
	else:
		mode_of_payment = frappe.new_doc("Mode of Payment")
		mode_of_payment.mode_of_payment = UPI
		mode_of_payment.type = "Bank"
	company_row = next((row for row in mode_of_payment.accounts if row.company == COMPANY), None)
	if company_row and company_row.default_account == upi_account:
		return
	if company_row:
		company_row.default_account = upi_account
	else:
		mode_of_payment.append("accounts", {"company": COMPANY, "default_account": upi_account})
	mode_of_payment.save()


def add_upi_account() -> str:
	account_name = frappe.db.get_value("Account", {"account_name": UPI_ACCOUNT, "company": COMPANY})
	if account_name:
		return account_name
	account = frappe.new_doc("Account")
	account.account_name = UPI_ACCOUNT
	account.company = COMPANY
	account.parent_account = frappe.db.get_value(
		"Account", {"company": COMPANY, "account_type": "Bank", "is_group": 1}
	)
	account.account_type = "Bank"
	account.insert()
	return account.name


def add_walk_in_customer():
	if frappe.db.exists("Customer", WALK_IN_CUSTOMER):
		return
	customer = frappe.new_doc("Customer")
	customer.customer_name = WALK_IN_CUSTOMER
	customer.customer_type = "Individual"
	customer.customer_group = frappe.db.get_single_value("Selling Settings", "customer_group")
	customer.territory = frappe.db.get_single_value("Selling Settings", "territory")
	customer.insert()


def add_cashier():
	if not frappe.db.exists("User", CASHIER_EMAIL):
		user = frappe.new_doc("User")
		user.email = CASHIER_EMAIL
		user.first_name = "Counter"
		user.last_name = "Cashier"
		user.send_welcome_email = 0
		user.role_profile_name = POS_CASHIER_ROLE
		user.insert()
	update_password(CASHIER_EMAIL, CASHIER_PASSWORD)


def add_pos_profile(price_list: str):
	if frappe.db.exists("POS Profile", POS_PROFILE):
		frappe.db.set_value("POS Profile", POS_PROFILE, "allow_rate_change", 1)
		return
	company = frappe.db.get_value(
		"Company", COMPANY, ["default_currency", "write_off_account", "cost_center"], as_dict=True
	)
	pos_profile = frappe.new_doc("POS Profile")
	pos_profile.__newname = POS_PROFILE
	pos_profile.company = COMPANY
	pos_profile.warehouse = WAREHOUSE
	pos_profile.currency = company.default_currency
	pos_profile.selling_price_list = price_list
	pos_profile.customer = WALK_IN_CUSTOMER
	pos_profile.update_stock = 1
	pos_profile.allow_rate_change = 1
	pos_profile.allow_discount_change = 1
	pos_profile.write_off_account = company.write_off_account
	pos_profile.write_off_cost_center = company.cost_center
	pos_profile.cost_center = company.cost_center
	pos_profile.write_off_limit = 1
	pos_profile.append("payments", {"mode_of_payment": CASH, "default": 1})
	pos_profile.append("payments", {"mode_of_payment": UPI})
	for user in ("Administrator", CASHIER_EMAIL):
		pos_profile.append("applicable_for_users", {"user": user, "default": 1})
	pos_profile.insert()


def save_pos_settings():
	settings = frappe.get_single("Commera POS Settings")
	settings.pos_profile = POS_PROFILE
	settings.walk_in_customer = WALK_IN_CUSTOMER
	settings.favorites_item_group = GROCERIES
	settings.save()


def add_opening_stock(price_list: str):
	stocked_items = set(
		frappe.get_all("Bin", filters={"warehouse": WAREHOUSE, "actual_qty": [">", 0]}, pluck="item_code")
	)
	receive_stock(
		{item.name: OPENING_QTY for item in get_stock_items() if item.name not in stocked_items}, price_list
	)


def restock_demo():
	stock_levels = {
		stock_bin.item_code: flt(stock_bin.actual_qty)
		for stock_bin in frappe.get_all(
			"Bin", filters={"warehouse": WAREHOUSE}, fields=["item_code", "actual_qty"]
		)
	}
	receive_stock(
		{
			item.name: OPENING_QTY - stock_levels.get(item.name, 0)
			for item in get_stock_items()
			if stock_levels.get(item.name, 0) < OPENING_QTY
		},
		get_selling_price_list(),
	)
	frappe.db.commit()


def get_stock_items() -> list:
	return frappe.get_all(
		"Item",
		filters={"is_stock_item": 1, "has_variants": 0, "disabled": 0, "is_fixed_asset": 0},
		fields=["name", "stock_uom", "valuation_rate"],
	)


def receive_stock(quantities: dict, price_list: str):
	if not quantities:
		return

	selling_rates = {
		price.item_code: price.price_list_rate
		for price in frappe.get_all(
			"Item Price",
			filters={"price_list": price_list, "item_code": ["in", list(quantities)]},
			fields=["item_code", "price_list_rate"],
		)
	}
	items = {item.name: item for item in get_stock_items() if item.name in quantities}

	stock_entry = frappe.new_doc("Stock Entry")
	stock_entry.stock_entry_type = "Material Receipt"
	stock_entry.company = COMPANY
	for item_code, qty in quantities.items():
		item = items[item_code]
		stock_entry.append(
			"items",
			{
				"item_code": item_code,
				"qty": qty,
				"uom": item.stock_uom,
				"t_warehouse": WAREHOUSE,
				"basic_rate": flt(item.valuation_rate) or flt(selling_rates.get(item_code)) * 0.7 or 100,
			},
		)
	stock_entry.insert()
	stock_entry.submit()
