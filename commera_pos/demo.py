import frappe
from frappe.utils import flt
from frappe.utils.password import update_password

from commera_pos.commera_pos.doctype.commera_pos_item_alias.commera_pos_item_alias import add_imported_aliases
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
KIRANA_GROUP = "Groceries"
KIRANA_FAVORITES_GROUP = "Daily Essentials"
SPICES_GROUP = "Spices"
KIRANA_UOMS = ("Bag", "Box", "Pack", "Pcs", "Tin")
KIRANA_IMAGE_FOLDER = "kirana"
COMMERA_DEMO_GROUP = "Demo products"
RETIRED_KIRANA_CODES = ("AS-Jeera", "AS-Chanadal", "AS-Matar White", "AS-Udda White", "AS-Sugar")
KIRANA_ITEMS = [
	{
		"item_code": "AS-Atta Ashirvad 5kg",
		"item_name": "Atta Ashirvad 5kg",
		"stock_uom": "Bag",
		"uoms": {"Box": 6},
		"prices": {"Bag": 220, "Box": 1400},
		"image": "atta_ashirvad_5kg.webp",
		"spoken_names": [
			"आशीर्वाद आटा",
			"आशीर्वाद",
			"आटा",
			"aashirvaad aata",
			"ashirwad atta",
			"aata",
		],
		"favorite": True,
	},
	{
		"item_code": "AS-Atta Lalgulab 5kg",
		"item_name": "Atta Lalgulab 5kg",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 200},
		"image": "atta_lalgulab_5kg.webp",
		"spoken_names": [
			"लाल गुलाब आटा",
			"लालगुलाब आटा",
			"लाल गुलाब",
			"आटा",
			"lal gulab atta",
			"lalgulab aata",
		],
	},
	{
		"item_code": "AS-Atta Silver Coin",
		"item_name": "Atta Silver Coin",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 210},
		"image": None,
		"spoken_names": [
			"सिल्वर कॉइन आटा",
			"सिल्वर कॉइन",
			"आटा",
			"silver coin atta",
			"silver coin aata",
		],
	},
	{
		"item_code": "AS-Atta Vidyashree 750g",
		"item_name": "Atta Vidyashree 750g",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 1304.6},
		"image": None,
		"spoken_names": [
			"विद्याश्री आटा",
			"विद्याश्री",
			"आटा",
			"vidyashree atta",
			"vidyashri aata",
		],
	},
	{
		"item_code": "AS-Badi 5kg Green",
		"item_name": "Badi 5kg Green",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 533.5},
		"image": None,
		"spoken_names": [
			"हरी बड़ी",
			"ग्रीन बड़ी",
			"बड़ी",
			"hari badi",
			"green badi",
		],
	},
	{
		"item_code": "AS-Badi 5kg Red",
		"item_name": "Badi 5kg Red",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 533.5},
		"image": None,
		"spoken_names": [
			"लाल बड़ी",
			"रेड बड़ी",
			"बड़ी",
			"laal badi",
			"red badi",
		],
	},
	{
		"item_code": "AS-Badi Green 10/-",
		"item_name": "Badi Green 10/-",
		"stock_uom": "Pack",
		"uoms": {},
		"prices": {"Pack": 411.71},
		"image": None,
		"spoken_names": [
			"हरी बड़ी",
			"ग्रीन बड़ी",
			"बड़ी",
			"hari badi",
			"green badi",
		],
	},
	{
		"item_code": "AS-Badi Red 10/-",
		"item_name": "Badi Red 10/-",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 2882},
		"image": None,
		"spoken_names": [
			"लाल बड़ी",
			"रेड बड़ी",
			"बड़ी",
			"laal badi",
			"red badi",
		],
	},
	{
		"item_code": "AS-Balaji 1kg",
		"item_name": "Balaji 1kg",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 1491.6},
		"image": None,
		"spoken_names": [
			"बालाजी",
			"बालाजी नमकीन",
			"balaji",
			"balaji namkeen",
		],
	},
	{
		"item_code": "AS-Balaji 500g",
		"item_name": "Balaji 500g",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 1513.6},
		"image": None,
		"spoken_names": [
			"बालाजी",
			"बालाजी नमकीन",
			"balaji",
			"balaji namkeen",
		],
	},
	{
		"item_code": "AS-Chanadal Loose",
		"item_name": "Chanadal",
		"stock_uom": "Kg",
		"sales_uom": "Bag",
		"uoms": {"Bag": 30},
		"prices": {"Bag": 3088.8, "Kg": 102.96},
		"image": "chanadal.webp",
		"spoken_names": [
			"चना दाल",
			"चने की दाल",
			"चणा दाल",
			"दाल",
			"chana dal",
			"chane ki dal",
		],
	},
	{
		"item_code": "AS-Dalia 500g",
		"item_name": "Dalia 500g",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 27},
		"image": None,
		"spoken_names": [
			"दलिया",
			"daliya",
			"dalia",
		],
	},
	{
		"item_code": "AS-Dhokla",
		"item_name": "Dhokla",
		"stock_uom": "Pcs",
		"uoms": {},
		"prices": {"Pcs": 93.92},
		"image": None,
		"spoken_names": [
			"ढोकला",
			"dhokla",
		],
	},
	{
		"item_code": "AS-Jeera Loose",
		"item_name": "Jeera",
		"stock_uom": "Kg",
		"sales_uom": "Bag",
		"uoms": {"Bag": 25},
		"prices": {"Bag": 8052, "Kg": 322.08},
		"image": None,
		"spoken_names": [
			"जीरा",
			"ज़ीरा",
			"jeera",
			"jira",
			"zeera",
		],
	},
	{
		"item_code": "AS-Matar White Loose",
		"item_name": "Matar White",
		"stock_uom": "Kg",
		"sales_uom": "Bag",
		"uoms": {"Bag": 30},
		"prices": {"Bag": 1686.3, "Kg": 56.21},
		"image": "matar_white.webp",
		"spoken_names": [
			"सफेद मटर",
			"सफ़ेद मटर",
			"मटर",
			"safed matar",
			"matar",
		],
	},
	{
		"item_code": "AS-Mayur Soda",
		"item_name": "Mayur Soda",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 473},
		"image": None,
		"spoken_names": [
			"मयूर सोडा",
			"मयूर",
			"सोडा",
			"mayur soda",
			"soda",
		],
	},
	{
		"item_code": "AS-Milk 10/-",
		"item_name": "Milk 10/-",
		"stock_uom": "Box",
		"uoms": {},
		"prices": {"Box": 247.5},
		"image": None,
		"spoken_names": [
			"छोटा दूध",
			"दूध",
			"chhota doodh",
			"doodh",
			"dudh",
		],
	},
	{
		"item_code": "AS-Milk 1L",
		"item_name": "Milk 1L",
		"stock_uom": "Box",
		"uoms": {},
		"prices": {"Box": 825},
		"image": None,
		"spoken_names": [
			"बड़ा दूध",
			"दूध",
			"bada doodh",
			"doodh",
			"dudh",
		],
		"favorite": True,
	},
	{
		"item_code": "AS-Oil Mahakosh Tin",
		"item_name": "Oil Mahakosh Tin",
		"stock_uom": "Tin",
		"uoms": {},
		"prices": {"Tin": 2497},
		"image": "oil_mahakosh_tin.webp",
		"spoken_names": [
			"महाकोश तेल",
			"महाकोश",
			"तेल",
			"mahakosh tel",
			"mahakosh oil",
			"tel",
		],
		"favorite": True,
	},
	{
		"item_code": "AS-Poha Packet 30pcs",
		"item_name": "Poha Packet 30pcs",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 1353},
		"image": "poha_packet_30pcs.webp",
		"spoken_names": [
			"पोहा",
			"पोहे",
			"poha",
			"pohe",
		],
		"favorite": True,
	},
	{
		"item_code": "AS-Salt 1kg",
		"item_name": "Salt 1kg",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 209},
		"image": None,
		"spoken_names": [
			"सादा नमक",
			"नमक",
			"sada namak",
			"namak",
		],
	},
	{
		"item_code": "AS-Soda 10/-",
		"item_name": "Soda 10/-",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 1584},
		"image": None,
		"spoken_names": [
			"सोडा",
			"खाने का सोडा",
			"soda",
			"khane ka soda",
		],
	},
	{
		"item_code": "AS-Sugar Loose",
		"item_name": "Sugar",
		"stock_uom": "Kg",
		"sales_uom": "Bag",
		"uoms": {"Bag": 50},
		"prices": {"Bag": 2997.5, "Kg": 59.95},
		"image": None,
		"spoken_names": [
			"चीनी",
			"शक्कर",
			"cheeni",
			"chini",
			"shakkar",
			"sugar",
		],
		"favorite": True,
	},
	{
		"item_code": "AS-Tata Salt 1kg",
		"item_name": "Tata Salt 1kg",
		"stock_uom": "Bag",
		"uoms": {},
		"prices": {"Bag": 974.6},
		"image": "tata_salt_1kg.webp",
		"spoken_names": [
			"टाटा नमक",
			"टाटा",
			"नमक",
			"tata namak",
			"tata salt",
		],
		"favorite": True,
	},
	{
		"item_code": "AS-Udda White Loose",
		"item_name": "Udda White",
		"stock_uom": "Kg",
		"sales_uom": "Bag",
		"uoms": {"Bag": 30},
		"prices": {"Bag": 3902.17, "Kg": 130.07},
		"image": None,
		"spoken_names": [
			"उड़द",
			"उड़द दाल",
			"उड़द की दाल",
			"सफेद उड़द",
			"दाल",
			"urad",
			"urad dal",
			"udad",
		],
	},
	{
		"item_code": "AS-Toor Dal Loose",
		"item_name": "Toor Dal",
		"stock_uom": "Kg",
		"sales_uom": "Bag",
		"uoms": {"Bag": 30},
		"prices": {"Bag": 4497, "Kg": 149.9},
		"image": None,
		"spoken_names": [
			"तुअर दाल",
			"तूर दाल",
			"अरहर दाल",
			"तुअर",
			"तूर",
			"अरहर",
			"दाल",
			"arhar daal",
			"toor dal",
			"tuvar dal",
			"tuvar",
		],
	},
	{
		"item_code": "AS-Laung Loose",
		"item_name": "Laung",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 1400},
		"image": None,
		"spoken_names": [
			"लौंग",
			"लोंग",
			"laung",
			"long",
			"lavang",
		],
	},
	{
		"item_code": "AS-Choti Elaichi Loose",
		"item_name": "Choti Elaichi",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 3200},
		"image": None,
		"spoken_names": [
			"छोटी इलायची",
			"इलायची",
			"elaichi",
			"choti elaichi",
			"hari elaichi",
		],
	},
	{
		"item_code": "AS-Badi Elaichi Loose",
		"item_name": "Badi Elaichi",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 1800},
		"image": None,
		"spoken_names": [
			"बड़ी इलायची",
			"बड़ी इलायची",
			"badi elaichi",
			"kali elaichi",
		],
	},
	{
		"item_code": "AS-Kali Mirch Loose",
		"item_name": "Kali Mirch",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 900},
		"image": None,
		"spoken_names": [
			"काली मिर्च",
			"kali mirch",
			"kaali mirch",
			"gol mirch",
		],
	},
	{
		"item_code": "AS-Javitri Loose",
		"item_name": "Javitri",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 3000},
		"image": None,
		"spoken_names": [
			"जावित्री",
			"javitri",
			"jaavitri",
		],
	},
	{
		"item_code": "AS-Jaiphal Loose",
		"item_name": "Jaiphal",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 1200},
		"image": None,
		"spoken_names": [
			"जायफल",
			"jaiphal",
			"jayfal",
			"jaifal",
		],
	},
	{
		"item_code": "AS-Tej Patta Loose",
		"item_name": "Tej Patta",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 200},
		"image": None,
		"spoken_names": [
			"तेज पत्ता",
			"तेजपत्ता",
			"tej patta",
			"tejpatta",
			"tej pata",
		],
	},
	{
		"item_code": "AS-Chakra Phool Loose",
		"item_name": "Chakra Phool",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 1000},
		"image": None,
		"spoken_names": [
			"चक्र फूल",
			"चक्रफूल",
			"करन फूल",
			"chakra phool",
			"karan phool",
			"chakri phool",
		],
	},
	{
		"item_code": "AS-Dalchini Loose",
		"item_name": "Dalchini",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 600},
		"image": None,
		"spoken_names": [
			"दालचीनी",
			"dalchini",
			"dal chini",
		],
	},
	{
		"item_code": "AS-Safed Til Loose",
		"item_name": "Safed Til",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 220},
		"image": None,
		"spoken_names": [
			"सफ़ेद तिल",
			"सफेद तिल",
			"safed til",
			"white til",
		],
	},
	{
		"item_code": "AS-Kala Til Loose",
		"item_name": "Kala Til",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 260},
		"image": None,
		"spoken_names": [
			"काला तिल",
			"kala til",
			"kaala til",
		],
	},
	{
		"item_code": "AS-Saunf Loose",
		"item_name": "Saunf",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 280},
		"image": None,
		"spoken_names": [
			"सौंफ",
			"saunf",
			"sonf",
		],
	},
	{
		"item_code": "AS-Ajwain Loose",
		"item_name": "Ajwain",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 300},
		"image": None,
		"spoken_names": [
			"अजवाइन",
			"अजवायन",
			"ajwain",
			"ajwayan",
		],
	},
	{
		"item_code": "AS-Rai Loose",
		"item_name": "Rai",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 140},
		"image": None,
		"spoken_names": [
			"राई",
			"rai",
			"sarson dana",
		],
	},
	{
		"item_code": "AS-Methi Dana Loose",
		"item_name": "Methi Dana",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 120},
		"image": None,
		"spoken_names": [
			"मेथी दाना",
			"मेथी",
			"methi",
			"methi dana",
		],
	},
	{
		"item_code": "AS-Kalonji Loose",
		"item_name": "Kalonji",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 400},
		"image": None,
		"spoken_names": [
			"कलौंजी",
			"कलोंजी",
			"kalonji",
			"kalaunji",
		],
	},
	{
		"item_code": "AS-Sabut Dhaniya Loose",
		"item_name": "Sabut Dhaniya",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 180},
		"image": None,
		"spoken_names": [
			"साबुत धनिया",
			"sabut dhaniya",
			"dhaniya beej",
		],
	},
	{
		"item_code": "AS-Sabut Lal Mirch Loose",
		"item_name": "Sabut Lal Mirch",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 320},
		"image": None,
		"spoken_names": [
			"साबुत लाल मिर्च",
			"sabut lal mirch",
			"lal mirch sabut",
		],
	},
	{
		"item_code": "AS-Haldi Powder Loose",
		"item_name": "Haldi Powder",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 260},
		"image": None,
		"spoken_names": [
			"हल्दी",
			"हल्दी पाउडर",
			"haldi",
			"haldi powder",
		],
	},
	{
		"item_code": "AS-Lal Mirch Powder Loose",
		"item_name": "Lal Mirch Powder",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 380},
		"image": None,
		"spoken_names": [
			"लाल मिर्च पाउडर",
			"लाल मिर्च",
			"lal mirch",
			"mirchi powder",
		],
	},
	{
		"item_code": "AS-Dhaniya Powder Loose",
		"item_name": "Dhaniya Powder",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 220},
		"image": None,
		"spoken_names": [
			"धनिया पाउडर",
			"धनिया",
			"dhaniya powder",
			"dhaniya",
		],
	},
	{
		"item_code": "AS-Kasuri Methi Loose",
		"item_name": "Kasuri Methi",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 500},
		"image": None,
		"spoken_names": [
			"कसूरी मेथी",
			"kasuri methi",
		],
	},
	{
		"item_code": "AS-Khus Khus Loose",
		"item_name": "Khus Khus",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 1600},
		"image": None,
		"spoken_names": [
			"खसखस",
			"खस खस",
			"khus khus",
			"khaskhas",
			"posta",
		],
	},
	{
		"item_code": "AS-Hing Loose",
		"item_name": "Hing",
		"item_group": SPICES_GROUP,
		"stock_uom": "Kg",
		"uoms": {},
		"prices": {"Kg": 8000},
		"image": None,
		"spoken_names": [
			"हींग",
			"हिंग",
			"hing",
			"heeng",
		],
	},
]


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
		attach_item_image(item_code, f"{frappe.scrub(item_code)}.webp")


