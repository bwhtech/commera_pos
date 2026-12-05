import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.permissions import add_permission, update_permission_property

POS_CASHIER_ROLE = "POS Cashier"
POS_MANAGER_ROLE = "POS Manager"
COMMERA_USER_ROLE = "Commera User"
POS_ORDER_TYPE = "POS"
ORDER_TYPE_DOCTYPES = ("Quotation", "Sales Order")

CASHIER_PERMISSIONS = {
	"Item": ("read",),
	"Item Price": ("read",),
	"Item Group": ("read",),
	"Customer": ("read", "create"),
	"POS Profile": ("read",),
	"Mode of Payment": ("read",),
	"UOM": ("read",),
	"Bin": ("read",),
	"Account": ("select",),
	"Quotation": ("read", "write", "create", "submit"),
	"Sales Order": ("read", "write", "create", "submit"),
	"Sales Invoice": ("read", "write", "create", "submit", "print"),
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


def add_permissions(role: str, permissions: dict[str, tuple[str, ...]]):
	for doctype, permission_types in permissions.items():
		if frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0}):
			continue

		add_permission(doctype, role)
		for permission_type in permission_types:
			update_permission_property(doctype, role, 0, permission_type, 1)
