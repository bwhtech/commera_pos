# Copyright (c) 2026, Rahul Agrawal and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from commera_pos.voice.catalog import ALIAS_DOCTYPE, clear_voice_catalog
from commera_pos.voice.parser import phonetic_key


class CommeraPOSItemAlias(Document):
	def validate(self):
		self.alias = " ".join((self.alias or "").split())
		self.normalized_alias = phonetic_key(self.alias)
		if not self.normalized_alias:
			frappe.throw(_("Write the alias in letters, like अरहर दाल or arhar dal."))
		self.validate_unique_alias()

	def validate_unique_alias(self):
		duplicate = frappe.db.get_value(
			ALIAS_DOCTYPE,
			{"item": self.item, "normalized_alias": self.normalized_alias, "name": ["!=", self.name or ""]},
			"alias",
		)
		if duplicate:
			frappe.throw(
				_("{0} already has the alias {1}, which sounds the same.").format(self.item, duplicate),
				frappe.DuplicateEntryError,
			)

	def on_update(self):
		clear_voice_catalog()

	def on_trash(self):
		clear_voice_catalog()


def delete_item_aliases(doc, method=None):
	frappe.db.delete(ALIAS_DOCTYPE, {"item": doc.name})
	clear_voice_catalog()


def add_imported_aliases(aliases_by_item: dict[str, list[str]]):
	if not aliases_by_item:
		return
	saved_keys = {
		(alias.item, alias.normalized_alias)
		for alias in frappe.get_all(
			ALIAS_DOCTYPE,
			filters={"item": ["in", list(aliases_by_item)]},
			fields=["item", "normalized_alias"],
		)
	}
	for item_code, aliases in aliases_by_item.items():
		for alias_text in aliases:
			key = (item_code, phonetic_key(alias_text))
			if not key[1] or key in saved_keys:
				continue
			saved_keys.add(key)
			alias = frappe.new_doc(ALIAS_DOCTYPE)
			alias.item = item_code
			alias.alias = alias_text
			alias.source = "Imported"
			alias.status = "Active"
			alias.insert(ignore_permissions=True)