def attach_item_image(item_code: str, file_name: str, folder: str = ""):
	with open(frappe.get_app_path("commera_pos", "demo_images", folder, file_name), "rb") as image_file:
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
	receive_stock(get_restock_quantities(targets=get_kirana_stock_targets()), get_selling_price_list())
	frappe.db.commit()


def get_kirana_stock_targets() -> dict:
	return {
		row["item_code"]: OPENING_QTY * row["uoms"][row["sales_uom"]]
		for row in KIRANA_ITEMS
		if row.get("sales_uom")
	}


def get_restock_quantities(item_codes: list[str] | None = None, targets: dict | None = None) -> dict:
	targets = targets or {}
	stock_levels = {
		stock_bin.item_code: flt(stock_bin.actual_qty)
		for stock_bin in frappe.get_all(
			"Bin", filters={"warehouse": WAREHOUSE}, fields=["item_code", "actual_qty"]
		)
	}
	return {
		item.name: targets.get(item.name, OPENING_QTY) - stock_levels.get(item.name, 0)
		for item in get_stock_items()
		if stock_levels.get(item.name, 0) < targets.get(item.name, OPENING_QTY)
		and (item_codes is None or item.name in item_codes)
	}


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


def setup_kirana_demo():
	price_list = get_selling_price_list()
	add_kirana_uoms()
	add_kirana_item_groups()
	add_kirana_items()
	add_kirana_aliases()
	save_kirana_prices(price_list)
	add_kirana_images()
	retire_old_demo_items()
	discard_retired_bills()
	limit_counter_to_kirana_groups()
	frappe.db.set_single_value("Commera POS Settings", "favorites_item_group", KIRANA_FAVORITES_GROUP)
	kirana_codes = [row["item_code"] for row in KIRANA_ITEMS]
	receive_stock(get_restock_quantities(kirana_codes, get_kirana_stock_targets()), price_list)
	frappe.db.commit()


