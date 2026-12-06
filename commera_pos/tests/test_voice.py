import io
import wave
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import random_string
from frappe.utils.password import set_encrypted_password
from PIL import Image
from werkzeug.test import EnvironBuilder

from commera_pos.api import bill, shift, voice
from commera_pos.context import SETTINGS_DOCTYPE
from commera_pos.tests.test_bill import add_counter, add_stock_item
from commera_pos.tests.test_catalog import add_item_price, add_uom, save_counter_item_groups
from commera_pos.voice import photo, resolver, speech
from commera_pos.voice.catalog import ALIAS_DOCTYPE, clear_voice_catalog, get_keyterms, get_voice_lexicon

PREFIX = f"TVOI{random_string(4).upper()}"
SUGAR_NAMES = ["चीनी", "शक्कर", "khaand"]
KG_UOM = "Kg"
BAG_UOM = "Bag"
TRANSCRIPT = "2 किलो चीनी, 1 बोरी शक्कर, 1 किलो तोर दाल"
AI_MODEL = "groq/openai/gpt-oss-120b"
AI_FALLBACK_MODEL = "mistral/mistral-small-latest"
ANTHROPIC_MODEL = "anthropic/claude-haiku-5-5"
PHOTO_MODEL = "openrouter/google/gemini-3.1-flash-lite"
PHOTO_FALLBACK_MODEL = "openrouter/anthropic/claude-haiku-5.5"


class FakeResponse:
	def __init__(self, status_code: int, body: dict):
		self.status_code = status_code
		self.body = body
		self.text = frappe.as_json(body)

	def json(self):
		return self.body


