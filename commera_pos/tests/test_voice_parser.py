import json
import pathlib

from frappe.tests import UnitTestCase

from commera_pos.voice.checks import check_bill
from commera_pos.voice.lexicon import build_lexicon
from commera_pos.voice.parser import build_index, parse_order

FIXTURE_PATH = pathlib.Path(__file__).parent / "fixtures" / "voice_items.json"


class TestVoiceParser(UnitTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
		cls.lexicon = build_lexicon(fixture["items"], fixture["generic_names"])
		cls.index = build_index(cls.lexicon)

	def bill_lines(self, text: str) -> list[dict]:
		return check_bill(parse_order(text, self.lexicon, self.index), self.index)["lines"]

	def assert_lines(self, text: str, expected: list[tuple]) -> list[dict]:
		lines = self.bill_lines(text)
		self.assertEqual([(line["item_code"], line["qty"]) for line in lines], expected, text)
		return lines

	def test_hindi_numbers_and_fractions(self):
		self.assert_lines(
			"पाव किलो जीरा, आधा किलो चीनी, डेढ़ किलो आटा, ढाई किलो बेसन, साढ़े तीन किलो मैदा",
			[
				("MD-VL-JEERA", 0.25),
				("MD-VL-CHEENI", 0.5),
				("MD-VL-AATA-AASHIRVAAD", 1.5),
				("MD-VL-BESAN", 2.5),
				("MD-VL-MAIDA", 3.5),
			],
		)
		self.assert_lines(
			"सवा किलो चीनी और पौने दो किलो आटा",
			[("MD-VL-CHEENI", 1.25), ("MD-VL-AATA-AASHIRVAAD", 1.75)],
		)

	def test_units_convert_to_the_stock_uom(self):
		lines = self.assert_lines(
			"500 ग्राम जीरा, 2 पैकेट पारले जी", [("MD-VL-JEERA", 0.5), ("MD-VL-PARLE-G", 2)]
		)
		self.assertEqual([line["uom"] for line in lines], ["Kg", "Packet"])

	def test_spoken_rate_per_kg(self):
		[line] = self.assert_lines(
			"भैया ढाई किलो बासमती चावल 120 रुपये किलो वाला", [("MD-VL-CHAWAL-BASMATI", 2.5)]
		)
		self.assertEqual(line["rate"], 120)
		self.assertTrue(line["rate_spoken"])
		self.assertEqual(line["amount"], 300)

	def test_cloud_transcript_with_digits_rupee_sign_and_punctuation(self):
		lines = self.assert_lines(
			"2.5 किलो बासमती चावल ₹120 किलो वाला, 1,000 ग्राम चीनी, टाटा नमक ₹25 किलो का है।",
			[("MD-VL-CHAWAL-BASMATI", 2.5), ("MD-VL-CHEENI", 1), ("MD-VL-TATA-NAMAK", 1)],
		)
		self.assertEqual([line["rate"] for line in lines], [120, 44, 25])

	def test_ambiguous_word_becomes_an_amber_pick_row(self):
		pick, sugar = self.assert_lines("1 किलो तोर दाल, 2 किलो चीनी", [(None, 1), ("MD-VL-CHEENI", 2)])
		self.assertTrue(pick["amber"])
		self.assertEqual(pick["reason"], "ambiguous")
		self.assertEqual(pick["heard"], "दाल")
		self.assertIn("MD-VL-TOOR-DAL", [row["item_code"] for row in pick["suggestions"]])
		self.assertFalse(sugar["amber"])

	def test_quantity_without_item_becomes_an_amber_pick_row(self):
		lines = self.assert_lines("2 शर्ट, 1 एक्सेल, 3 लाइफबॉय", [(None, 2), (None, 1), ("MD-VL-LIFEBUOY", 3)])
		self.assertEqual([line["reason"] for line in lines[:2]], ["qty_without_item"] * 2)
		self.assertEqual([line["heard"] for line in lines[:2]], ["2 शर्ट", "1 एक्सेल"])
		self.assertTrue(all(line["amber"] for line in lines[:2]))

	def test_low_confidence_word_keeps_its_best_suggestion_amber(self):
		[pick] = self.assert_lines("घिया", [("MD-VL-DESI-GHEE-AMUL", 1)])
		self.assertEqual(pick["reason"], "low_confidence")
		self.assertTrue(pick["amber"])

	def test_misheard_leading_filler_does_not_take_the_next_quantity(self):
		lines = self.assert_lines(
			"घिया, 5 किलो आटा, 2 किलो चीनी, 1 लीटर सरसों तेल",
			[
				("MD-VL-DESI-GHEE-AMUL", 1),
				("MD-VL-AATA-AASHIRVAAD", 5),
				("MD-VL-CHEENI", 2),
				("MD-VL-SARSON-TEL", 1),
			],
		)
		self.assertTrue(lines[0]["amber"])
		self.assertFalse(any(line["amber"] for line in lines[1:]))

	def test_exact_leading_item_alone_before_first_quantity_is_amber(self):
		dhaniya, rice, moong = self.assert_lines(
			"धनिया, 2.5 किलो बासमती चावल ₹120 किलो वाला, 1 किलो मूंग दाल",
			[("MD-VL-DHANIYA-POWDER", 1), ("MD-VL-CHAWAL-BASMATI", 2.5), ("MD-VL-MOONG-DAL", 1)],
		)
		self.assertEqual(dhaniya["reason"], "alone_before_first_qty")
		self.assertTrue(dhaniya["amber"])
		self.assertFalse(dhaniya["qty_spoken"])
		self.assertEqual(rice["rate"], 120)
		self.assertFalse(moong["amber"])

	def test_item_then_quantity_order_still_binds_backward(self):
		self.assert_lines("आटा 5 किलो, चीनी 2 किलो", [("MD-VL-AATA-AASHIRVAAD", 5), ("MD-VL-CHEENI", 2)])
		self.assert_lines("टाटा नमक दो, टाटा टी एक", [("MD-VL-TATA-NAMAK", 2), ("MD-VL-CHAI-PATTI-TATA", 1)])

	def test_paanch_heard_for_paav_is_flagged_not_changed(self):
		[line] = self.assert_lines("पाँच किलो जीरा", [("MD-VL-JEERA", 5)])
		self.assertTrue(line["amber"])
		self.assertTrue(line["rule_flagged"])
		self.assertEqual(line["suggested_qty"], 0.25)

	def test_saat_heard_for_saath_rate_is_flagged_not_changed(self):
		[line] = self.assert_lines("दो किलो गुड़ सात रुपये किलो", [("MD-VL-GUD", 2)])
		self.assertEqual(line["rate"], 7)
		self.assertTrue(line["rule_flagged"])
		self.assertEqual(line["suggested_rate"], 60)

	def test_dropped_hundred_is_only_a_suggestion(self):
		[line] = self.assert_lines("एक किलो तुअर दाल 60 रुपये किलो", [("MD-VL-TOOR-DAL", 1)])
		self.assertEqual(line["rate"], 60)
		self.assertEqual(line["suggested_rate"], 160)
		self.assertTrue(line["amber"])

	def test_plain_order_has_no_amber_rows(self):
		lines = self.assert_lines(
			"दो किलो आटा, एक किलो चीनी", [("MD-VL-AATA-AASHIRVAAD", 2), ("MD-VL-CHEENI", 1)]
		)
		self.assertFalse(any(line["amber"] for line in lines))

	def test_spoken_unit_picks_that_unit_of_the_item(self):
		sugar = {
			"item_code": "LOOSE-SUGAR",
			"item_name": "Sugar",
			"stock_uom": "Kg",
			"uoms": ["Kg", "Bag"],
			"rate": 60,
			"uom_rates": {"Kg": 60, "Bag": 2900},
			"spoken_names": [{"text": "चीनी", "kind": "alias"}],
		}
		lexicon = build_lexicon([sugar])
		lines = check_bill(parse_order("2 किलो चीनी, 1 बोरी चीनी", lexicon), build_index(lexicon))["lines"]
		self.assertEqual(
			[(line["item_code"], line["qty"], line["uom"], line["rate"]) for line in lines],
			[("LOOSE-SUGAR", 2, "Kg", 60), ("LOOSE-SUGAR", 1, "Bag", 2900)],
		)
		self.assertFalse(any(line["amber"] for line in lines))
