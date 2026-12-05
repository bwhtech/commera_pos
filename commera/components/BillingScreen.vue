<script setup>
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Badge, BottomSheet, Button, toast as notify } from 'frappe-ui'
import { EmptyState, __, useMethodAction, useMethodRead, usePage, usePlugin } from '@commera/admin'
import { CATALOG_API, BILL_API, SHIFT_API } from '../shared/api'
import { lineKey, useBill } from '../shared/bill'
import { beep, cameraScanning, rememberUnit, useFlash } from '../shared/feedback'
import { createMoneyFormatter, errorText, itemCount } from '../shared/format'
import { useKeyReader } from '../shared/keys'
import { bump, useMediaQuery, usePhone } from '../shared/motion'
import { categoryOptions, displayUnitOf, rememberedUnitOf } from '../shared/product'
import { FILL_LABEL, HIT_AREA, KEYPAD_KEY, useControlSize } from '../shared/sizes'
import { useViewStack } from '../shared/views'
import BillPanel from './BillPanel.vue'
import CartPanel from './CartPanel.vue'
import CategoryTabs from './CategoryTabs.vue'
import CloseShiftDialog from './CloseShiftDialog.vue'
import CustomerPicker from './CustomerPicker.vue'
import EstimateView from './EstimateView.vue'
import HeldBillsSheet from './HeldBillsSheet.vue'
import OpenShiftDialog from './OpenShiftDialog.vue'
import PaymentDialog from './PaymentDialog.vue'
import PaymentPanel from './PaymentPanel.vue'
import PosMenuSheet from './PosMenuSheet.vue'
import PriceChange from './PriceChange.vue'
import ProductGrid from './ProductGrid.vue'
import QuantityPad from './QuantityPad.vue'
import SearchBar from './SearchBar.vue'
import UnitPicker from './UnitPicker.vue'

const BarcodeScanner = defineAsyncComponent(() => import('./BarcodeScanner.vue'))

const props = defineProps({ billName: { type: String, default: null } })

const PAGE_LENGTH = 40
const { navigate, toast } = usePlugin()
const controlSize = useControlSize()

const contextRequest = useMethodRead(`${CATALOG_API}get_pos_context`, { quiet: true })
const shiftRequest = useMethodRead(`${SHIFT_API}get_shift`, { quiet: true })
const heldRequest = useMethodRead(`${BILL_API}get_held_bills`, { quiet: true })
const discardRequest = useMethodAction(`${BILL_API}discard_bill`)
const barcodeRequest = useMethodRead(`${CATALOG_API}get_product_by_barcode`, { immediate: false, quiet: true })
const productLookup = useMethodRead(`${CATALOG_API}get_products`, { immediate: false })

const search = ref('')
const searchedText = ref(null)
const category = ref('all')
const pageLength = ref(PAGE_LENGTH)
const productsRequest = useMethodRead(`${CATALOG_API}get_products`, {
	params: () => productParams(search.value, pageLength.value),
	refetch: true,
	quiet: true,
	onSuccess: () => (searchedText.value = search.value.trim()),
})
watch([search, category], () => (pageLength.value = PAGE_LENGTH))

function productParams(text, length) {
	return {
		search: text,
		item_group: ['all', 'favorites'].includes(category.value) ? null : category.value,
		favorites: category.value === 'favorites' ? 1 : 0,
		start: 0,
		page_length: length,
	}
}

const {
	bill,
	saveState,
	loading: billLoading,
	localSubtotal,
	payableTotal,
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
	attachRoute,
	reset,
} = useBill()
const { flashedKey: flashedLine, flash: flashLine } = useFlash()
const { flashedKey: flashedItem, flash: flashItem } = useFlash()

