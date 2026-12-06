import { onBeforeUnmount, ref } from 'vue'
import { toast as notify } from 'frappe-ui'
import { __, useMethodRead, usePlugin } from '@commera/admin'
import { CATALOG_API } from './api'
import { lineKey, useBill } from './bill'
import { beep, rememberUnit, useFlash } from './feedback'
import { errorText, roundQty } from './format'
import { displayUnitOf, rememberedUnitOf } from './product'
import { usePickLearning } from './voiceOrder'

const UNDO_MS = 10000

export function useCartActions({ views, catalog, isBusy, onAdded }) {
	const { toast } = usePlugin()
	const {
		bill,
		addProduct,
		flagForCheck,
		markVoiceLine,
		moveLineToTop,
		checkReasons,
		setQty,
		removeLine,
		restoreLine,
		setRate,
		setUnit,
		setCustomer,
		attachUnits,
		findLine,
		save,
	} = useBill()
	const barcodeRequest = useMethodRead(`${CATALOG_API}get_product_by_barcode`, { immediate: false, quiet: true })
	const { flashedKey: flashedLine, flash: flashLine } = useFlash()
	const { flashedKey: flashedItem, flash: flashItem } = useFlash()
	const { navigation, view } = views
	const pickLearning = usePickLearning()
	const removedLine = ref(null)
	let removedTimer = null
	onBeforeUnmount(() => clearTimeout(removedTimer))

	function addToBill(product, uom, qty = 1, { spoken = false } = {}) {
		if (isBusy()) return null
		dropUndo()
		const key = addProduct(product, uom, qty)
		if (!spoken) pickLearning.learn(product.item_code)
		flashLine(key)
		flashItem(product.item_code)
		onAdded()
		return key
	}

	function selectProduct(product) {
		pickLearning.arm(product.item_code, catalog.search.value)
		if (product.uoms.length < 2) return addToBill(product, product.default_uom)
		const remembered = rememberedUnitOf(product)
		if (remembered) return addToBill(product, remembered.uom)
		views.showView({ name: 'unit', product }, { fromBrowsing: true })
	}

	function pickUnit(uom) {
		const product = view.value.product
		rememberUnit(product.item_code, uom)
		const unit = product.uoms.find((option) => option.uom === uom)
		if (unit && !unit.must_be_whole_number) {
			return navigation.replace(views.makeView({ name: 'add', product, uom, closeOnDone: view.value.closeOnDone }))
		}
		addToBill(product, uom)
		views.finishView()
	}

	async function scan(barcode, fallbackProduct = null) {
		try {
			const product = await barcodeRequest.submit({ barcode })
			if (!product) throw barcodeRequest.error
			if (product.stock_qty <= 0) {
				beep('error')
				toast.error(__('{0} is out of stock', [product.item_name]))
				return null
			}
			const uom = product.scanned_uom || rememberedUnitOf(product)?.uom
			if (!uom && product.uoms.length > 1) {
				beep('success')
				views.showView({ name: 'unit', product }, { fromBrowsing: true })
				return null
			}
			if (!addToBill(product, uom || product.default_uom)) return null
			beep('success')
			return product
		} catch (error) {
			if (fallbackProduct) return selectProduct(fallbackProduct)
			beep('error')
			toast.error(errorText(error) || __('No item for barcode {0}', [barcode]))
		}
	}

	async function addVoiceLines(lines, source = 'voice') {
		const found = []
		for (const line of lines) {
			found.push({ line, product: line.item_code ? await catalog.findProduct(line.item_code) : null })
		}
		const unmatched = found
			.filter(({ product }) => !product)
			.map(({ line }) => {
				const suggestions = line.item_code ? [{ item_code: line.item_code, item_name: line.item_name }] : []
				return { ...line, suggestions: line.suggestions?.length ? line.suggestions : suggestions }
			})
		const matched = found.filter(({ product }) => product)
		// each new line goes on top of the cart, so adding the batch bottom-up leaves it in the order it was written
		for (const [arrivalOrder, { line, product }] of [...matched.entries()].reverse()) {
			const unit = product.uoms.find((option) => option.uom === line.uom)
			const uom = unit?.uom ?? product.default_uom
			const spokenQty = Number(line.qty) || 1
			const qty = roundQty(spokenQty, Boolean(unit?.must_be_whole_number)) || 1
			const key = addToBill(product, uom, qty, { spoken: true })
			if (!key) {
				unmatched.push(line)
				continue
			}
			// a line merged into one already in the cart stays where it was; bring it to its written position
			moveLineToTop(key)
			markVoiceLine(key, line.resolved_by === 'ai' ? 'ai' : source, arrivalOrder)
			if (line.amber) flagForCheck(key, line.reasons?.[0] || __('Check this line'))
			else if (line.uom && !unit) flagForCheck(key, __('Unit {0} not found', [line.uom]))
			else if (qty !== spokenQty) flagForCheck(key, __('Quantity rounded to {0}', [qty]))
		}
		// The first save gives a new bill its own route and remounts the screen; finish that before the cashier taps a chip.
		if (unmatched.length < lines.length) await save()
		return unmatched
	}

	async function submitSearch(text, clearSearch) {
		if (!text) return
		const matches = await catalog.searchMatches(text)
		if (matches.length > 1) return document.activeElement?.blur()
		pickLearning.arm(matches[0]?.item_code, text)
		clearSearch()
		await scan(text, matches[0])
	}

	async function withUnits(key) {
		const line = findLine(key)
		if (!line || line.uoms) return line
		const product = await catalog.findProduct(line.item_code)
		if (product) attachUnits(line.item_code, product)
		return findLine(key)
	}

	async function openLine(line) {
		const reason = checkReasons[line.key] ?? ''
		await withUnits(line.key)
		views.showView({ name: 'line', key: line.key, reason })
	}

	async function openPrice(line) {
		await withUnits(line.key)
		navigation.reset(
			views.makeView({ name: 'line', key: line.key }),
			views.makeView({ name: 'price', key: line.key })
		)
	}

	function holdProduct(product) {
		if (product.stock_qty <= 0) return
		pickLearning.arm(product.item_code, catalog.search.value)
		const uom = displayUnitOf(product).uom
		const existing = findLine(lineKey(product.item_code, uom))
		if (existing) return views.showView({ name: 'line', key: existing.key }, { fromBrowsing: true })
		views.showView({ name: 'add', product, uom }, { fromBrowsing: true })
	}

	function changeViewUnit(uom) {
		const current = view.value
		if (current.name === 'add') return navigation.replace({ ...current, uom })
		const line = findLine(current.key)
		if (!line) return
		rememberUnit(line.item_code, uom)
		setUnit(line.key, uom)
		const key = lineKey(line.item_code, uom)
		flashLine(key)
		navigation.replace({ ...current, key })
	}

	function applyQuantity(qty) {
		const current = view.value
		if (current.name === 'add') {
			if (current.product.uoms.length > 1) rememberUnit(current.product.item_code, current.uom)
			addToBill(current.product, current.uom, qty)
		} else {
			setQty(current.key, qty)
		}
		views.finishView()
	}

	function removeFromView() {
		const line = view.value.name === 'line' ? findLine(view.value.key) : null
		views.finishView()
		if (line) removeWithUndo(line)
	}

	function applyPrice(rate) {
		setRate(view.value.key, rate)
		navigation.back()
	}

	function pickCustomer(customer) {
		const previous = bill.is_walk_in ? null : { name: bill.customer, customer_name: bill.customer_name }
		setCustomer(customer)
		navigation.reset()
		if (!previous || customer) return
		notify.success(__('{0} removed from the bill', [previous.customer_name]), {
			id: 'commera-pos-customer-cleared',
			duration: UNDO_MS,
			action: { label: __('Undo'), onClick: () => setCustomer(previous) },
		})
	}

	function removeWithUndo(line) {
		const index = bill.lines.findIndex((candidate) => candidate.key === line.key)
		const removed = { ...line }
		removeLine(line.key)
		if (views.cartOpen.value) {
			clearTimeout(removedTimer)
			removedLine.value = { line: removed, index }
			removedTimer = setTimeout(dropUndo, UNDO_MS)
			return
		}
		notify.success(__('{0} removed', [line.item_name]), {
			id: 'commera-pos-line-removed',
			duration: UNDO_MS,
			action: { label: __('Undo'), onClick: () => restoreLine(removed, index) },
		})
	}

	function dropUndo() {
		clearTimeout(removedTimer)
		removedLine.value = null
	}

	function undoRemove() {
		if (!removedLine.value) return
		restoreLine(removedLine.value.line, removedLine.value.index)
		removedLine.value = null
	}

	function stepLine(line, delta) {
		if (line.qty + delta <= 0) return removeWithUndo(line)
		setQty(line.key, line.qty + delta)
		flashLine(line.key)
	}

	return {
		flashedLine,
		flashedItem,
		removedLine,
		selectProduct,
		pickUnit,
		scan,
		addVoiceLines,
		submitSearch,
		openLine,
		openPrice,
		holdProduct,
		changeViewUnit,
		applyQuantity,
		removeFromView,
		applyPrice,
		pickCustomer,
		removeWithUndo,
		undoRemove,
		stepLine,
	}
}
