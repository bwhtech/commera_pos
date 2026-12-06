import frappe

VOICE_LOG_DOCTYPE = "Commera POS Voice Log"


def execute():
	frappe.db.set_value(
		VOICE_LOG_DOCTYPE, {"status": ["is", "not set"]}, "status", "Open", update_modified=False
	)