class TestVoice(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.counter = add_counter(PREFIX)
		for item_code in frappe.get_all(ALIAS_DOCTYPE, pluck="item", distinct=True):
			frappe.db.set_value("Item", item_code, "disabled", 1)
		for uom_name, whole_number in ((KG_UOM, 0), (BAG_UOM, 1)):
			if not frappe.db.exists("UOM", uom_name):
				add_uom(uom_name, whole_number)
		cls.sugar = add_stock_item(
			f"{PREFIX}-SUGAR",
			f"{PREFIX} Loose Sugar",
			"All Item Groups",
			KG_UOM,
			[(BAG_UOM, 50)],
		)
		for alias in SUGAR_NAMES:
			add_alias(cls.sugar, alias)
		for dal in ("CHANA", "URAD"):
			dal_item = add_stock_item(
				f"{PREFIX}-{dal}", f"{PREFIX} {dal.title()}", "All Item Groups", KG_UOM, []
			)
			add_alias(dal_item, "दाल")
		add_item_price(cls.counter.price_list, cls.sugar, KG_UOM, 60)
		add_item_price(cls.counter.price_list, cls.sugar, BAG_UOM, 2900)
		frappe.db.set_single_value(SETTINGS_DOCTYPE, "enable_voice_billing", 1)
		frappe.set_user(cls.counter.cashier)
		shift.open_shift([{"mode_of_payment": "Cash", "amount": 0}])
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		super().tearDownClass()
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)
		clear_voice_catalog()

	def setUp(self):
		clear_voice_catalog()
		set_encrypted_password(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE, "test-key", "sarvam_api_key")
		frappe.db.set_single_value(
			SETTINGS_DOCTYPE, {"enable_ai_resolution": 0, "photo_model": None, "photo_fallback_model": None}
		)
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)
		frappe.set_user(self.counter.cashier)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.request = None

	def test_aliases_reach_the_lexicon(self):
		catalog = get_voice_lexicon(self.counter.price_list)
		[sugar] = [item for item in catalog["lexicon"]["items"] if item["item_code"] == self.sugar]
		self.assertTrue(set(SUGAR_NAMES) <= {form["text"] for form in sugar["spoken_forms"]})
		self.assertEqual(sugar["uom_rates"], {KG_UOM: 60, BAG_UOM: 2900})
		self.assertLessEqual(len(catalog["keyterms"]), speech.MAX_KEYTERMS)

	def test_new_alias_is_heard_on_the_next_order(self):
		frappe.set_user("Administrator")
		toor = add_stock_item(f"{PREFIX}-TOOR", f"{PREFIX} Toor", "All Item Groups", KG_UOM, [])
		add_item_price(self.counter.price_list, toor, KG_UOM, 150)
		frappe.set_user(self.counter.cashier)
		[before] = voice.parse_order_text("1 किलो arhar daal")["lines"]
		self.assertNotEqual(before["item_code"], toor)

		frappe.set_user("Administrator")
		add_alias(toor, "अरहर दाल")
		frappe.set_user(self.counter.cashier)
		[after] = voice.parse_order_text("1 किलो arhar daal")["lines"]
		self.assertEqual(
			(after["item_code"], after["uom"], after["qty"], after["rate"]), (toor, KG_UOM, 1, 150)
		)

	def test_voice_catalog_lists_sellable_items_with_active_aliases(self):
		frappe.set_user("Administrator")
		add_alias(self.sugar, "मीठा", status="Suggested")
		frappe.set_user(self.counter.cashier)
		catalog = voice.get_voice_catalog()

		[sugar] = [row for row in catalog if row["item_code"] == self.sugar]
		self.assertEqual(
			sugar,
			{
				"item_code": self.sugar,
				"item_name": f"{PREFIX} Loose Sugar",
				"stock_uom": KG_UOM,
				"uoms": [KG_UOM, BAG_UOM],
				"aliases": SUGAR_NAMES,
			},
		)

	def test_learn_alias_suggests_first_then_activates_on_the_second_pick(self):
		toor = self.add_priced_item("LEARN")
		voice_log = add_voice_log(self.counter.cashier)
		other_log = add_voice_log("Administrator")

		first = voice.learn_alias("तुवर", toor, voice_log)
		self.assertEqual(
			(first["alias"], first["source"], first["status"], first["times_heard"]),
			("तुवर", "Cashier pick", "Suggested", 1),
		)
		self.assertNotIn("तुवर", self.get_catalog_row(toor)["aliases"])

		second = voice.learn_alias("tuvar", toor, other_log)
		self.assertEqual(
			(second["name"], second["status"], second["times_heard"]), (first["name"], "Active", 2)
		)
		self.assertIn("तुवर", self.get_catalog_row(toor)["aliases"])

		corrections = frappe.parse_json(
			frappe.db.get_value(voice.VOICE_LOG_DOCTYPE, voice_log, "corrections")
		)
		self.assertEqual([(row["heard"], row["item_code"]) for row in corrections], [("तुवर", toor)])
		self.assertTrue(corrections[0]["at"])
		self.assertIsNone(frappe.db.get_value(voice.VOICE_LOG_DOCTYPE, other_log, "corrections"))

	def test_learn_alias_skips_unit_number_and_function_words(self):
		toor = self.add_priced_item("SKIP")
		voice_log = add_voice_log(self.counter.cashier)
		for heard in ("किलो", "दो किलो", "aur", "250", "और भैया"):
			self.assertIsNone(voice.learn_alias(heard, toor, voice_log), heard)
		self.assertFalse(frappe.db.exists(ALIAS_DOCTYPE, {"item": toor}))
		corrections = frappe.parse_json(
			frappe.db.get_value(voice.VOICE_LOG_DOCTYPE, voice_log, "corrections")
		)
		self.assertEqual(len(corrections), 5)

	def test_cashier_reads_aliases_but_cannot_change_them(self):
		frappe.set_user("Administrator")
		added = voice.add_item_alias(self.sugar, "sakkar ki bori")
		self.assertEqual((added["source"], added["status"], added["times_heard"]), ("Manual", "Active", 0))
		frappe.set_user(self.counter.cashier)

		self.assertEqual(voice.get_item_aliases(self.sugar)[0]["name"], added["name"])
		self.assertEqual(set(voice.get_item_aliases(self.sugar)[0]), set(voice.ALIAS_FIELDS))
		with self.assertRaises(frappe.PermissionError):
			voice.add_item_alias(self.sugar, "मिश्री")
		with self.assertRaises(frappe.PermissionError):
			voice.update_item_alias(added["name"], "Suggested")
		with self.assertRaises(frappe.PermissionError):
			voice.remove_item_alias(added["name"])

		frappe.set_user("Administrator")
		self.assertEqual(voice.update_item_alias(added["name"], "Suggested")["status"], "Suggested")
		voice.remove_item_alias(added["name"])
		self.assertFalse(frappe.db.exists(ALIAS_DOCTYPE, added["name"]))

	def test_keyterms_put_an_item_sold_this_month_first(self):
		saved = bill.save_bill(lines=[{"item_code": self.counter.rice, "uom": self.counter.kg, "qty": 1}])
		bill.pay_bill(saved["name"], [{"mode_of_payment": "Cash", "amount": 120}])
		rows = [
			{"item_code": self.sugar, "item_name": "Aaa Sugar", "aliases": ["चीनी", "khaand"]},
			{
				"item_code": self.counter.rice,
				"item_name": "Sona Rice",
				"aliases": ["चावल", "chawal", "क" * 65, "बासमती"],
			},
		]
		self.assertEqual(get_keyterms(rows), ["Sona Rice", "चावल", "Aaa Sugar", "चीनी", "बासमती"])

	def test_spoken_amount_bills_that_amount_to_the_paisa(self):
		frappe.set_user("Administrator")
		cardamom = add_stock_item(f"{PREFIX}-ELAICHI", f"{PREFIX} Elaichi", "All Item Groups", KG_UOM, [])
		add_alias(cardamom, "इलायची")
		add_item_price(self.counter.price_list, cardamom, KG_UOM, 3200)
		clear_voice_catalog()
		frappe.set_user(self.counter.cashier)

		[line] = voice.parse_order_text("पचास रुपये की इलायची")["lines"]
		self.assertEqual((line["item_code"], line["qty"]), (cardamom, 0.015625))
		self.assertEqual(round(line["qty"] * line["rate"], 2), 50)

	def test_voice_hears_only_items_of_the_counter_groups(self):
		frappe.set_user("Administrator")
		counter_group, other_group = (
			frappe.get_doc(
				{
					"doctype": "Item Group",
					"item_group_name": f"{PREFIX} {name}",
					"parent_item_group": "All Item Groups",
				}
			)
			.insert()
			.name
			for name in ("Spices", "Hardware")
		)
		mace = add_stock_item(f"{PREFIX}-JAVITRI", f"{PREFIX} Javitri", counter_group, KG_UOM, [])
		nails = add_stock_item(f"{PREFIX}-KEEL", f"{PREFIX} Keel", other_group, KG_UOM, [])
		add_alias(mace, "जावित्री")
		add_alias(nails, "कील")
		for item_code in (mace, nails):
			add_item_price(self.counter.price_list, item_code, KG_UOM, 100)
		save_counter_item_groups(self.counter.pos_profile, [counter_group])
		self.addCleanup(save_counter_item_groups, self.counter.pos_profile, [])
		clear_voice_catalog()
		frappe.set_user(self.counter.cashier)

		lines = voice.parse_order_text("1 किलो जावित्री, 1 किलो कील")["lines"]
		self.assertEqual([line["item_code"] for line in lines if line["item_code"]], [mace])

	def test_typed_order_prices_kilo_and_bag_from_the_price_list(self):
		result = voice.parse_order_text("2 किलो चीनी, 1 बोरी शक्कर")

		self.assertIsNone(result["voice_log"])
		self.assertEqual(
			[(line["item_code"], line["uom"], line["qty"], line["rate"]) for line in result["lines"]],
			[(self.sugar, KG_UOM, 2, 60), (self.sugar, BAG_UOM, 1, 2900)],
		)
		self.assertFalse(any(line["amber"] for line in result["lines"]))

	def test_spoken_pack_size_bills_one_pack_and_picks_the_matching_size(self):
		frappe.set_user("Administrator")
		atta = add_stock_item(f"{PREFIX}-ATTA", f"{PREFIX} Atta 5kg", "All Item Groups", BAG_UOM, [])
		add_alias(atta, "आशीर्वाद आटा")
		for size in ("500g", "1kg"):
			namkeen = add_stock_item(
				f"{PREFIX}-NAMKEEN-{size}", f"{PREFIX} Namkeen {size}", "All Item Groups", BAG_UOM, []
			)
			add_alias(namkeen, "बालाजी")
			add_item_price(self.counter.price_list, namkeen, BAG_UOM, 100)
		add_item_price(self.counter.price_list, atta, BAG_UOM, 220)
		clear_voice_catalog()
		frappe.set_user(self.counter.cashier)

		[five_kilo] = voice.parse_order_text("आशीर्वाद आटा 5 किलो")["lines"]
		self.assertEqual((five_kilo["item_code"], five_kilo["qty"], five_kilo["uom"]), (atta, 1, BAG_UOM))
		self.assertFalse(five_kilo["amber"])

		[ten_kilo] = voice.parse_order_text("आशीर्वाद आटा 10 किलो")["lines"]
		self.assertEqual((ten_kilo["item_code"], ten_kilo["qty"]), (atta, 1))
		self.assertTrue(ten_kilo["amber"])

		[half_kilo] = voice.parse_order_text("बालाजी आधा किलो")["lines"]
		self.assertEqual((half_kilo["item_code"], half_kilo["qty"]), (f"{PREFIX}-NAMKEEN-500g", 1))

	def test_spoken_rate_is_returned_and_flagged_not_charged_without_rate_change(self):
		frappe.db.set_value("POS Profile", self.counter.pos_profile, "allow_rate_change", 0)
		frappe.clear_document_cache("POS Profile", self.counter.pos_profile)
		[line] = voice.parse_order_text("1 किलो चीनी 70 रुपये किलो")["lines"]

		self.assertEqual((line["rate"], line["spoken_rate"]), (60, 70))
		self.assertTrue(line["amber"])
		self.assertEqual(line["reasons"], ["Spoken rate ₹70 differs from list ₹60"])

	def test_read_order_transcribes_logs_and_returns_the_contract(self):
		self.set_audio_request(seconds=3)
		with patch.object(
			speech.requests,
			"post",
			return_value=FakeResponse(200, {"transcript": TRANSCRIPT, "request_id": "r-1"}),
		) as post:
			result = voice.read_order(recorded_seconds=4.2)

		sent = post.call_args.kwargs
		self.assertEqual(sent["headers"], {"api-subscription-key": "test-key"})
		self.assertEqual(sent["data"]["model"], speech.SARVAM_MODEL)
		self.assertEqual(
			frappe.parse_json(sent["data"]["keyterms"]),
			get_voice_lexicon(self.counter.price_list)["keyterms"],
		)
		self.assertEqual(result["transcript"], TRANSCRIPT)
		kilo, bag, pick = result["lines"]
		self.assertEqual(
			(kilo["item_code"], kilo["uom"], kilo["qty"], kilo["rate"]), (self.sugar, KG_UOM, 2, 60)
		)
		self.assertEqual(
			(bag["item_code"], bag["uom"], bag["qty"], bag["rate"]), (self.sugar, BAG_UOM, 1, 2900)
		)
		self.assertEqual(
			set(kilo),
			{
				"item_code",
				"item_name",
				"uom",
				"qty",
				"rate",
				"spoken_rate",
				"amber",
				"reasons",
				"heard",
				"suggestions",
				"resolved_by",
			},
		)
		self.assertIsNone(pick["item_code"])
		self.assertIsNone(pick["rate"])
		self.assertTrue(pick["amber"])
		self.assertEqual(pick["reasons"], ["Heard 'दाल' — more than one item fits, pick one"])

		voice_log = frappe.get_doc(voice.VOICE_LOG_DOCTYPE, result["voice_log"])
		self.assertEqual(voice_log.user, self.counter.cashier)
		self.assertEqual(voice_log.pos_profile, self.counter.pos_profile)
		self.assertEqual((voice_log.recorded_seconds, voice_log.sent_seconds), (4.2, 3))
		self.assertAlmostEqual(voice_log.cost_inr, 3 / 60 * speech.SARVAM_INR_PER_MINUTE, places=4)
		self.assertEqual(voice_log.request_id, "r-1")
		self.assertEqual(frappe.parse_json(voice_log.lines), result["lines"])
		self.assertTrue(frappe.db.get_value("File", {"file_url": voice_log.audio}, "is_private"))

	def test_disabled_voice_or_missing_key_throws_before_any_call(self):
		self.set_audio_request(seconds=1)
		with patch.object(speech.requests, "post") as post:
			frappe.db.set_single_value(SETTINGS_DOCTYPE, "enable_voice_billing", 0)
			frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)
			with self.assertRaisesRegex(frappe.ValidationError, "Voice billing is off"):
				voice.read_order()
			with self.assertRaisesRegex(frappe.ValidationError, "Voice billing is off"):
				voice.parse_order_text("1 किलो चीनी")

			frappe.db.set_single_value(SETTINGS_DOCTYPE, "enable_voice_billing", 1)
			frappe.db.delete("__Auth", {"doctype": SETTINGS_DOCTYPE, "fieldname": "sarvam_api_key"})
			frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)
			with self.assertRaisesRegex(frappe.ValidationError, "Sarvam API key"):
				voice.read_order()
		post.assert_not_called()

	def test_oversize_or_long_audio_is_rejected_without_a_call(self):
		with patch.object(speech.requests, "post") as post:
			with self.assertRaisesRegex(frappe.ValidationError, "larger than 5 MB"):
				speech.transcribe(b"0" * (speech.MAX_AUDIO_BYTES + 1), "order.wav")
			with self.assertRaisesRegex(frappe.ValidationError, "Keep an order under 30 seconds"):
				speech.transcribe(make_wav(31), "order.wav")
			with self.assertRaisesRegex(frappe.ValidationError, "WAV"):
				speech.transcribe(b"not audio", "order.wav")
		post.assert_not_called()

	def test_service_error_is_a_clear_message(self):
		with patch.object(speech.requests, "post", return_value=FakeResponse(500, {"error": "boom"})):
			with self.assertRaisesRegex(speech.SpeechServiceError, r"returned an error \(500\)"):
				speech.transcribe(make_wav(1), "order.wav")
		with patch.object(speech.requests, "post", side_effect=speech.requests.ConnectionError("down")):
			with self.assertRaisesRegex(speech.SpeechServiceError, "Could not reach"):
				speech.transcribe(make_wav(1), "order.wav")

	def test_ai_is_not_asked_about_a_clean_order(self):
		self.enable_ai()
		with patch("litellm.completion") as completion:
			[line] = voice.parse_order_text("2 किलो चीनी")["lines"]
		completion.assert_not_called()
		self.assertEqual((line["item_code"], line["amber"], line["resolved_by"]), (self.sugar, False, None))

	def test_ai_pick_among_candidates_is_applied_and_stays_amber(self):
		self.enable_ai()
		urad = f"{PREFIX}-URAD"
		with self.patch_ai(ai_answer("set", urad, 2, KG_UOM)) as completion:
			[line] = voice.parse_order_text("2 किलो दाल")["lines"]

		request = completion.call_args.kwargs
		self.assertEqual((request["model"], request["api_key"]), (AI_MODEL, "test-key"))
		self.assertEqual(request["timeout"], resolver.TIMEOUT_SECONDS + resolver.TIMEOUT_SECONDS_PER_ROW)
		row_schema = request["response_format"]["json_schema"]["schema"]["properties"]["rows"]["properties"]
		self.assertEqual(set(row_schema), {"row_0"})
		self.assertTrue(
			{f"{PREFIX}-CHANA", urad} <= set(row_schema["row_0"]["properties"]["item_code"]["enum"])
		)
		self.assertIn("2 किलो दाल", request["messages"][1]["content"])
		self.assertEqual((line["item_code"], line["qty"], line["uom"]), (urad, 2, KG_UOM))
		self.assertTrue(line["amber"])
		self.assertEqual(line["resolved_by"], "ai")
		self.assertEqual(line["reasons"][0], "AI picked this for “दाल”, check it")

	def test_ai_item_outside_the_candidates_is_rejected(self):
		self.enable_ai()
		with self.patch_ai(ai_answer("set", self.sugar, 2, KG_UOM)):
			[line] = voice.parse_order_text("2 किलो दाल")["lines"]
		self.assertIsNone(line["item_code"])
		self.assertIsNone(line["resolved_by"])
		self.assertTrue(line["amber"])

	def test_ai_failure_returns_the_parser_lines_and_logs_once(self):
		parser_lines = voice.parse_order_text("2 किलो दाल")["lines"]
		self.enable_ai()
		with (
			self.patch_ai(side_effect=TimeoutError("slow")) as completion,
			patch.object(resolver.frappe, "log_error") as log_error,
		):
			lines = voice.parse_order_text("2 किलो दाल")["lines"]
		self.assertEqual(lines, parser_lines)
		self.assertEqual(
			[call.kwargs["model"] for call in completion.call_args_list], [AI_MODEL, AI_FALLBACK_MODEL]
		)
		log_error.assert_called_once()

	def test_fallback_model_answers_when_the_primary_fails(self):
		self.enable_ai()
		urad = f"{PREFIX}-URAD"
		with self.patch_ai(side_effect=[TimeoutError("slow"), ai_answer("set", urad, 2, KG_UOM)]):
			lines, ai_call = voice.read_lines(
				"2 किलो दाल", get_voice_lexicon(self.counter.price_list), voice.get_voice_pos_profile()
			)
		self.assertEqual((lines[0]["item_code"], lines[0]["resolved_by"]), (urad, "ai"))
		self.assertEqual(
			(ai_call["model"], ai_call["fallback"], ai_call["rows_changed"]), (AI_FALLBACK_MODEL, True, 1)
		)

	def test_read_order_stores_the_ai_call_on_the_voice_log(self):
		self.enable_ai()
		self.set_audio_request(seconds=3)
		with (
			patch.object(
				speech.requests,
				"post",
				return_value=FakeResponse(200, {"transcript": TRANSCRIPT, "request_id": "r-2"}),
			),
			self.patch_ai(ai_answer("set", f"{PREFIX}-CHANA", 1, KG_UOM, row="row_2")),
		):
			result = voice.read_order(recorded_seconds=3)

		self.assertEqual(result["lines"][2]["resolved_by"], "ai")
		voice_log = frappe.get_doc(voice.VOICE_LOG_DOCTYPE, result["voice_log"])
		self.assertEqual((voice_log.ai_model, voice_log.ai_rows_changed), (AI_MODEL, 1))
		self.assertAlmostEqual(voice_log.ai_cost_inr, 0.0001 * resolver.USD_TO_INR, places=4)
		self.assertEqual(frappe.parse_json(voice_log.ai_call)["prompt_tokens"], 100)

	def test_anthropic_request_caches_the_system_block_and_sends_no_sampling_params(self):
		self.enable_ai(ai_model=ANTHROPIC_MODEL)
		urad = f"{PREFIX}-URAD"
		with self.patch_ai(ai_answer("set", urad, 2, KG_UOM)) as completion:
			[line] = voice.parse_order_text("2 किलो दाल")["lines"]

		request = completion.call_args.kwargs
		self.assertEqual(request["model"], ANTHROPIC_MODEL)
		self.assertFalse(
			{"temperature", "top_p", "reasoning_effort", "thinking", "response_format"} & set(request)
		)
		self.assertNotIn("budget_tokens", frappe.as_json(request))
		system_message, user_message = request["messages"]
		self.assertEqual(system_message["content"][0]["cache_control"], {"type": "ephemeral"})
		self.assertIn("2 किलो दाल", user_message["content"])
		self.assertEqual(request["output_config"]["effort"], resolver.REASONING_EFFORT)
		row_schema = request["output_config"]["format"]["schema"]["properties"]["rows"]["properties"]
		self.assertIn(urad, row_schema["row_0"]["properties"]["item_code"]["enum"])
		self.assertEqual((line["item_code"], line["resolved_by"], line["amber"]), (urad, "ai", True))

	def test_full_catalogue_lets_the_ai_pick_any_catalogue_item(self):
		self.enable_ai(ai_model=ANTHROPIC_MODEL, ai_send_full_catalogue=1)
		with self.patch_ai(ai_answer("set", self.sugar, 2, KG_UOM, as_list=True)) as completion:
			[line] = voice.parse_order_text("2 किलो दाल")["lines"]

		request = completion.call_args.kwargs
		rules, catalogue, order = request["messages"]
		self.assertEqual(
			[message["role"] for message in (rules, catalogue, order)], ["system", "system", "user"]
		)
		self.assertNotIn("cache_control", rules["content"][0])
		self.assertEqual(catalogue["content"][0]["cache_control"], {"type": "ephemeral"})
		self.assertIn(self.sugar, catalogue["content"][0]["text"])
		self.assertIn("शक्कर", catalogue["content"][0]["text"])
		self.assertNotIn("शक्कर", order["content"])
		row_schema = request["output_config"]["format"]["schema"]["properties"]["rows"]["items"]
		self.assertTrue({self.sugar, f"{PREFIX}-URAD"} <= set(row_schema["properties"]["item_code"]["enum"]))
		self.assertEqual((line["item_code"], line["qty"], line["resolved_by"]), (self.sugar, 2, "ai"))
		self.assertTrue(line["amber"])

	def test_full_catalogue_rejects_a_code_outside_the_catalogue(self):
		self.enable_ai(ai_send_full_catalogue=1)
		with self.patch_ai(ai_answer("set", f"{PREFIX}-NOT-SOLD", 2, KG_UOM, as_list=True)) as completion:
			[line] = voice.parse_order_text("2 किलो दाल")["lines"]

		request = completion.call_args.kwargs
		self.assertEqual(request["temperature"], 0)
		self.assertEqual([message["content"] for message in request["messages"]][1][:10], "Catalogue:")
		self.assertIsNone(line["item_code"])
		self.assertIsNone(line["resolved_by"])
		self.assertTrue(line["amber"])

	def test_list_photo_becomes_bill_lines_and_flags_what_the_model_doubts(self):
		self.enable_photo()
		self.set_photo_request()
		rows = [
			photo_row("चीनी", 2, "kg"),
			photo_row("शक्कर", 250, "g"),
			photo_row("चीनी", None, "none"),
			photo_row("शक्कर", 1, "kg", unsure=True),
		]
		with self.patch_ai(photo_answer(rows)) as completion:
			result = voice.read_list_photo()

		request = completion.call_args.kwargs
		self.assertEqual((request["model"], request["timeout"]), (PHOTO_MODEL, photo.TIMEOUT_SECONDS))
		image = request["messages"][2]["content"][0]["image_url"]["url"]
		self.assertTrue(image.startswith("data:image/jpeg;base64,"))
		kilo, quarter, no_qty, doubted = result["lines"]
		self.assertEqual(
			(kilo["item_code"], kilo["qty"], kilo["rate"], kilo["amber"]), (self.sugar, 2, 60, False)
		)
		self.assertEqual((quarter["qty"], quarter["uom"], quarter["amber"]), (0.25, KG_UOM, False))
		self.assertEqual((no_qty["item_code"], no_qty["qty"]), (self.sugar, 1))
		self.assertEqual(no_qty["reasons"], ["No quantity written for 'चीनी', check it"])
		self.assertEqual(doubted["reasons"], ["Could not read 'शक्कर' clearly in the photo, check it"])
		self.assertEqual(result["transcript"].splitlines()[1], "250 ग्राम शक्कर")

		voice_log = frappe.get_doc(voice.VOICE_LOG_DOCTYPE, result["voice_log"])
		self.assertEqual((voice_log.source, voice_log.photo_model), ("Photo", PHOTO_MODEL))
		self.assertIsNone(voice_log.audio)
		self.assertTrue(frappe.db.get_value("File", {"file_url": voice_log.photo}, "is_private"))
		self.assertEqual(frappe.parse_json(voice_log.photo_call)["rows"][0]["text"], "चीनी")
		self.assertEqual(frappe.parse_json(voice_log.lines), result["lines"])

	def test_list_photo_sends_the_counter_catalogue_as_a_stable_cached_block(self):
		self.enable_photo()
		requests = []
		for _attempt in range(2):
			clear_voice_catalog()
			self.set_photo_request()
			with self.patch_ai(photo_answer([photo_row("चीनी", 2, "kg")])) as completion:
				voice.read_list_photo()
			requests.append(completion.call_args.kwargs)

		rules, catalogue, image = requests[0]["messages"]
		self.assertEqual(
			[message["role"] for message in (rules, catalogue, image)], ["system", "system", "user"]
		)
		self.assertNotIn("cache_control", rules["content"][0])
		self.assertEqual(catalogue["content"][0]["cache_control"], {"type": "ephemeral"})
		catalogue_text = catalogue["content"][0]["text"]
		self.assertIn(self.sugar, catalogue_text)
		self.assertIn("शक्कर", catalogue_text)
		self.assertNotIn("rate", catalogue_text)
		self.assertEqual(requests[1]["messages"][1], catalogue)
		row_schema = requests[0]["response_format"]["json_schema"]["schema"]["properties"]["rows"]["items"]
		self.assertEqual(row_schema["properties"]["item_code"], {"type": "string"})

		frappe.db.set_single_value(SETTINGS_DOCTYPE, "photo_model", ANTHROPIC_MODEL)
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)
		self.set_photo_request()
		with self.patch_ai(photo_answer([photo_row("चीनी", 2, "kg")])) as completion:
			voice.read_list_photo()
		request = completion.call_args.kwargs
		self.assertEqual(request["messages"][1]["content"][0]["cache_control"], {"type": "ephemeral"})
		self.assertEqual(request["messages"][1]["content"][0]["text"], catalogue_text)
		self.assertIn(
			"item_code",
			request["output_config"]["format"]["schema"]["properties"]["rows"]["items"]["required"],
		)

	def test_list_photo_keeps_a_parser_match_the_model_agrees_with(self):
		self.enable_photo()
		self.set_photo_request()
		with self.patch_ai(photo_answer([photo_row("चीनी", 2, "kg", item_code=self.sugar)])):
			[line] = voice.read_list_photo()["lines"]
		self.assertEqual((line["item_code"], line["qty"], line["amber"]), (self.sugar, 2, False))
		self.assertIsNone(line["resolved_by"])

	def test_model_item_fills_a_parser_miss_in_the_item_unit_and_is_not_sent_to_ai_again(self):
		self.enable_ai()
		self.enable_photo()
		self.set_photo_request()
		rows = [photo_row("मीठा पाउडर", 200, "g", item_code=self.sugar)]
		with self.patch_ai(photo_answer(rows)) as completion:
			[line] = voice.read_list_photo()["lines"]

		self.assertEqual(completion.call_count, 1)
		self.assertEqual(
			(line["item_code"], line["qty"], line["uom"], line["rate"]), (self.sugar, 0.2, KG_UOM, 60)
		)
		self.assertEqual((line["amber"], line["resolved_by"], line["heard"]), (True, "ai", "मीठा पाउडर"))
		self.assertEqual(line["reasons"], [f"Read 'मीठा पाउडर', AI picked {PREFIX} Loose Sugar, check it"])

	def test_model_item_outside_the_catalogue_is_ignored(self):
		self.enable_photo()
		self.set_photo_request()
		rows = [
			photo_row("मीठा पाउडर", 2, "kg", item_code=f"{PREFIX}-NOT-SOLD"),
			photo_row("चीनी", 1, "kg", item_code=f"{PREFIX}-NOT-SOLD"),
		]
		with self.patch_ai(photo_answer(rows)):
			missed, sugar = voice.read_list_photo()["lines"]
		self.assertEqual((missed["item_code"], missed["resolved_by"], missed["amber"]), (None, None, True))
		self.assertEqual(
			(sugar["item_code"], sugar["resolved_by"], sugar["amber"]), (self.sugar, None, False)
		)

	def test_list_photo_flags_a_match_on_part_of_the_written_name(self):
		self.enable_photo()
		self.set_photo_request()
		with self.patch_ai(photo_answer([photo_row("खास शक्कर", 2, "kg")])):
			[line] = voice.read_list_photo()["lines"]
		self.assertEqual((line["item_code"], line["qty"], line["heard"]), (self.sugar, 2, "खास शक्कर"))
		self.assertEqual(line["reasons"], ["Matched only part of 'खास शक्कर', check the item"])

	def test_a_name_marked_not_sold_is_skipped_by_voice_and_photo(self):
		[soap] = voice.parse_order_text("2 किलो साबुन")["lines"]
		self.assertIsNone(soap["item_code"])

		voice.mark_not_sold("3 पैकेट साबुन")
		voice.mark_not_sold("साबुन")

		self.assertEqual(frappe.get_all(voice.NOT_SOLD_DOCTYPE, pluck="phrase"), ["साबुन"])
		[sugar] = voice.parse_order_text("2 किलो साबुन, 1 किलो चीनी")["lines"]
		self.assertEqual(sugar["item_code"], self.sugar)
		self.enable_photo()
		self.set_photo_request()
		with self.patch_ai(photo_answer([photo_row("साबुन", 1, "piece"), photo_row("चीनी", 1, "kg")])):
			result = voice.read_list_photo()
		self.assertEqual(
			([line["item_code"] for line in result["lines"]], result["not_sold"]), ([self.sugar], ["साबुन"])
		)

	def test_list_photo_needs_a_model_and_an_image_before_any_call(self):
		self.set_photo_request()
		with self.patch_ai() as completion:
			with self.assertRaisesRegex(frappe.ValidationError, "Set a photo model"):
				voice.read_list_photo()
			self.enable_photo()
			self.set_photo_request(content_type="image/gif")
			with self.assertRaisesRegex(frappe.ValidationError, "JPEG, PNG or WebP"):
				voice.read_list_photo()
			with self.assertRaisesRegex(frappe.ValidationError, "could not be opened"):
				photo.validate_photo(b"\xff\xd8\xff not a photo", "image/jpeg")
		completion.assert_not_called()

	def test_list_photo_falls_back_then_logs_a_failed_reading(self):
		self.enable_photo()
		self.set_photo_request()
		with self.patch_ai(side_effect=[TimeoutError("slow"), photo_answer([photo_row("चीनी", 2, "kg")])]):
			result = voice.read_list_photo()
		photo_call = frappe.parse_json(
			frappe.db.get_value(voice.VOICE_LOG_DOCTYPE, result["voice_log"], "photo_call")
		)
		self.assertEqual((photo_call["model"], photo_call["fallback"]), (PHOTO_FALLBACK_MODEL, True))

		self.set_photo_request()
		with (
			self.patch_ai(side_effect=TimeoutError("slow")),
			patch.object(photo.frappe, "log_error") as log_error,
			patch.object(voice.frappe.db, "commit"),
		):
			with self.assertRaises(photo.PhotoReadingError):
				voice.read_list_photo()
		log_error.assert_called_once()
		failed = frappe.get_last_doc(voice.VOICE_LOG_DOCTYPE, filters={"source": "Photo"})
		self.assertIn("Could not read the photo", failed.error)
		self.assertTrue(failed.photo)

	def enable_photo(self):
		frappe.db.set_single_value(
			SETTINGS_DOCTYPE, {"photo_model": PHOTO_MODEL, "photo_fallback_model": PHOTO_FALLBACK_MODEL}
		)
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)

	def set_photo_request(self, content_type: str = "image/jpeg"):
		builder = EnvironBuilder(
			method="POST", data={"photo": (io.BytesIO(make_jpeg()), "list.jpg", content_type)}
		)
		frappe.local.request = builder.get_request()

	def enable_ai(self, **settings):
		frappe.db.set_single_value(
			SETTINGS_DOCTYPE,
			{
				"enable_ai_resolution": 1,
				"ai_model": AI_MODEL,
				"ai_fallback_model": AI_FALLBACK_MODEL,
				"ai_send_full_catalogue": 0,
				**settings,
			},
		)
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)

	def patch_ai(self, answer: dict | None = None, side_effect=None):
		patch.object(resolver, "resolve_provider_credentials", return_value={"api_key": "test-key"}).start()
		self.addCleanup(patch.stopall)
		return patch("litellm.completion", return_value=answer, side_effect=side_effect)

	def add_priced_item(self, suffix: str) -> str:
		frappe.set_user("Administrator")
		item_code = add_stock_item(
			f"{PREFIX}-{suffix}", f"{PREFIX} {suffix.title()} Dal", "All Item Groups", KG_UOM, []
		)
		add_item_price(self.counter.price_list, item_code, KG_UOM, 150)
		frappe.set_user(self.counter.cashier)
		return item_code

	def get_catalog_row(self, item_code: str) -> dict:
		return next(row for row in voice.get_voice_catalog() if row["item_code"] == item_code)

	def set_audio_request(self, seconds: float):
		builder = EnvironBuilder(
			method="POST", data={"audio": (io.BytesIO(make_wav(seconds)), "order.wav", "audio/wav")}
		)
		frappe.local.request = builder.get_request()


