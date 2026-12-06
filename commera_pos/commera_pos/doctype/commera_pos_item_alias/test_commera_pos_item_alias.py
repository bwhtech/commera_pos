import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import random_string

from commera_pos.commera_pos.doctype.commera_pos_item_alias.commera_pos_item_alias import add_imported_aliases
from commera_pos.tests.test_bill import add_stock_item
from commera_pos.tests.test_voice import add_alias
from commera_pos.voice.catalog import ALIAS_DOCTYPE
from commera_pos.voice.parser import phonetic_key

PREFIX = f"TALI{random_string(4).upper()}"


class TestCommeraPOSItemAlias(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.toor = add_stock_item(f"{PREFIX}-TOOR", f"{PREFIX} Toor Dal", "All Item Groups", "Nos", [])
		cls.chana = add_stock_item(f"{PREFIX}-CHANA", f"{PREFIX} Chana Dal", "All Item Groups", "Nos", [])

	def test_alias_spelled_or_written_differently_is_a_duplicate(self):
		name = add_alias(self.toor, "  Arhar   Daal ")
		alias = frappe.get_doc(ALIAS_DOCTYPE, name)
		self.assertEqual(alias.alias, "Arhar Daal")
		self.assertEqual(alias.normalized_alias, phonetic_key("arhar dal"))

		for same_sound in ("arhar dal", "अरहर दाल"):
			with self.assertRaises(frappe.DuplicateEntryError):
				add_alias(self.toor, same_sound)
		add_alias(self.chana, "अरहर दाल")
		alias.status = "Suggested"
		alias.save()

	def test_alias_without_letters_is_rejected(self):
		with self.assertRaisesRegex(frappe.ValidationError, "Write the alias in letters"):
			add_alias(self.toor, " -- ")

	def test_spoken_names_move_into_imported_aliases_once(self):
		spoken_names = {self.toor: ["तुअर दाल", "", "tuar dal", "तूर", "toor"], self.chana: ["चना दाल"]}
		add_imported_aliases(spoken_names)
		add_imported_aliases(spoken_names)

		aliases = frappe.get_all(
			ALIAS_DOCTYPE,
			filters={"item": ["in", [self.toor, self.chana]], "source": "Imported"},
			fields=["item", "alias", "source", "status"],
			order_by="alias asc",
		)
		self.assertEqual(
			[(alias.item, alias.alias, alias.source, alias.status) for alias in aliases],
			[
				(self.chana, "चना दाल", "Imported", "Active"),
				(self.toor, "तुअर दाल", "Imported", "Active"),
				(self.toor, "तूर", "Imported", "Active"),
			],
		)