def limit_counter_to_kirana_groups():
	pos_profile = frappe.get_doc("POS Profile", POS_PROFILE)
	pos_profile.set(
		"item_groups", [{"item_group": group} for group in (GROCERIES, KIRANA_FAVORITES_GROUP, SPICES_GROUP)]
	)
	pos_profile.save()


def add_kirana_uoms():
	existing_uoms = set(frappe.get_all("UOM", filters={"name": ["in", KIRANA_UOMS]}, pluck="name"))
	for uom_name in KIRANA_UOMS:
		if uom_name in existing_uoms:
			continue
		uom = frappe.new_doc("UOM")
		uom.uom_name = uom_name
		uom.must_be_whole_number = 1
		uom.insert()
	frappe.db.set_value("UOM", "Kg", "must_be_whole_number", 0)


def add_kirana_item_groups():
	existing_groups = set(
		frappe.get_all(
			"Item Group",
			filters={"name": ["in", [KIRANA_GROUP, KIRANA_FAVORITES_GROUP, SPICES_GROUP]]},
			pluck="name",
		)
	)
	for group_name in (KIRANA_GROUP, KIRANA_FAVORITES_GROUP, SPICES_GROUP):
		if group_name in existing_groups:
			continue
		item_group = frappe.new_doc("Item Group")
		item_group.item_group_name = group_name
		item_group.parent_item_group = "All Item Groups"
		item_group.insert()


