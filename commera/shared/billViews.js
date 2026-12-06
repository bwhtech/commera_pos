import { computed, ref, watch } from 'vue'
import { __ } from '@commera/admin'
import { useViewStack } from './views'

export function useBillViews({ compact, findLine, paymentResult }) {
	const navigation = useViewStack()
	const cartOpen = ref(false)
	let viewId = 0
	let afterSheetClosed = null

	const view = computed(() => navigation.current.value)
	const viewOpen = computed(() => (compact.value ? cartOpen.value : true))
	const viewLine = computed(() => {
		const current = view.value
		if (current.name === 'line' || current.name === 'price') {
			const line = findLine(current.key)
			return line ? { ...line, must_be_whole_number: Boolean(line.must_be_whole_number) } : null
		}
		if (current.name !== 'add') return null
		const unit = current.product.uoms.find((option) => option.uom === current.uom) ?? current.product.uoms[0]
		return {
			key: null,
			item_name: current.product.item_name,
			qty: 1,
			rate: unit.rate,
			uom: unit.uom,
			must_be_whole_number: Boolean(unit.must_be_whole_number),
		}
	})
	const viewUnits = computed(() => {
		const current = view.value
		if (current.name === 'add') return current.product.uoms
		return findLine(current.key)?.uoms ?? []
	})
	const viewTitle = computed(() => {
		const current = view.value
		return (
			{
				customer: __('Customer'),
				'new-customer': __('New customer'),
				line: viewLine.value?.item_name,
				add: current.product?.item_name,
				price: __('Change price'),
				unit: current.product?.item_name,
				payment: paymentResult.value ? __('Paid') : __('Payment'),
				estimate: __('Estimate'),
				'list-photo': __('List photo'),
			}[current.name] ?? ''
		)
	})

	watch(viewLine, (line) => {
		if (!line && ['line', 'price'].includes(view.value.name)) navigation.reset()
	})
	watch(compact, () => {
		cartOpen.value = false
		navigation.reset()
	})

	function isViewActive(name) {
		return viewOpen.value && view.value.name === name
	}

	function makeView(fields) {
		viewId += 1
		return { id: viewId, ...fields }
	}

	function showView(fields, { fromBrowsing = false } = {}) {
		const next = makeView({ ...fields, closeOnDone: fromBrowsing })
		if (fromBrowsing) {
			navigation.reset(next)
			if (compact.value) cartOpen.value = true
			return
		}
		navigation.push(next)
	}

	function finishView() {
		if (view.value.closeOnDone && compact.value) return closeSheet()
		if (view.value.closeOnDone) return navigation.reset()
		navigation.back()
	}

	function closeSheet(then = null) {
		if (!cartOpen.value) return then?.()
		afterSheetClosed = then
		cartOpen.value = false
	}

	function sheetClosed() {
		navigation.reset()
		const then = afterSheetClosed
		afterSheetClosed = null
		then?.()
	}

	return {
		navigation,
		cartOpen,
		view,
		viewOpen,
		viewLine,
		viewUnits,
		viewTitle,
		isViewActive,
		makeView,
		showView,
		finishView,
		closeSheet,
		sheetClosed,
	}
}
