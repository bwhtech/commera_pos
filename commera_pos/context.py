import frappe
from frappe import _

SETTINGS_DOCTYPE = "Commera POS Settings"


def get_pos_settings():
	return frappe.get_cached_doc(SETTINGS_DOCTYPE)


def get_pos_profile():
	pos_profile_name = get_user_pos_profile_name() or get_pos_settings().pos_profile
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
	validate_profile_user(pos_profile)
	return pos_profile


def get_walk_in_customer(pos_profile=None) -> str | None:
	return get_pos_settings().walk_in_customer or (pos_profile or get_pos_profile()).customer or None


def get_user_pos_profile_name() -> str | None:
	assignments = frappe.get_all(
		"POS Profile User",
		filters={"parenttype": "POS Profile", "user": frappe.session.user},
		fields=["parent", "default"],
	)
	if not assignments:
		return None

	enabled_profiles = set(
		frappe.get_all(
			"POS Profile",
			filters={"name": ["in", [row.parent for row in assignments]], "disabled": 0},
			pluck="name",
		)
	)
	assignments = sorted(
		(row for row in assignments if row.parent in enabled_profiles),
		key=lambda row: (-row.default, row.parent),
	)
	return assignments[0].parent if assignments else None


def validate_profile_user(pos_profile):
	profile_users = {row.user for row in pos_profile.applicable_for_users}
	if profile_users and frappe.session.user not in profile_users:
		frappe.throw(
			_("You are not a user of counter {0}.").format(pos_profile.name),
			frappe.PermissionError,
			title=_("Not your counter"),
		)