def get_kirana_item_group(row: dict) -> str:
	if row.get("item_group"):
		return row["item_group"]
	return KIRANA_FAVORITES_GROUP if row.get("favorite") else KIRANA_GROUP


def add_kirana_items():
	kirana_codes = [row["item_code"] for row in KIRANA_ITEMS]
	existing_items = {
		item.name: item
		for item in frappe.get_all(
			"Item",
			filters={"name": ["in", kirana_codes]},
			fields=["name", "item_name", "item_group", "stock_uom", "disabled"],
		)
	}
	existing_units = {
		(unit.parent, unit.uom): flt(unit.conversion_factor)
		for unit in frappe.get_all(
			"UOM Conversion Detail",
			filters={"parenttype": "Item", "parent": ["in", kirana_codes]},
			fields=["parent", "uom", "conversion_factor"],
		)
	}
	drifted_items = []
	for row in KIRANA_ITEMS:
		item = existing_items.get(row["item_code"])
		if not item:
			insert_kirana_item(row)
			continue
		if item.stock_uom != row["stock_uom"]:
			frappe.throw(f"{row['item_code']} already exists with stock unit {item.stock_uom}")
		item_values = {
			"item_name": row["item_name"],
			"item_group": get_kirana_item_group(row),
			"disabled": 0,
		}
		if any(item.get(fieldname) != value for fieldname, value in item_values.items()):
			frappe.db.set_value("Item", item.name, item_values)
		if any(existing_units.get((item.name, uom)) != flt(factor) for uom, factor in row["uoms"].items()):
			drifted_items.append(row)

	for row in drifted_items:
		item = frappe.get_doc("Item", row["item_code"])
		for uom, factor in row["uoms"].items():
			unit = next((unit for unit in item.uoms if unit.uom == uom), None) or item.append(
				"uoms", {"uom": uom}
			)
			unit.conversion_factor = factor
		item.save()


