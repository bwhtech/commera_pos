# Copyright (c) 2026, Rahul Agrawal and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from commera_pos.voice.parser import phonetic_key


class CommeraPOSNotSoldName(Document):
	def validate(self):
		self.phrase = " ".join((self.phrase or "").split())
		self.normalized_phrase = phonetic_key(self.phrase)
		if not self.normalized_phrase:
			frappe.throw(_("Write the name in letters, like बबूल टूथपेस्ट."))
		if frappe.db.exists(
			self.doctype, {"normalized_phrase": self.normalized_phrase, "name": ["!=", self.name or ""]}
		):
			frappe.throw(
				_("{0} is already on the not sold list.").format(self.phrase), frappe.DuplicateEntryError
			)
