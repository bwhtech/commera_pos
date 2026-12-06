import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.permissions import add_permission, rights, update_permission_property
from frappe.utils import cint

from commera_pos.context import SETTINGS_DOCTYPE
from commera_pos.voice.review import add_audio_retention_default

POS_CASHIER_ROLE = "POS Cashier"
POS_MANAGER_ROLE = "POS Manager"
COMMERA_USER_ROLE = "Commera User"
POS_ORDER_TYPE = "POS"
ORDER_TYPE_DOCTYPES = ("Quotation", "Sales Order")
BILL_ITEM_DOCTYPES = ("Quotation Item", "Sales Order Item", "Sales Invoice Item")
LOOSE_QTY_PRECISION = 6

CASHIER_PERMISSIONS = {
	"Item": ("read",),
	"Item Price": ("read",),
	"Item Group": ("read",),
	"Customer": ("read", "create"),
	"POS Profile": ("read",),
	"Mode of Payment": ("read",),
	"UOM": ("read",),
	"Bin": ("read",),
	"Account": ("read", "select"),
	"Quotation": ("read", "write", "create", "print"),
	"Sales Order": ("read",),
	"Sales Invoice": ("read", "print"),
	"POS Opening Entry": ("read", "write", "create", "submit"),
	"POS Closing Entry": ("read", "write", "create", "submit"),
}
MANAGER_CANCEL_DOCTYPES = (
	"Quotation",
	"Sales Order",
	"Sales Invoice",
	"POS Opening Entry",
	"POS Closing Entry",
)


def after_install():
	add_roles()
	add_order_type_option()
	add_loose_qty_precision()
	add_quotation_pos_profile_field()
	add_audio_retention_default()
	add_permissions(POS_CASHIER_ROLE, CASHIER_PERMISSIONS)
	add_permissions(
		POS_MANAGER_ROLE,
		{
			doctype: (*permission_types, "cancel") if doctype in MANAGER_CANCEL_DOCTYPES else permission_types
			for doctype, permission_types in CASHIER_PERMISSIONS.items()
		},
	)


def add_roles():
	for role_name in (POS_CASHIER_ROLE, POS_MANAGER_ROLE, COMMERA_USER_ROLE):
		if not frappe.db.exists("Role", role_name):
			frappe.get_doc({"doctype": "Role", "role_name": role_name, "desk_access": 1}).insert(
				ignore_permissions=True
			)

	if not frappe.db.exists("Role Profile", POS_CASHIER_ROLE):
		role_profile = frappe.new_doc("Role Profile")
		role_profile.role_profile = POS_CASHIER_ROLE
		for role_name in (COMMERA_USER_ROLE, POS_CASHIER_ROLE):
			role_profile.append("roles", {"role": role_name})
		role_profile.insert(ignore_permissions=True)


def add_order_type_option():
	for doctype in ORDER_TYPE_DOCTYPES:
		options = (frappe.get_meta(doctype).get_field("order_type").options or "").split("\n")
		if POS_ORDER_TYPE in options:
			continue
		make_property_setter(
			doctype,
			"order_type",
			"options",
			"\n".join([*options, POS_ORDER_TYPE]),
			"Text",
			validate_fields_for_doctype=False,
		)


# Selling ₹100 of a loose item needs qty to 6 decimals, or the amount drifts (0.31 kg x 322.08 = 99.84).
def add_loose_qty_precision():
	for doctype in BILL_ITEM_DOCTYPES:
		if cint(frappe.get_meta(doctype).get_field("qty").precision) >= LOOSE_QTY_PRECISION:
			continue
		make_property_setter(
			doctype, "qty", "precision", str(LOOSE_QTY_PRECISION), "Select", validate_fields_for_doctype=False
		)


def add_quotation_pos_profile_field():
	create_custom_fields(
		{
			"Quotation": [
				{
					"fieldname": "pos_profile",
					"label": "POS Profile",
					"fieldtype": "Link",
					"options": "POS Profile",
					"insert_after": "order_type",
					"depends_on": f"eval:doc.order_type == '{POS_ORDER_TYPE}'",
					"read_only": 1,
					"no_copy": 1,
				}
			]
		},
		update=True,
	)
	default_pos_profile = frappe.db.get_single_value(SETTINGS_DOCTYPE, "pos_profile")
	if default_pos_profile:
		frappe.db.set_value(
			"Quotation",
			{"order_type": POS_ORDER_TYPE, "pos_profile": ["is", "not set"]},
			"pos_profile",
			default_pos_profile,
			update_modified=False,
		)


def add_permissions(role: str, permissions: dict[str, tuple[str, ...]]):
	for doctype, permission_types in permissions.items():
		rule = {"parent": doctype, "role": role, "permlevel": 0, "if_owner": 0}
		if not frappe.db.exists("Custom DocPerm", rule):
			add_permission(doctype, role)

		current_values = frappe.db.get_value("Custom DocPerm", rule, list(rights), as_dict=True)
		for permission_type in rights:
			value = int(permission_type in permission_types)
			if cint(current_values.get(permission_type)) != value:
				update_permission_property(doctype, role, 0, permission_type, value)