def insert_kirana_item(row: dict):
	item = frappe.new_doc("Item")
	item.item_code = row["item_code"]
	item.item_name = row["item_name"]
	item.item_group = get_kirana_item_group(row)
	item.stock_uom = row["stock_uom"]
	item.sales_uom = row.get("sales_uom")
	item.is_stock_item = 1
	item.valuation_rate = flt(row["prices"][row["stock_uom"]]) * 0.7
	for uom, factor in row["uoms"].items():
		item.append("uoms", {"uom": uom, "conversion_factor": factor})
	item.insert()


def add_kirana_aliases():
	add_imported_aliases({row["item_code"]: row["spoken_names"] for row in KIRANA_ITEMS})


def save_kirana_prices(price_list: str):
	existing_prices = {
		(price.item_code, price.uom): price
		for price in frappe.get_all(
			"Item Price",
			filters={
				"price_list": price_list,
				"item_code": ["in", [row["item_code"] for row in KIRANA_ITEMS]],
				"customer": ["is", "not set"],
			},
			fields=["name", "item_code", "uom", "price_list_rate"],
		)
	}
	for row in KIRANA_ITEMS:
		for uom, rate in row["prices"].items():
			price = existing_prices.get((row["item_code"], uom))
			if price and flt(price.price_list_rate) != flt(rate):
				frappe.db.set_value("Item Price", price.name, "price_list_rate", rate)
			if price:
				continue
			item_price = frappe.new_doc("Item Price")
			item_price.price_list = price_list
			item_price.item_code = row["item_code"]
			item_price.uom = uom
			item_price.price_list_rate = rate
			item_price.insert()


