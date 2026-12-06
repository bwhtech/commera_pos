from frappe.utils.data import cint, flt

from commera_pos.voice.parser import list_rate

RATE_TOLERANCE = 0.30
SPICE_RATE_PER_KG = 200
MAX_QTY_BY_UOM = {"Kg": 25, "Litre": 15, "Packet": 20, "Nos": 24}
MIN_QTY_BY_UOM = {"Kg": 0.01, "Litre": 0.05}
WHOLE_NUMBER_UOMS = {"Packet", "Nos"}

# Hindi number words ASR confuses: सात/साठ, सत्रह/सत्तर, and पाव heard as पाँच.
RATE_HOMOPHONES = {7: [60], 60: [7], 17: [70], 70: [17]}
QTY_HOMOPHONES = {5: [0.25]}
DROPPED_HUNDREDS = [100, 200]


def check_bill(bill: dict, index: dict) -> dict:
	lines = []
	for line in bill["lines"]:
		item = index["items"].get(line["item_code"])
		if item and line["uom"] != item["uom"]:
			item = dict(item, uom=line["uom"], rate=list_rate(item, line["uom"]))
		reasons, suggestion = check_line(line, item) if item else ([], {})
		if reasons:
			line = dict(
				line,
				**suggestion,
				amber=True,
				rule_flagged=True,
				flag_reasons=[*line.get("flag_reasons", []), *reasons],
			)
		lines.append(line)
	return dict(bill, lines=lines)


def check_line(line: dict, item: dict) -> tuple[list[str], dict]:
	reasons = []
	suggestion = {}
	if line.get("rate_spoken") and rate_deviation(line["rate"], item["rate"]) > RATE_TOLERANCE:
		reason = f"spoken rate ₹{line['rate']:g} is far from list rate ₹{item['rate']:g}"
		suggested_rate = suggest_rate(line["rate"], item["rate"])
		if suggested_rate is not None:
			suggestion["suggested_rate"] = suggested_rate
			reason += f"; did they say ₹{suggested_rate:g}?"
		reasons.append(reason)
	problem = qty_problem(line["qty"], item)
	if problem:
		suggested_qty = next(
			(
				candidate
				for candidate in QTY_HOMOPHONES.get(line["qty"], [])
				if not qty_problem(candidate, item)
			),
			None,
		)
		if suggested_qty is not None:
			suggestion["suggested_qty"] = suggested_qty
			problem += f"; did they say {suggested_qty:g}?"
		reasons.append(problem)
	return reasons, suggestion


def rate_deviation(rate: float, list_rate: float) -> float:
	return abs(flt(rate) - flt(list_rate)) / flt(list_rate) if flt(list_rate) else 0.0


def suggest_rate(rate: float, list_rate: float) -> float | None:
	candidates = list(RATE_HOMOPHONES.get(cint(rate), [])) if rate == cint(rate) else []
	if rate < 100:
		# A dropped "सौ" (एक सौ बीस heard as बीस); the least safe guess, so it only ever suggests.
		candidates += [rate + hundreds for hundreds in DROPPED_HUNDREDS]
	plausible = [
		candidate for candidate in candidates if rate_deviation(candidate, list_rate) <= RATE_TOLERANCE
	]
	return min(plausible, key=lambda candidate: rate_deviation(candidate, list_rate)) if plausible else None


def max_plausible_qty(item: dict) -> float:
	if item["uom"] == "Kg" and item["rate"] >= SPICE_RATE_PER_KG:
		return 1
	return MAX_QTY_BY_UOM.get(item["uom"], 25)


def qty_problem(qty: float, item: dict) -> str | None:
	if qty <= 0:
		return "qty is zero"
	if qty > max_plausible_qty(item):
		return (
			f"qty {qty:g} {item['uom']} is above the plausible {max_plausible_qty(item):g} "
			f"for an item at ₹{item['rate']:g}/{item['uom']}"
		)
	if qty < MIN_QTY_BY_UOM.get(item["uom"], 0):
		return f"qty {qty:g} {item['uom']} is below a plausible minimum"
	if item["uom"] in WHOLE_NUMBER_UOMS and abs(qty - round(qty)) > 0.001:
		return f"qty {qty:g} is not a whole number of {item['uom']}"
	return None