const posContext = computed(() => contextRequest.data)
const formatMoney = computed(() => createMoneyFormatter(posContext.value?.currency, posContext.value?.number_format))
const products = computed(() => productsRequest.data?.products ?? [])
const contextFailed = computed(() => Boolean(contextRequest.error) && !posContext.value)
const shiftMissing = computed(() => shiftRequest.data === null && !shiftRequest.loading && !shiftRequest.error)
const shiftOutdated = computed(() => Boolean(shiftRequest.data?.is_outdated))
const paymentModes = computed(() => posContext.value?.payment_modes ?? [])
const allowRateChange = computed(() => Boolean(posContext.value?.allow_rate_change))
const emptyProductsTitle = computed(() => {
	if (search.value.trim()) return __('No products match “{0}”', [search.value.trim()])
	if (category.value === 'favorites') return __('No favorites yet')
	const group = posContext.value?.item_groups?.find((itemGroup) => itemGroup.name === category.value)
	return group ? __('No products in {0}', [group.label]) : __('No products yet')
})
const heldBills = computed(() => (heldRequest.data ?? []).filter((heldBill) => heldBill.name !== bill.name))
const billLoadFailed = ref(false)
const saveFailed = computed(() => ['error', 'conflict'].includes(saveState.value))
const holding = ref(false)
const estimating = ref(false)
const billBusy = computed(() => billLoading.value || holding.value || estimating.value)
const discardingName = ref(null)

const searchBar = ref(null)
const itemCountText = ref(null)
const heldOpen = ref(false)
const paymentOpen = ref(false)
const paymentResult = ref(null)
const paymentBusy = ref(false)
const openShiftOpen = ref(false)
const closeShiftOpen = ref(false)
const cartOpen = ref(false)
const menuOpen = ref(false)
const compact = useMediaQuery('(max-width: 1023.98px)')
const phone = usePhone()
const navigation = useViewStack()
let viewId = 0
let afterSheetClosed = null

const view = computed(() => navigation.current.value)
const viewOpen = computed(() => (compact.value ? cartOpen.value : true))
const isViewActive = (name) => viewOpen.value && view.value.name === name
const keepsRoute = computed(
	() =>
		holding.value ||
		estimating.value ||
		paymentOpen.value ||
		['payment', 'estimate'].includes(view.value.name)
)
const categories = computed(() =>
	categoryOptions(posContext.value?.item_groups ?? [], Boolean(posContext.value?.favorites_item_group))
)
const filteredCategory = computed(() =>
	category.value === 'all' ? '' : (categories.value.find((option) => option.value === category.value)?.label ?? '')
)
const canOpenCommera = computed(() => Boolean(posContext.value?.can_open_commera))
const customerLabel = computed(() =>
	bill.is_walk_in || !bill.customer ? __('Walk-in customer') : bill.customer_name
)
const removedLine = ref(null)
let removedTimer = null
const anyDialogOpen = computed(
	() =>
		paymentOpen.value ||
		openShiftOpen.value ||
		closeShiftOpen.value ||
		heldOpen.value ||
		menuOpen.value ||
		cartOpen.value ||
		(!compact.value && view.value.name !== 'cart')
)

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
			estimate: __('Estimate {0}', [current.billName]),
		}[current.name] ?? ''
	)
})

watch(viewLine, (line) => {
	if (!line && ['line', 'price'].includes(view.value.name)) navigation.reset()
})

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
	if (paymentResult.value) startNewSale()
	navigation.reset()
	const then = afterSheetClosed
	afterSheetClosed = null
	then?.()
}

function goBack() {
	if (view.value.name === 'payment' && paymentResult.value) return finishSale()
	navigation.back()
}

function addToBill(product, uom, qty = 1) {
	if (billBusy.value) return null
	const key = addProduct(product, uom, qty)
	flashLine(key)
	flashItem(product.item_code)
	bump(itemCountText.value)
	return key
}

function toggleScanning() {
	cameraScanning.value = !cameraScanning.value
}

