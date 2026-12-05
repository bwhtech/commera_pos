import frappe
from erpnext.stock.get_item_details import get_pos_profile as get_default_pos_profile
from frappe import _

SETTINGS_DOCTYPE = "Commera POS Settings"


def get_pos_settings():
	return frappe.get_cached_doc(SETTINGS_DOCTYPE)


def get_pos_profile():
	pos_profile_name = get_pos_settings().pos_profile or get_user_pos_profile_name()
	if not pos_profile_name:
		frappe.throw(
			_("No POS Profile is set. Pick one in Commera POS Settings."),
			title=_("POS Profile missing"),
		)

	frappe.has_permission("POS Profile", "read", doc=pos_profile_name, throw=True)
	pos_profile = frappe.get_cached_doc("POS Profile", pos_profile_name)
	if pos_profile.disabled:
		frappe.throw(
			_("POS Profile {0} is disabled.").format(pos_profile_name), title=_("POS Profile disabled")
		)
	return pos_profile


def get_walk_in_customer() -> str | None:
	return get_pos_settings().walk_in_customer or get_pos_profile().customer or None


def get_user_pos_profile_name() -> str | None:
	if not frappe.has_permission("POS Profile", "read"):
		return None
	company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value(
		"Global Defaults", "default_company"
	)
	pos_profile = get_default_pos_profile(company)
	return pos_profile.get("name") if pos_profile else None
