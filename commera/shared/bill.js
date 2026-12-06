import { computed, effectScope, reactive, ref } from 'vue'
import { useMethodAction, useMethodRead } from '@commera/admin'
import { BILL_API } from './api'
import { errorText, roundQty } from './format'

const SAVE_DELAY = 400
const RETRY_DELAYS = [2000, 4000, 8000, 15000, 30000]
const CONFLICT_PATTERN = /changed on another screen/i
let store = null

export function isConflict(message) {
	return CONFLICT_PATTERN.test(message || '')
}

export function lineKey(itemCode, uom) {
	return `${itemCode}::${uom}`
}

function newClientKey() {
	return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`
}

function emptyBill() {
	return {
		name: null,
		client_key: newClientKey(),
		customer: null,
		customer_name: '',
		is_walk_in: true,
		coupon_code: null,
		modified: null,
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

export function useBill() {
	store ??= effectScope(true).run(createBillStore)
	return store
}

function createBillStore() {
	const bill = reactive(emptyBill())
	const saveState = ref('saved')
	const loading = ref(false)
	const online = ref(navigator.onLine)
	const roundsTotal = ref(true)
	const checkReasons = reactive({})
	const voiceLines = reactive({})
	const voiceArrivals = reactive({})
	const saveRequest = useMethodAction(`${BILL_API}save_bill`, { quiet: true })
	const getRequest = useMethodRead(`${BILL_API}get_bill`, { immediate: false })
	let revision = 0
	let savedRevision = 0
	let generation = 0
	let saveTimer = null
	let savingPromise = null
	let routed = false
	let retryTimer = null
	let retryAttempt = 0

	window.addEventListener('online', () => {
		online.value = true
		retryAttempt = 0
		if (saveState.value === 'error') save()
	})
	window.addEventListener('offline', () => (online.value = false))

	const lineCount = computed(() => bill.lines.length)
	const localSubtotal = computed(() => bill.lines.reduce((sum, line) => sum + line.qty * line.rate, 0))
	const isDirty = computed(() => saveState.value !== 'saved')
	const billTotal = computed(() =>
		isDirty.value ? localSubtotal.value - bill.discount_amount + bill.tax_total : bill.grand_total
	)
	const payableTotal = computed(() => {
		if (!isDirty.value) return bill.rounded_total || bill.grand_total
		return roundsTotal.value ? Math.round(billTotal.value) : billTotal.value
	})
	const rounding = computed(() => Math.round((payableTotal.value - billTotal.value) * 100) / 100)

	function findLine(key) {
		return bill.lines.find((line) => line.key === key)
	}

	function flagForCheck(key, reason) {
		checkReasons[key] = reason
	}

	function markVoiceLine(key, source = 'voice', arrivalOrder = 0) {
		voiceLines[key] = source
		voiceArrivals[key] = arrivalOrder
	}

	function takeVoiceArrival(key) {
		const arrivalOrder = voiceArrivals[key]
		delete voiceArrivals[key]
		return arrivalOrder
	}

	function clearCheck(key) {
		delete checkReasons[key]
	}

	function clearLineMarks() {
		for (const key of Object.keys(checkReasons)) delete checkReasons[key]
		for (const key of Object.keys(voiceLines)) delete voiceLines[key]
		for (const key of Object.keys(voiceArrivals)) delete voiceArrivals[key]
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
		clearCheck(key)
		line.qty = roundQty(qty, line.must_be_whole_number)
		markChanged()
	}

	function removeLine(key) {
		clearCheck(key)
		bill.lines = bill.lines.filter((line) => line.key !== key)
		markChanged()
	}

	function moveLineToTop(key) {
		const line = findLine(key)
		if (!line || bill.lines[0] === line) return
		bill.lines = [line, ...bill.lines.filter((other) => other !== line)]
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
		clearCheck(key)
		line.override_rate = rate == null ? null : Number(rate)
		line.rate = line.override_rate ?? line.price_list_rate
		markChanged()
	}

	function setUnit(key, uom) {
		const line = findLine(key)
		const unit = line?.uoms?.find((option) => option.uom === uom)
		if (!unit || unit.uom === line.uom) return
		clearCheck(key)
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

	async function save({ force = false } = {}) {
		clearTimeout(saveTimer)
		while (savingPromise) await savingPromise
		if (revision === savedRevision && !(force && bill.name)) return true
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
		const sentGeneration = generation
		saveState.value = 'saving'
		try {
			const response = await saveRequest.submit({
				name: bill.name,
				client_key: bill.name ? null : bill.client_key,
				customer: bill.customer,
				coupon_code: bill.coupon_code,
				modified: bill.modified,
				lines: bill.lines.map((line) => ({
					item_code: line.item_code,
					uom: line.uom,
					qty: line.qty,
					rate: line.override_rate,
				})),
			})
			if (sentGeneration !== generation) return true
			const isCurrent = sentRevision === revision
			savedRevision = sentRevision
			adopt(response, isCurrent)
			saveState.value = isCurrent ? 'saved' : 'pending'
			stopRetry()
			return true
		} catch (error) {
			if (sentGeneration !== generation) return false
			saveState.value = isConflict(errorText(error)) ? 'conflict' : 'error'
			if (saveState.value === 'error') scheduleRetry()
			return false
		}
	}

	function scheduleRetry() {
		clearTimeout(retryTimer)
		const delay = RETRY_DELAYS[Math.min(retryAttempt, RETRY_DELAYS.length - 1)]
		retryAttempt += 1
		retryTimer = setTimeout(() => saveState.value === 'error' && save(), delay)
	}

	function stopRetry() {
		clearTimeout(retryTimer)
		retryAttempt = 0
	}

	function adopt(response, isCurrent) {
		if (!isCurrent) {
			bill.name = response.name
			bill.modified = response.modified
			return
		}
		const { lines, ...fields } = response
		Object.assign(bill, fields)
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
		loading.value = true
		clearTimeout(saveTimer)
		stopRetry()
		if (saveState.value === 'conflict') while (savingPromise) await savingPromise
		else await save()
		generation += 1
		const loadGeneration = generation
		let response = null
		try {
			response = await getRequest.submit({ name })
		} catch {
			response = null
		}
		if (loadGeneration !== generation) return false
		loading.value = false
		if (!response) {
			reset()
			return false
		}
		Object.assign(bill, emptyBill())
		clearLineMarks()
		adopt(response, true)
		revision = savedRevision = 0
		saveState.value = 'saved'
		routed = true
		return true
	}

	async function attachRoute(name) {
		if (!name) {
			if (routed) {
				await save()
				reset()
			}
			return true
		}
		if (bill.name === name && !routed) {
			routed = true
			return true
		}
		return load(name)
	}

	function reset() {
		clearTimeout(saveTimer)
		stopRetry()
		generation += 1
		Object.assign(bill, emptyBill())
		clearLineMarks()
		revision = savedRevision = 0
		saveState.value = 'saved'
		loading.value = false
		routed = false
	}

	function attachUnits(itemCode, product) {
		for (const line of bill.lines.filter((candidate) => candidate.item_code === itemCode)) {
			line.uoms = product.uoms
			line.must_be_whole_number = Boolean(unitOf(product, line.uom).must_be_whole_number)
		}
	}

	return {
		bill,
		saveState,
		loading,
		online,
		roundsTotal,
		checkReasons,
		voiceLines,
		voiceArrivals,
		markVoiceLine,
		takeVoiceArrival,
		rounding,
		lineCount,
		localSubtotal,
		payableTotal,
		isDirty,
		addProduct,
		moveLineToTop,
		flagForCheck,
		clearCheck,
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
		attachRoute,
		reset,
	}
}
