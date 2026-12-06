import frappe
from frappe.utils import cstr

from commera_pos.commera_pos.doctype.commera_pos_item_alias.commera_pos_item_alias import add_imported_aliases
from commera_pos.voice.catalog import clear_voice_catalog

SPOKEN_NAMES_FIELD = "commera_pos_spoken_names"


def execute():
	custom_field = frappe.db.get_value("Custom Field", {"dt": "Item", "fieldname": SPOKEN_NAMES_FIELD})
	if not custom_field:
		return
	if frappe.db.has_column("Item", SPOKEN_NAMES_FIELD):
		add_imported_aliases(
			{
				item_code: cstr(spoken_names).splitlines()
				for item_code, spoken_names in frappe.get_all(
					"Item",
					filters={SPOKEN_NAMES_FIELD: ["is", "set"]},
					fields=["name", SPOKEN_NAMES_FIELD],
					as_list=True,
				)
			}
		)
	frappe.delete_doc("Custom Field", custom_field, ignore_permissions=True)
	clear_voice_catalog()