def add_kirana_images():
	items_without_image = set(
		frappe.get_all(
			"Item",
			filters={
				"name": ["in", [row["item_code"] for row in KIRANA_ITEMS if row["image"]]],
				"image": ["is", "not set"],
			},
			pluck="name",
		)
	)
	for row in KIRANA_ITEMS:
		if row["item_code"] in items_without_image:
			attach_item_image(row["item_code"], row["image"], KIRANA_IMAGE_FOLDER)


def get_retired_item_codes() -> list[str]:
	return frappe.get_all(
		"Item",
		or_filters={
			"name": ["in", [row["item_code"] for row in GROCERY_ITEMS] + list(RETIRED_KIRANA_CODES)],
			"item_group": COMMERA_DEMO_GROUP,
		},
		pluck="name",
	)


def retire_old_demo_items():
	enabled_items = frappe.get_all(
		"Item", filters={"name": ["in", get_retired_item_codes()], "disabled": 0}, pluck="name"
	)
	for item_code in enabled_items:
		frappe.db.set_value("Item", item_code, "disabled", 1)


def discard_retired_bills():
	draft_bills = frappe.get_all("Quotation", filters={"order_type": "POS", "docstatus": 0}, pluck="name")
	retired_bills = set(
		frappe.get_all(
			"Quotation Item",
			filters={
				"parenttype": "Quotation",
				"parent": ["in", draft_bills],
				"item_code": ["in", get_retired_item_codes()],
			},
			pluck="parent",
		)
	)
	for bill_name in retired_bills:
		frappe.delete_doc("Quotation", bill_name, ignore_permissions=True)
