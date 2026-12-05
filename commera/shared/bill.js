import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import { useMethodAction, useMethodRead } from '@commera/admin'
import { roundQty } from './format'

const SAVE_DELAY = 400
const BILL_API = 'commera_pos.api.bill.'

export function lineKey(itemCode, uom) {
	return `${itemCode}::${uom}`
}

function emptyBill() {
	return {
		name: null,
		customer: null,
		customer_name: '',
		is_walk_in: true,
		coupon_code: null,
		lines: [],
		total_qty: 0,
		net_total: 0,
		discount_amount: 0,
		tax_total: 0,
		grand_total: 0,
		rounded_total: 0,
	}
}

function unitOf(product, uom) {
	return product.uoms.find((unit) => unit.uom === uom) ?? product.uoms[0]
}

// The server is the truth for rates and totals; the client keeps only what the server does not return.
export function useBill() {
	const bill = reactive(emptyBill())
	const saveState = ref('saved')
	const saveRequest = useMethodAction(`${BILL_API}save_bill`, { quiet: true })
	const getRequest = useMethodRead(`${BILL_API}get_bill`, { immediate: false })
	let revision = 0
	let savedRevision = 0
	let saveTimer = null
	let savingPromise = null

	const lineCount = computed(() => bill.lines.length)
	const localSubtotal = computed(() => bill.lines.reduce((sum, line) => sum + line.qty * line.rate, 0))
	const isDirty = computed(() => saveState.value !== 'saved')
	const payableTotal = computed(() =>
		isDirty.value
			? localSubtotal.value - bill.discount_amount + bill.tax_total
			: bill.rounded_total || bill.grand_total
	)

	function findLine(key) {
		return bill.lines.find((line) => line.key === key)
	}

	function addProduct(product, uom, qty = 1) {
		const unit = unitOf(product, uom)
		const key = lineKey(product.item_code, unit.uom)
		const existing = findLine(key)
		if (existing) {
			existing.qty = roundQty(existing.qty + qty, existing.must_be_whole_number)
		} else {
			bill.lines.unshift({
				key,
				item_code: product.item_code,
				item_name: product.item_name,
				image: product.image,
				uom: unit.uom,
				qty,
				rate: unit.rate,
				price_list_rate: unit.rate,
				override_rate: null,
				conversion_factor: unit.conversion_factor,
				stock_uom: product.stock_uom,
				must_be_whole_number: Boolean(unit.must_be_whole_number),
				uoms: product.uoms,
			})
		}
		markChanged()
		return key
	}

	function setQty(key, qty) {
		const line = findLine(key)
		if (!line) return
		if (qty <= 0) return removeLine(key)
		line.qty = roundQty(qty, line.must_be_whole_number)
		markChanged()
	}

	function removeLine(key) {
		bill.lines = bill.lines.filter((line) => line.key !== key)
		markChanged()
	}

	function restoreLine(line, index) {
		const existing = findLine(line.key)
		if (existing) existing.qty = roundQty(existing.qty + line.qty, existing.must_be_whole_number)
		else bill.lines.splice(Math.min(index, bill.lines.length), 0, line)
		markChanged()
	}

	function setRate(key, rate) {
		const line = findLine(key)
		if (!line) return
		line.override_rate = rate == null ? null : Number(rate)
		line.rate = line.override_rate ?? line.price_list_rate
		markChanged()
	}

	function setUnit(key, uom) {
		const line = findLine(key)
		const unit = line?.uoms?.find((option) => option.uom === uom)
		if (!unit || unit.uom === line.uom) return
		const targetKey = lineKey(line.item_code, unit.uom)
		const existing = findLine(targetKey)
		if (existing) {
			existing.qty = roundQty(existing.qty + line.qty, existing.must_be_whole_number)
			bill.lines = bill.lines.filter((other) => other.key !== key)
		} else {
			Object.assign(line, {
				key: targetKey,
				uom: unit.uom,
				rate: unit.rate,
				price_list_rate: unit.rate,
				override_rate: null,
				conversion_factor: unit.conversion_factor,
				must_be_whole_number: Boolean(unit.must_be_whole_number),
				qty: roundQty(line.qty, unit.must_be_whole_number) || 1,
			})
		}
		markChanged()
	}

	function setCustomer(customer) {
		bill.customer = customer?.name ?? null
		bill.customer_name = customer?.customer_name ?? ''
		bill.is_walk_in = !customer
		markChanged()
	}

	function markChanged() {
		revision += 1
		saveState.value = 'pending'
		clearTimeout(saveTimer)
		saveTimer = setTimeout(save, SAVE_DELAY)
	}

	async function save() {
		clearTimeout(saveTimer)
		while (savingPromise) await savingPromise
		if (revision === savedRevision) return true
		if (!bill.name && !bill.lines.length) {
			savedRevision = revision
			saveState.value = 'saved'
			return true
		}
		savingPromise = sendSave()
		try {
			return await savingPromise
		} finally {
			savingPromise = null
		}
	}

	async function sendSave() {
		const sentRevision = revision
		saveState.value = 'saving'
		try {
			const response = await saveRequest.submit({
				name: bill.name,
				customer: bill.customer,
				coupon_code: bill.coupon_code,
				lines: bill.lines.map((line) => ({
					item_code: line.item_code,
					uom: line.uom,
					qty: line.qty,
					rate: line.override_rate,
				})),
			})
			savedRevision = sentRevision
			adopt(response, sentRevision === revision)
			saveState.value = sentRevision === revision ? 'saved' : 'pending'
			return true
		} catch {
			saveState.value = 'error'
			return false
		}
	}

	function adopt(response, withLines) {
		const { lines, ...fields } = response
		Object.assign(bill, fields)
		if (!withLines) return
		bill.lines = lines.map((serverLine) => {
			const key = lineKey(serverLine.item_code, serverLine.uom)
			const local = findLine(key)
			const isOverride = Math.abs(serverLine.rate - serverLine.price_list_rate) > 0.0001
			return {
				...serverLine,
				key,
				override_rate: local ? local.override_rate : isOverride ? serverLine.rate : null,
				must_be_whole_number: local?.must_be_whole_number ?? false,
				uoms: local?.uoms ?? null,
			}
		})
	}

	async function load(name) {
		const response = await getRequest.submit({ name })
		if (!response) return false
		adopt(response, true)
		revision = savedRevision = 0
		saveState.value = 'saved'
		return true
	}

	function reset() {
		clearTimeout(saveTimer)
		Object.assign(bill, emptyBill())
		revision = savedRevision = 0
		saveState.value = 'saved'
	}

	onBeforeUnmount(() => {
		if (revision !== savedRevision) save()
	})

	function attachUnits(itemCode, product) {
		for (const line of bill.lines.filter((candidate) => candidate.item_code === itemCode)) {
			line.uoms = product.uoms
			line.must_be_whole_number = Boolean(unitOf(product, line.uom).must_be_whole_number)
		}
	}

	return {
		bill,
		saveState,
		loading: computed(() => getRequest.loading),
		loadError: computed(() => getRequest.error),
		lineCount,
		localSubtotal,
		payableTotal,
		isDirty,
		addProduct,
		setQty,
		removeLine,
		restoreLine,
		setRate,
		setUnit,
		setCustomer,
		attachUnits,
		findLine,
		save,
		load,
		reset,
	}
}