function selectProduct(product) {
	if (product.uoms.length < 2) return addToBill(product, product.default_uom)
	const remembered = rememberedUnitOf(product)
	if (remembered) return addToBill(product, remembered.uom)
	showView({ name: 'unit', product }, { fromBrowsing: true })
}

function pickUnit(uom) {
	const product = view.value.product
	rememberUnit(product.item_code, uom)
	addToBill(product, uom)
	finishView()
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
			showView({ name: 'unit', product }, { fromBrowsing: true })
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

async function submitSearch(text) {
	if (!text) return
	const matches = await searchMatches(text)
	if (matches.length > 1) return document.activeElement?.blur()
	searchBar.value?.clear()
	await scan(text, matches[0])
}

// Enter can land before the debounced search has loaded, so look the text up instead of trusting the grid.
async function searchMatches(text) {
	if (text === searchedText.value && !productsRequest.loading) return products.value
	const response = await productLookup.submit(productParams(text, 2))
	return response?.products ?? []
}

async function withUnits(key) {
	const line = findLine(key)
	if (!line || line.uoms) return line
	const response = await productLookup.submit({ search: line.item_code, page_length: 20 })
	const product = response?.products?.find((candidate) => candidate.item_code === line.item_code)
	if (product) attachUnits(line.item_code, product)
	return findLine(key)
}

async function openLine(line) {
	await withUnits(line.key)
	showView({ name: 'line', key: line.key })
}

async function openPrice(line) {
	await withUnits(line.key)
	navigation.reset(makeView({ name: 'line', key: line.key }), makeView({ name: 'price', key: line.key }))
}

function holdProduct(product) {
	if (product.stock_qty <= 0) return
	const uom = displayUnitOf(product).uom
	const existing = findLine(lineKey(product.item_code, uom))
	if (existing) return showView({ name: 'line', key: existing.key }, { fromBrowsing: true })
	showView({ name: 'add', product, uom }, { fromBrowsing: true })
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
	finishView()
}

function removeFromView() {
	if (view.value.name === 'line') removeLine(view.value.key)
	finishView()
}

function applyPrice(rate) {
	setRate(view.value.key, rate)
	navigation.back()
}

function pickCustomer(customer) {
	setCustomer(customer)
	navigation.reset()
}

function removeFromCart(line) {
	removeLine(line.key)
}

function swipeRemove(line) {
	const index = bill.lines.findIndex((candidate) => candidate.key === line.key)
	const removed = { ...line }
	removeLine(line.key)
	if (cartOpen.value) {
		clearTimeout(removedTimer)
		removedLine.value = { line: removed, index }
		removedTimer = setTimeout(() => (removedLine.value = null), 5000)
		return
	}
	notify.success(__('{0} removed', [line.item_name]), {
		id: 'commera-pos-line-removed',
		action: { label: __('Undo'), onClick: () => restoreLine(removed, index) },
	})
}

function undoRemove() {
	if (!removedLine.value) return
	restoreLine(removedLine.value.line, removedLine.value.index)
	removedLine.value = null
}

function stepLine(line, delta) {
	setQty(line.key, line.qty + delta)
	flashLine(line.key)
}

async function hold() {
	holding.value = true
	const saved = await save()
	holding.value = false
	if (!saved) return
	toast.success(__('Bill {0} held', [bill.name]))
	heldRequest.reload()
	reset()
	if (props.billName) navigate('pos')
}

async function printEstimate() {
	if (!bill.lines.length || billBusy.value) return
	estimating.value = true
	const saved = await save()
	estimating.value = false
	if (!saved || !bill.name) return
	const estimate = makeView({ name: 'estimate', billName: bill.name })
	if (compact.value && cartOpen.value) return navigation.push(estimate)
	navigation.reset(estimate)
	if (compact.value) cartOpen.value = true
}

function openHeldBills() {
	closeSheet(async () => {
		heldOpen.value = true
		await heldRequest.reload()
	})
}

async function resumeBill(name) {
	if (!(await save())) return
	heldOpen.value = false
	navigate(`pos/${name}`)
}

async function discardBill(name) {
	discardingName.value = name
	try {
		await discardRequest.submit({ name })
		toast.success(__('Bill {0} discarded', [name]))
	} catch {
		// The request already toasts the server's message.
	}
	discardingName.value = null
	await heldRequest.reload()
}

async function pay() {
	if (!bill.lines.length || shiftOutdated.value || billLoading.value || view.value.name === 'payment') return
	if (!compact.value) {
		navigation.reset()
		paymentOpen.value = true
		return
	}
	paymentResult.value = null
	if (cartOpen.value) return navigation.push(makeView({ name: 'payment' }))
	navigation.reset(makeView({ name: 'payment' }))
	cartOpen.value = true
}

function finishSale() {
	if (compact.value) closeSheet()
	else startNewSale()
}

async function saveForPayment() {
	return (await save()) ? { name: bill.name, modified: bill.modified } : null
}

async function reloadBill() {
	if (!bill.name) return
	closeSheet()
	billLoadFailed.value = !(await load(bill.name))
}

function retryContext() {
	contextRequest.reload()
	shiftRequest.reload()
	heldRequest.reload()
	productsRequest.reload()
}

function openCommera() {
	navigate('/')
}

function startNewSale() {
	paymentResult.value = null
	heldRequest.reload()
	reset()
	if (props.billName) navigate('pos')
}

async function shiftClosed() {
	toast.success(__('Shift closed'))
	await shiftRequest.reload()
}

async function shiftOpened(shift) {
	toast.success(__('Shift {0} opened', [shift.name]))
	await shiftRequest.reload()
}

const cartProps = computed(() => ({
	bill,
	payableTotal: payableTotal.value,
	localSubtotal: localSubtotal.value,
	saveState: saveState.value,
	heldCount: heldBills.value.length,
	allowRateChange: allowRateChange.value,
	formatMoney: formatMoney.value,
	flashedLine: flashedLine.value,
	holding: holding.value,
	estimating: estimating.value,
	removedName: removedLine.value?.line.item_name ?? null,
}))
const cartEvents = {
	openLine,
	stepLine,
	changePrice: openPrice,
	removeLine: removeFromCart,
	swipeRemoveLine: swipeRemove,
	undoRemove,
	customer: () => showView({ name: 'customer' }),
	clearCustomer: () => setCustomer(null),
	hold,
	estimate: printEstimate,
	heldBills: openHeldBills,
	pay,
	retrySave: save,
	reload: reloadBill,
}

watch(
	() => bill.name,
	(name, previousName) => {
		if (!name || previousName || name === props.billName || keepsRoute.value) return
		navigate(`pos/${name}`)
	}
)
watch(
	() => view.value.name,
	(name, previousName) => {
		if (previousName !== 'estimate' || !bill.name || props.billName) return
		navigate(`pos/${bill.name}`)
	}
)
watch(compact, () => {
	cartOpen.value = false
	navigation.reset()
})

usePage().setActions(() =>
	shiftRequest.data && !phone.value
		? [{ label: __('Close shift'), icon: 'clock', onClick: () => (closeShiftOpen.value = true) }]
		: []
)

function readShortcut(event) {
	if (event.key === 'F4' && !anyDialogOpen.value) {
		event.preventDefault()
		searchBar.value?.focus()
	} else if (event.key === 'F9' && !anyDialogOpen.value && !shiftMissing.value) {
		event.preventDefault()
		pay()
	} else if (event.key === 'F8' && !anyDialogOpen.value && !shiftMissing.value) {
		event.preventDefault()
		printEstimate()
	} else if (event.key === 'Escape' && !compact.value && navigation.canGoBack.value && !paymentOpen.value) {
		goBack()
	}
}

useKeyReader({
	isActive: () => !anyDialogOpen.value && !shiftMissing.value && !billBusy.value,
	onScan: scan,
})
onMounted(async () => {
	window.addEventListener('keydown', readShortcut)
	const opened = await attachRoute(props.billName)
	if (!props.billName && bill.name) return navigate(`pos/${bill.name}`)
	billLoadFailed.value = !opened
})
onBeforeUnmount(() => {
	window.removeEventListener('keydown', readShortcut)
	clearTimeout(removedTimer)
})
</script>

<template>
	<div
		class="flex gap-4 max-lg:flex-col max-lg:gap-3 max-sm:h-dvh max-sm:min-h-0 max-sm:gap-0 max-sm:pb-[env(safe-area-inset-bottom,0px)] max-sm:pe-[env(safe-area-inset-right,0px)] max-sm:ps-[env(safe-area-inset-left,0px)] max-sm:pt-[env(safe-area-inset-top,0px)] sm:-mb-32 sm:h-[calc(100dvh-5.5rem)] sm:min-h-[32rem] sm:max-lg:pb-[env(safe-area-inset-bottom,0px)]"
	>
		<EmptyState
			v-if="contextFailed"
			class="m-auto"
			icon="lucide-store"
			:title="errorText(contextRequest.error) || __('The POS could not load')"
		>
			<Button size="lg" variant="solid" :label="__('Retry')" @click="retryContext" />
			<Button v-if="phone" :size="controlSize" :class="HIT_AREA" variant="ghost" :label="__('Back to Commera')" @click="openCommera" />
		</EmptyState>

		<EmptyState
			v-else-if="shiftMissing"
			class="m-auto"
			icon="lucide-lock"
			:title="__('Open a shift to start selling')"
		>
			<Button
				size="lg"
				variant="solid"
				:label="__('Open shift')"
				:disabled="!posContext"
				@click="openShiftOpen = true"
			/>
			<Button
				v-if="phone && canOpenCommera"
				:size="controlSize"
				:class="HIT_AREA"
				variant="ghost"
				:label="__('Back to Commera')"
				@click="openCommera"
			/>
		</EmptyState>

		<EmptyState
			v-else-if="billLoadFailed"
			class="m-auto"
			icon="lucide-file-x"
			:title="__('This bill could not be opened')"
		>
			<Button size="lg" variant="solid" :label="__('Start a new bill')" @click="navigate('pos')" />
			<Button
				v-if="phone && canOpenCommera"
				:size="controlSize"
				:class="HIT_AREA"
				variant="ghost"
				:label="__('Back to Commera')"
				@click="openCommera"
			/>
		</EmptyState>

		<template v-else>
			<div class="relative flex min-h-0 min-w-0 flex-1 flex-col">
				<div
					class="flex min-h-0 min-w-0 flex-1 flex-col gap-3 transition-opacity max-sm:gap-0"
					:class="billLoading ? 'opacity-60' : ''"
					:inert="billBusy"
					:aria-busy="billBusy"
				>
					<div
						v-if="shiftOutdated"
						class="flex items-center gap-3 rounded-6 bg-surface-amber-2 px-4 py-2 max-sm:mx-3 max-sm:mt-2"
						role="alert"
					>
						<span class="lucide-triangle-alert size-5 shrink-0 text-ink-amber-8" aria-hidden="true" />
						<span class="flex-1 text-base font-medium text-ink-amber-8">
							{{ __('This shift is from an earlier day') }}
						</span>
						<Button
							variant="subtle"
							:size="controlSize"
							:class="HIT_AREA"
							:label="__('Close shift')"
							@click="closeShiftOpen = true"
						/>
					</div>
					<SearchBar
						ref="searchBar"
						v-model="search"
						class="max-sm:px-3 max-sm:py-1.5"
						:scanning="cameraScanning"
						:scope="phone ? filteredCategory : ''"
						@submit="submitSearch"
						@camera="toggleScanning"
					>
						<Button
							v-if="phone"
							variant="subtle"
							:size="controlSize"
							:class="HIT_AREA"
							:aria-label="filteredCategory ? __('Menu, showing {0}', [filteredCategory]) : __('Menu')"
							@click="menuOpen = true"
						>
							<template #icon>
								<span class="lucide-menu size-5" aria-hidden="true" />
								<span
									v-if="filteredCategory"
									class="absolute end-1.5 top-1.5 size-2 rounded-full bg-surface-gray-9"
									aria-hidden="true"
								/>
							</template>
						</Button>
					</SearchBar>
					<BarcodeScanner
						v-if="cameraScanning"
						class="max-sm:mx-3 max-sm:mb-2"
						:scan="scan"
						:paused="anyDialogOpen"
						@close="toggleScanning"
					/>
					<CategoryTabs
						v-if="!phone"
						v-model="category"
						:item-groups="posContext?.item_groups ?? []"
						:has-favorites="Boolean(posContext?.favorites_item_group)"
						:loading="!posContext && contextRequest.loading"
					/>
					<ProductGrid
						:products="products"
						:total="productsRequest.data?.total ?? 0"
						:loading="productsRequest.loading"
						:failed="Boolean(productsRequest.error)"
						:format-money="formatMoney"
						:flashed-item="flashedItem"
						:empty-title="emptyProductsTitle"
						@select="selectProduct"
						@hold="holdProduct"
						@load-more="pageLength += PAGE_LENGTH"
						@retry="productsRequest.reload()"
					/>
				</div>
			</div>

			<div
				v-if="compact"
				class="flex shrink-0 items-center gap-2 border-t border-outline-gray-1 bg-surface-base px-3 py-2 sm:rounded-6 sm:border sm:p-2"
			>
				<Button
					:class="FILL_LABEL"
					variant="ghost"
					size="lg"
					class="h-auto min-h-11 min-w-0 flex-1 px-2"
					:aria-label="__('Open cart')"
					@click="cartOpen = true"
				>
					<span class="flex w-full items-center gap-3 text-left">
						<span class="flex min-w-0 flex-col">
							<span
								ref="itemCountText"
								class="origin-left truncate"
								:class="saveFailed ? 'text-ink-red-4' : 'text-ink-gray-9'"
							>
								{{ saveFailed ? __('Not saved') : itemCount(bill.lines.length) }}
							</span>
							<span class="truncate text-sm font-normal text-ink-gray-5">{{ customerLabel }}</span>
						</span>
						<span class="lucide-chevron-up ms-auto size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
					</span>
				</Button>
				<Button
					v-if="!bill.lines.length"
					variant="subtle"
					size="lg"
					:class="KEYPAD_KEY"
					icon-left="lucide-layers"
					:disabled="!heldBills.length || billLoading"
					@click="openHeldBills"
				>
					{{ __('Held bills') }}
					<template v-if="heldBills.length" #suffix>
						<Badge theme="gray" variant="subtle" :label="String(heldBills.length)" />
					</template>
				</Button>
				<Button
					v-else
					variant="solid"
					size="lg"
					:class="KEYPAD_KEY"
					:label="__('Pay {0}', [formatMoney(payableTotal)])"
					:disabled="billLoading"
					@click="pay"
				/>
			</div>
		</template>

		<component
			:is="compact ? BottomSheet : 'div'"
			v-if="compact || !(contextFailed || shiftMissing || billLoadFailed)"
			v-bind="
				compact
					? { open: cartOpen, 'onUpdate:open': (value) => (cartOpen = value), onAfterLeave: sheetClosed, dismissible: !paymentBusy }
					: { class: 'flex w-[22rem] shrink-0 flex-col xl:w-[26rem]' }
			"
		>
			<BillPanel
				:class="compact ? '' : 'flex-1'"
				:embedded="compact"
				:view-key="String(view.id ?? 'cart')"
				:title="viewTitle"
				:can-go-back="navigation.canGoBack.value"
				:direction="navigation.direction.value"
				:inert="billLoading"
				@back="goBack"
			>
				<CartPanel
					v-if="view.name === 'cart'"
					class="min-h-0 flex-1"
					embedded
					v-bind="cartProps"
					v-on="cartEvents"
				/>
				<EstimateView
					v-else-if="view.name === 'estimate'"
					class="p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
					:class="compact ? 'h-[calc(90dvh-5.5rem)]' : 'min-h-0 flex-1'"
					:bill-name="view.billName"
				/>
				<div v-else class="min-h-0 flex-1 overflow-y-auto overscroll-contain p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
					<CustomerPicker
						v-if="view.name === 'customer' || view.name === 'new-customer'"
						:mode="view.name === 'new-customer' ? 'create' : 'search'"
						:initial-text="view.text ?? ''"
						:walk-in="posContext?.walk_in_customer ?? ''"
						:walk-in-name="posContext?.walk_in_customer_name ?? ''"
						:selected="bill.is_walk_in ? null : bill.customer"
						@pick="pickCustomer"
						@create="(text) => showView({ name: 'new-customer', text })"
					/>
					<QuantityPad
						v-else-if="(view.name === 'line' || view.name === 'add') && viewLine"
						:line="viewLine"
						:units="viewUnits"
						:adding="view.name === 'add'"
						:allow-rate-change="allowRateChange"
						:format-money="formatMoney"
						:active="isViewActive(view.name)"
						@apply="applyQuantity"
						@remove="removeFromView"
						@change-unit="changeViewUnit"
						@change-price="showView({ name: 'price', key: view.key })"
					/>
					<PriceChange
						v-else-if="view.name === 'price' && viewLine"
						:line="viewLine"
						:format-money="formatMoney"
						@apply="applyPrice"
					/>
					<UnitPicker
						v-else-if="view.name === 'unit'"
						:units="view.product.uoms"
						:stock-uom="view.product.stock_uom"
						:format-money="formatMoney"
						@pick="pickUnit"
					/>
					<PaymentPanel
						v-else-if="view.name === 'payment'"
						v-model:result="paymentResult"
						phone
						:total="payableTotal"
						:payment-modes="paymentModes"
						:format-money="formatMoney"
						:save="saveForPayment"
						:active="isViewActive('payment')"
						@busy="paymentBusy = $event"
						@new-sale="finishSale"
						@outdated-shift="shiftRequest.reload()"
						@reload="reloadBill"
					/>
				</div>
			</BillPanel>
		</component>

		<PosMenuSheet
			v-if="phone"
			v-model:open="menuOpen"
			v-model:category="category"
			:categories="categories"
			:held-count="heldBills.length"
			:can-close-shift="Boolean(shiftRequest.data)"
			:can-open-commera="canOpenCommera"
			@held-bills="openHeldBills"
			@close-shift="closeShiftOpen = true"
			@open-commera="openCommera"
		/>
		<HeldBillsSheet
			v-model:open="heldOpen"
			:as-sheet="compact"
			:bills="heldBills"
			:loading="heldRequest.loading"
			:discarding="discardingName"
			:format-money="formatMoney"
			@resume="resumeBill"
			@discard="discardBill"
		/>
		<PaymentDialog
			v-if="!compact"
			v-model:open="paymentOpen"
			:total="payableTotal"
			:payment-modes="paymentModes"
			:format-money="formatMoney"
			:save="saveForPayment"
			@new-sale="startNewSale"
			@outdated-shift="shiftRequest.reload()"
			@reload="reloadBill"
		/>
		<OpenShiftDialog
			v-model:open="openShiftOpen"
			:payment-modes="paymentModes"
			:format-money="formatMoney"
			@opened="shiftOpened"
		/>
		<CloseShiftDialog
			v-model:open="closeShiftOpen"
			:payment-modes="paymentModes"
			:format-money="formatMoney"
			@closed="shiftClosed"
		/>
	</div>
</template>