def ai_answer(action: str, item_code: str, qty: float, uom: str, row: str = "row_0", as_list: bool = False):
	answer = {"action": action, "item_code": item_code, "qty": qty, "uom": uom}
	content = {"rows": [{"row": row, **answer}] if as_list else {row: answer}}
	return frappe._dict(
		choices=[frappe._dict(message=frappe._dict(content=frappe.as_json(content)))],
		usage=frappe._dict(prompt_tokens=100, completion_tokens=20),
		_hidden_params={"response_cost": 0.0001},
	)


def photo_row(text: str, qty: float | None, unit: str, unsure: bool = False, item_code: str = "") -> dict:
	return {
		"text": text,
		"item_code": item_code,
		"qty": qty,
		"unit": unit,
		"unsure": unsure,
		"reason": "smudged" if unsure else "",
	}


def photo_answer(rows: list[dict]):
	return frappe._dict(
		choices=[frappe._dict(message=frappe._dict(content=frappe.as_json({"rows": rows})))],
		usage=frappe._dict(prompt_tokens=1400, completion_tokens=200),
		_hidden_params={"response_cost": 0.001},
	)


def add_alias(item_code: str, alias_text: str, status: str = "Active") -> str:
	alias = frappe.new_doc(ALIAS_DOCTYPE)
	alias.item = item_code
	alias.alias = alias_text
	alias.status = status
	alias.insert()
	return alias.name


def add_voice_log(user: str) -> str:
	voice_log = frappe.new_doc(voice.VOICE_LOG_DOCTYPE)
	voice_log.user = user
	voice_log.transcript = "1 किलो तुवर"
	voice_log.insert(ignore_permissions=True)
	return voice_log.name


def make_jpeg() -> bytes:
	buffer = io.BytesIO()
	Image.new("RGB", (8, 8), "white").save(buffer, "JPEG")
	return buffer.getvalue()


def make_wav(seconds: float) -> bytes:
	buffer = io.BytesIO()
	with wave.open(buffer, "wb") as recording:
		recording.setnchannels(1)
		recording.setsampwidth(2)
		recording.setframerate(16000)
		recording.writeframes(b"\x00\x00" * int(16000 * seconds))
	return buffer.getvalue()
