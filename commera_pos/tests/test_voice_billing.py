import io
from unittest.mock import patch

import frappe
from erpnext.stock.doctype.stock_entry.stock_entry_utils import make_stock_entry
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime, random_string
from frappe.utils.password import set_encrypted_password
from werkzeug.test import EnvironBuilder

from commera_pos.api import bill, shift, voice
from commera_pos.context import SETTINGS_DOCTYPE
from commera_pos.install import POS_MANAGER_ROLE
from commera_pos.tests.test_bill import add_counter, add_stock_item
from commera_pos.tests.test_catalog import add_item_price, add_user
from commera_pos.tests.test_voice import FakeResponse, make_jpeg, make_wav
from commera_pos.voice import review, speech
from commera_pos.voice.catalog import ALIAS_DOCTYPE

PREFIX = f"TVBL{random_string(4).upper()}"
VOICE_LOG_DOCTYPE = voice.VOICE_LOG_DOCTYPE


class TestVoiceBilling(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.counter = add_counter(PREFIX)
		cls.cashier = cls.counter.cashier
		cls.kg = cls.counter.kg
		cls.dal = add_priced_stock_item(cls.counter, "DAL", 150)
		cls.sugar = add_priced_stock_item(cls.counter, "SUGAR", 60)
		cls.jaggery = add_priced_stock_item(cls.counter, "JAGGERY", 80)
		cls.salt = add_priced_stock_item(cls.counter, "SALT", 25)
		cls.manager = f"{PREFIX.lower()}-manager@example.com"
		add_user(cls.manager, [POS_MANAGER_ROLE])
		frappe.db.set_single_value(SETTINGS_DOCTYPE, "enable_voice_billing", 1)
		set_encrypted_password(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE, "test-key", "sarvam_api_key")
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)
		frappe.set_user(cls.cashier)
		shift.open_shift([{"mode_of_payment": "Cash", "amount": 0}])
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		super().tearDownClass()
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)

	def setUp(self):
		frappe.set_user(self.cashier)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.request = None

	def test_read_order_with_a_bill_links_the_voice_log(self):
		saved = bill.save_bill(lines=[self.line(self.counter.rice, 1)])
		set_audio_request(seconds=1)
		with patch.object(
			speech.requests, "post", return_value=FakeResponse(200, {"transcript": "", "request_id": "r-1"})
		):
			result = voice.read_order(recorded_seconds=1, bill=saved["name"])

		self.assertEqual(
			frappe.db.get_value(VOICE_LOG_DOCTYPE, result["voice_log"], ["bill", "status"]),
			(saved["name"], "Open"),
		)

	def test_only_the_recording_cashier_can_link_a_voice_log(self):
		saved = bill.save_bill(lines=[self.line(self.counter.rice, 1)])
		voice_log = add_voice_log(self.cashier, [])

		frappe.set_user(self.counter.second_cashier)
		with self.assertRaises(frappe.PermissionError):
			voice.link_voice_log(voice_log, saved["name"])
		self.assertIsNone(frappe.db.get_value(VOICE_LOG_DOCTYPE, voice_log, "bill"))

		frappe.set_user(self.cashier)
		voice.link_voice_log(voice_log, saved["name"])
		self.assertEqual(frappe.db.get_value(VOICE_LOG_DOCTYPE, voice_log, "bill"), saved["name"])

	def test_paying_a_bill_compares_each_voice_log_with_what_was_billed(self):
		rice, bag = self.counter.rice, self.counter.bag
		saved = bill.save_bill(
			lines=[
				self.line(rice, 2),
				self.line(rice, 1, bag),
				self.line(self.dal, 2),
				self.line(self.salt, 1),
				self.line(self.jaggery, 1),
			]
		)
		first_log = add_voice_log(self.cashier, [heard_line("एक बोरी चावल", rice, bag, 1)], saved["name"])
		latest_log = add_voice_log(
			self.cashier,
			[
				heard_line("दो किलो चावल", rice, self.kg, 2),
				heard_line("एक किलो दाल", self.dal, self.kg, 1),
				heard_line("एक किलो चीनी", self.sugar, self.kg, 1),
			],
			saved["name"],
			corrections=[{"heard": "एक किलो  चीनी", "item_code": self.jaggery}],
		)

		result = bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 1220}])

		first, latest = (
			frappe.db.get_value(
				VOICE_LOG_DOCTYPE,
				name,
				["sales_invoice", "status", "final_lines", "comparison"],
				as_dict=True,
			)
			for name in (first_log, latest_log)
		)
		self.assertEqual((first.sales_invoice, first.status), (result["sales_invoice"], "Billed"))
		self.assertEqual(summarize(first.comparison), [("kept", rice, rice)])
		self.assertEqual((latest.sales_invoice, latest.status), (result["sales_invoice"], "Needs review"))
		self.assertEqual(
			summarize(latest.comparison),
			[
				("kept", rice, rice),
				("qty_changed", self.dal, self.dal),
				("item_swapped", self.sugar, self.jaggery),
				("added_by_hand", None, self.salt),
			],
		)
		qty_change = frappe.parse_json(latest.comparison)[1]
		self.assertEqual((qty_change["heard"]["qty"], qty_change["billed"]["qty"]), (1, 2))
		self.assertEqual(
			frappe.parse_json(latest.final_lines)[2],
			{"item_code": self.dal, "item_name": f"{PREFIX} Dal", "uom": self.kg, "qty": 2, "rate": 150},
		)

	def test_confirmed_voice_lines_teach_an_alias_and_count_as_correct(self):
		saved = bill.save_bill(lines=[self.line(self.sugar, 1), self.line(self.jaggery, 1)])
		voice_log = add_voice_log(
			self.cashier,
			[
				heard_line("शक्कर", self.sugar, self.kg, 1),
				heard_line("गुड़ वाला", self.salt, self.kg, 1),
			],
			saved["name"],
		)

		frappe.set_user(self.counter.second_cashier)
		with self.assertRaises(frappe.PermissionError):
			voice.confirm_voice_line(voice_log, "शक्कर", self.sugar)

		frappe.set_user(self.cashier)
		voice.confirm_voice_line(voice_log, "शक्कर", self.sugar)
		voice.confirm_voice_line(voice_log, "गुड़ वाला", self.jaggery)
		bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 140}])

		self.assertEqual(
			frappe.db.get_value(ALIAS_DOCTYPE, {"item": self.jaggery}, ["alias", "status"]),
			("गुड़ वाला", "Active"),
		)
		logged = frappe.db.get_value(VOICE_LOG_DOCTYPE, voice_log, ["status", "comparison"], as_dict=True)
		self.assertEqual(logged.status, "Billed")
		self.assertEqual(
			[(row["kind"], row["confirmed"]) for row in frappe.parse_json(logged.comparison)],
			[("kept", True), ("item_swapped", True)],
		)

	def test_a_failing_comparison_does_not_block_the_payment(self):
		saved = bill.save_bill(lines=[self.line(self.counter.rice, 1)])
		voice_log = add_voice_log(
			self.cashier, [heard_line("चावल", self.counter.rice, self.kg, 1)], saved["name"]
		)

		with (
			patch.object(review, "get_heard_lines", side_effect=ValueError("broken lines")),
			patch.object(frappe, "log_error") as log_error,
		):
			result = bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 120}])

		self.assertEqual(frappe.db.get_value("Sales Invoice", result["sales_invoice"], "docstatus"), 1)
		self.assertEqual(frappe.db.get_value(VOICE_LOG_DOCTYPE, voice_log, "status"), "Open")
		log_error.assert_called_once()

	def test_retention_deletes_old_recordings_and_keeps_the_transcript(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value(SETTINGS_DOCTYPE, "voice_audio_retention_days", 90)
		old_log = add_voice_log_with_audio(self.cashier)
		recent_log = add_voice_log_with_audio(self.cashier)
		frappe.db.set_value(
			VOICE_LOG_DOCTYPE, old_log, "creation", add_days(now_datetime(), -91), update_modified=False
		)

		review.delete_old_voice_audio()

		old = frappe.db.get_value(
			VOICE_LOG_DOCTYPE, old_log, ["audio", "audio_deleted_on", "transcript", "lines"], as_dict=True
		)
		self.assertIsNone(old.audio)
		self.assertTrue(old.audio_deleted_on)
		self.assertEqual((old.transcript, frappe.parse_json(old.lines)), ("1 किलो चावल", []))
		self.assertFalse(frappe.db.exists("File", {"attached_to_name": old_log}))
		self.assertTrue(frappe.db.get_value(VOICE_LOG_DOCTYPE, recent_log, "audio"))
		self.assertTrue(frappe.db.exists("File", {"attached_to_name": recent_log}))

	def test_retention_deletes_old_list_photos(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value(SETTINGS_DOCTYPE, "voice_audio_retention_days", 90)
		voice_log = frappe.new_doc(VOICE_LOG_DOCTYPE)
		voice_log.user = self.cashier
		voice_log.source = "Photo"
		voice_log.transcript = "1 किलो चावल"
		voice.save_voice_log(voice_log, make_jpeg(), "photo", "jpg")
		frappe.db.set_value(
			VOICE_LOG_DOCTYPE,
			voice_log.name,
			"creation",
			add_days(now_datetime(), -91),
			update_modified=False,
		)

		review.delete_old_voice_audio()

		self.assertIsNone(frappe.db.get_value(VOICE_LOG_DOCTYPE, voice_log.name, "photo"))
		self.assertFalse(frappe.db.exists("File", {"attached_to_name": voice_log.name}))

	def test_zero_retention_keeps_recordings_forever(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value(SETTINGS_DOCTYPE, "voice_audio_retention_days", 0)
		old_log = add_voice_log_with_audio(self.cashier)
		frappe.db.set_value(
			VOICE_LOG_DOCTYPE, old_log, "creation", add_days(now_datetime(), -400), update_modified=False
		)

		review.delete_old_voice_audio()

		self.assertTrue(frappe.db.get_value(VOICE_LOG_DOCTYPE, old_log, "audio"))

	def test_pos_manager_hears_recordings_and_other_cashiers_cannot(self):
		voice_log = add_voice_log_with_audio(self.cashier)
		audio_file = frappe.get_doc(
			"File", {"attached_to_doctype": VOICE_LOG_DOCTYPE, "attached_to_name": voice_log}
		)

		self.assertTrue(audio_file.is_private)
		self.assertTrue(frappe.has_permission(VOICE_LOG_DOCTYPE, "read", doc=voice_log, user=self.manager))
		self.assertTrue(frappe.has_permission("File", "read", doc=audio_file, user=self.manager))
		second_cashier = self.counter.second_cashier
		self.assertFalse(frappe.has_permission(VOICE_LOG_DOCTYPE, "read", doc=voice_log, user=second_cashier))
		self.assertFalse(frappe.has_permission("File", "read", doc=audio_file, user=second_cashier))

	def line(self, item_code: str, qty: float, uom: str | None = None) -> dict:
		return {"item_code": item_code, "uom": uom or self.kg, "qty": qty, "rate": None}


def add_priced_stock_item(counter, suffix: str, rate: float) -> str:
	item_code = add_stock_item(
		f"{PREFIX}-{suffix}", f"{PREFIX} {suffix.title()}", "All Item Groups", counter.kg, []
	)
	add_item_price(counter.price_list, item_code, counter.kg, rate)
	make_stock_entry(item_code=item_code, target=counter.warehouse, qty=50, rate=10, company=counter.company)
	return item_code


def heard_line(heard: str, item_code: str, uom: str, qty: float) -> dict:
	return {"heard": heard, "item_code": item_code, "item_name": item_code, "uom": uom, "qty": qty, "rate": 1}


def add_voice_log(user: str, lines: list[dict], bill_name: str | None = None, corrections=None) -> str:
	voice_log = frappe.new_doc(VOICE_LOG_DOCTYPE)
	voice_log.user = user
	voice_log.transcript = "1 किलो चावल"
	voice_log.lines = frappe.as_json(lines)
	voice_log.corrections = frappe.as_json(corrections) if corrections else None
	voice_log.bill = bill_name
	voice_log.insert(ignore_permissions=True)
	return voice_log.name


def add_voice_log_with_audio(user: str) -> str:
	current_user = frappe.session.user
	frappe.set_user(user)
	voice_log = frappe.new_doc(VOICE_LOG_DOCTYPE)
	voice_log.user = user
	voice_log.transcript = "1 किलो चावल"
	voice_log.lines = "[]"
	voice.save_voice_log(voice_log, make_wav(0.1), "audio", "wav")
	frappe.set_user(current_user)
	return voice_log.name


def set_audio_request(seconds: float):
	builder = EnvironBuilder(
		method="POST", data={"audio": (io.BytesIO(make_wav(seconds)), "order.wav", "audio/wav")}
	)
	frappe.local.request = builder.get_request()


def summarize(comparison: str) -> list[tuple]:
	return [
		(row["kind"], (row["heard"] or {}).get("item_code"), (row["billed"] or {}).get("item_code"))
		for row in frappe.parse_json(comparison)
	]
