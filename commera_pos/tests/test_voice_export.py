import io
import pathlib
import shutil
import tempfile
import zipfile

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import now_datetime, random_string

from commera_pos.api import bill, shift, voice
from commera_pos.context import SETTINGS_DOCTYPE
from commera_pos.install import POS_MANAGER_ROLE
from commera_pos.tests.test_bill import add_counter
from commera_pos.tests.test_catalog import add_user
from commera_pos.tests.test_voice import make_jpeg, make_wav
from commera_pos.voice import export

PREFIX = f"TVEX{random_string(4).upper()}"
VOICE_LOG_DOCTYPE = voice.VOICE_LOG_DOCTYPE
PHOTO_ROWS = [{"text": "चावल", "qty": 1, "unit": "set", "unsure": False, "reason": ""}]


class TestVoiceExport(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.counter = add_counter(PREFIX)
		cls.cashier = cls.counter.cashier
		cls.manager = f"{PREFIX.lower()}-manager@example.com"
		add_user(cls.manager, [POS_MANAGER_ROLE])
		frappe.db.set_single_value(SETTINGS_DOCTYPE, "enable_voice_billing", 1)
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
		self.folder = pathlib.Path(tempfile.mkdtemp())
		self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
		frappe.set_user(self.cashier)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_export_writes_billed_voice_and_photo_logs_in_stock_units(self):
		rice, bag, kg = self.counter.rice, self.counter.bag, self.counter.kg
		saved = bill.save_bill(
			lines=[
				{"item_code": rice, "uom": bag, "qty": 1, "rate": None},
				{"item_code": rice, "uom": kg, "qty": 2, "rate": None},
			]
		)
		voice_log = add_log("Voice", saved["name"])
		photo_log = add_log("Photo", saved["name"])
		unbilled_log = add_log("Voice", None)
		result = bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 815}])

		frappe.set_user(self.manager)
		export.export_test_set(folder=str(self.folder))

		index = frappe.parse_json((self.folder / "index.json").read_text())
		exported = {order["id"] for order in index["orders"]}
		self.assertTrue({voice_log, photo_log} <= exported)
		self.assertNotIn(unbilled_log, exported)
		self.assertFalse((self.folder / unbilled_log).exists())
		self.assertEqual((self.folder / voice_log / "audio.wav").read_bytes(), make_wav(0.1))
		self.assertEqual((self.folder / photo_log / "photo.jpg").read_bytes(), make_jpeg())

		order = frappe.parse_json((self.folder / voice_log / "order.json").read_text())
		self.assertEqual(
			(order["source"], order["sales_invoice"], order["transcript"], order["media"]),
			("Voice", result["sales_invoice"], "एक बोरी चावल", "audio.wav"),
		)
		self.assertEqual(order["logs_on_bill"], [voice_log, photo_log])
		self.assertEqual(
			[
				(line["item_code"], line["qty"], line["uom"], line["billed_qty"], line["billed_uom"])
				for line in order["expected_lines"]
			],
			[(rice, 5, kg, 1, bag), (rice, 2, kg, 2, kg)],
		)
		self.assertEqual(order["expected_lines"][0]["rate"], 115)

		photo_order = frappe.parse_json((self.folder / photo_log / "order.json").read_text())
		self.assertEqual((photo_order["source"], photo_order["photo_rows"]), ("Photo", PHOTO_ROWS))

	def test_export_again_overwrites_and_keeps_text_of_deleted_recordings(self):
		saved = bill.save_bill(lines=[{"item_code": self.counter.rice, "uom": self.counter.kg, "qty": 1}])
		voice_log = add_log("Voice", saved["name"])
		bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 120}])
		frappe.set_user(self.manager)
		export.export_test_set(folder=str(self.folder))
		self.assertTrue((self.folder / voice_log / "audio.wav").exists())

		frappe.db.set_value(
			VOICE_LOG_DOCTYPE,
			voice_log,
			{"audio": None, "audio_deleted_on": now_datetime()},
			update_modified=False,
		)
		export.export_test_set(folder=str(self.folder))

		order = frappe.parse_json((self.folder / voice_log / "order.json").read_text())
		self.assertEqual((order["media"], order["media_missing"]), (None, True))
		self.assertEqual(order["transcript"], "एक बोरी चावल")
		self.assertFalse((self.folder / voice_log / "audio.wav").exists())

	def test_download_returns_a_zip_of_the_test_set(self):
		saved = bill.save_bill(lines=[{"item_code": self.counter.rice, "uom": self.counter.kg, "qty": 1}])
		voice_log = add_log("Voice", saved["name"])
		bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 120}])

		frappe.set_user(self.manager)
		export.download_test_set(source="Voice")

		self.assertEqual(frappe.local.response.type, "download")
		with zipfile.ZipFile(io.BytesIO(frappe.local.response.filecontent)) as archive:
			names = set(archive.namelist())
		self.assertTrue({"index.json", f"{voice_log}/order.json", f"{voice_log}/audio.wav"} <= names)

	def test_only_managers_can_export(self):
		with self.assertRaises(frappe.PermissionError):
			export.export_test_set(folder=str(self.folder))
		with self.assertRaises(frappe.PermissionError):
			export.download_test_set()
		self.assertEqual(list(self.folder.iterdir()), [])


def add_log(source: str, bill_name: str | None) -> str:
	voice_log = frappe.new_doc(VOICE_LOG_DOCTYPE)
	voice_log.user = frappe.session.user
	voice_log.source = source
	voice_log.bill = bill_name
	voice_log.transcript = "एक बोरी चावल"
	voice_log.lines = "[]"
	if source == "Photo":
		voice_log.photo_call = frappe.as_json({"model": "test/model", "rows": PHOTO_ROWS})
		voice.save_voice_log(voice_log, make_jpeg(), "photo", "jpg")
	else:
		voice.save_voice_log(voice_log, make_wav(0.1), "audio", "wav")
	return voice_log.name
