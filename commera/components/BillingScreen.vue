<script setup>
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { BottomSheet, Button, toast as notify } from 'frappe-ui'
import { EmptyState, __, useMethodAction, useMethodRead, usePage, usePlugin } from '@commera/admin'
import { CATALOG_API, BILL_API, SHIFT_API } from '../shared/api'
import { lineKey, useBill } from '../shared/bill'
import { beep, getRememberedUnit, rememberUnit, useFlash } from '../shared/feedback'
import { createMoneyFormatter, errorText, itemCount } from '../shared/format'
import { useKeyReader } from '../shared/keys'
import { bump, useMediaQuery } from '../shared/motion'
import { PAY, TAP_HEIGHT } from '../shared/sizes'
import CartPanel from './CartPanel.vue'
import CategoryTabs from './CategoryTabs.vue'
import CloseShiftDialog from './CloseShiftDialog.vue'
import CustomerPicker from './CustomerPicker.vue'
import HeldBillsSheet from './HeldBillsSheet.vue'
import OpenShiftDialog from './OpenShiftDialog.vue'
import PaymentDialog from './PaymentDialog.vue'
import PriceChangeDialog from './PriceChangeDialog.vue'
import ProductGrid from './ProductGrid.vue'
import QuantityPad from './QuantityPad.vue'
import SearchBar from './SearchBar.vue'
import UnitPicker from './UnitPicker.vue'

const BarcodeScanner = defineAsyncComponent(() => import('./BarcodeScanner.vue'))

const props = defineProps({ billName: { type: String, default: null } })

const PAGE_LENGTH = 40
const { navigate, toast } = usePlugin()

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
	params: () => ({
		search: search.value,
		item_group: ['all', 'favorites'].includes(category.value) ? null : category.value,
		favorites: category.value === 'favorites' ? 1 : 0,
		start: 0,
		page_length: pageLength.value,
	}),
	refetch: true,
	quiet: true,
	onSuccess: () => (searchedText.value = search.value.trim()),
})
watch([search, category], () => (pageLength.value = PAGE_LENGTH))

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
const openingPayment = ref(false)
const billBusy = computed(() => billLoading.value || holding.value)
const keepsRoute = computed(() => holding.value || openingPayment.value || paymentOpen.value)
const discardingName = ref(null)

const searchBar = ref(null)
const unitPicker = ref({ open: false, product: null, lineKey: null })
const quantityPad = ref({ open: false, lineKey: null, product: null })
const quantityLine = computed(() => {
	const product = quantityPad.value.product
	if (!product) return findLine(quantityPad.value.lineKey) ?? null
	const unit = product.uoms.find((option) => option.uom === product.default_uom) ?? product.uoms[0]
	return {
		key: null,
		item_name: product.item_name,
		qty: 1,
		rate: unit.rate,
		uom: unit.uom,
		must_be_whole_number: Boolean(unit.must_be_whole_number),
	}
})
const priceDialog = ref({ open: false, lineKey: null })
const customerOpen = ref(false)
const heldOpen = ref(false)
const cameraOpen = ref(false)
const paymentOpen = ref(false)
const openShiftOpen = ref(false)
const cartOpen = ref(false)
const compact = useMediaQuery('(max-width: 1023.98px)')
const countBadge = ref(null)
let barStartY = null
const removedLine = ref(null)
let removedTimer = null
const closeShiftOpen = ref(false)
const anyDialogOpen = computed(
	() =>
		paymentOpen.value ||
		openShiftOpen.value ||
		closeShiftOpen.value ||
		unitPicker.value.open ||
		quantityPad.value.open ||
		priceDialog.value.open ||
		customerOpen.value ||
		heldOpen.value ||
		cartOpen.value ||
		cameraOpen.value
)
const unitPickerUnits = computed(() =>
	unitPicker.value.product ? unitPicker.value.product.uoms : (findLine(unitPicker.value.lineKey)?.uoms ?? [])
)
const unitPickerSelected = computed(() =>
	unitPicker.value.product
		? getRememberedUnit(unitPicker.value.product.item_code)
		: findLine(unitPicker.value.lineKey)?.uom
)

function addToBill(product, uom, qty = 1) {
	if (billBusy.value) return
	const key = addProduct(product, uom, qty)
	flashLine(key)
	flashItem(product.item_code)
	bump(countBadge.value)
}

function startBarSwipe(event) {
	barStartY = event.clientY
}

function endBarSwipe(event) {
	if (barStartY !== null && barStartY - event.clientY > 24) cartOpen.value = true
	barStartY = null
}

function selectProduct(product) {
	if (product.uoms.length > 1) {
		unitPicker.value = { open: true, product, lineKey: null }
		return
	}
	addToBill(product, product.default_uom)
}

function pickUnit(uom) {
	const { product, lineKey: key } = unitPicker.value
	if (product) {
		rememberUnit(product.item_code, uom)
		return addToBill(product, uom)
	}
	const line = findLine(key)
	setUnit(key, uom)
	flashLine(lineKey(line.item_code, uom))
}

async function scan(barcode, fallbackProduct = null) {
	try {
		const product = await barcodeRequest.submit({ barcode })
		if (!product) throw barcodeRequest.error
		if (product.stock_qty <= 0) {
			beep('error')
			toast.error(__('{0} is out of stock', [product.item_name]))
			return
		}
		addToBill(product, product.scanned_uom || product.default_uom)
		beep('success')
	} catch (error) {
		if (fallbackProduct) return selectProduct(fallbackProduct)
		beep('error')
		toast.error(errorText(error) || __('No item for barcode {0}', [barcode]))
	}
}

async function submitSearch(text) {
	if (!text) return
	const onlyProduct = text === searchedText.value && products.value.length === 1 ? products.value[0] : null
	searchBar.value?.clear()
	await scan(text, onlyProduct)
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
	quantityPad.value = { open: true, lineKey: line.key, product: null }
}

async function changeUnit(line) {
	quantityPad.value.open = false
	const withUnitList = await withUnits(line.key)
	if (!withUnitList?.uoms || withUnitList.uoms.length < 2) {
		toast.info(__('{0} is sold in one unit only', [line.item_name]))
		return
	}
	unitPicker.value = { open: true, product: null, lineKey: line.key }
}

function changePrice(line) {
	quantityPad.value.open = false
	priceDialog.value = { open: true, lineKey: line.key }
}

function removeFromBill(line) {
	quantityPad.value.open = false
	removeLine(line.key)
}

function holdProduct(product) {
	if (product.stock_qty <= 0) return
	quantityPad.value = { open: true, lineKey: null, product }
}

function applyQuantity(line, qty) {
	const product = quantityPad.value.product
	if (product) return addToBill(product, line.uom, qty)
	setQty(line.key, qty)
}

function removeFromPad(line) {
	if (quantityPad.value.product) {
		quantityPad.value.open = false
		return
	}
	removeFromBill(line)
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

async function openHeldBills() {
	cartOpen.value = false
	heldOpen.value = true
	await heldRequest.reload()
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
	if (!bill.lines.length || shiftOutdated.value || billLoading.value) return
	cartOpen.value = false
	openingPayment.value = true
	const saved = await save()
	openingPayment.value = false
	if (saved) paymentOpen.value = true
}

async function saveForPayment() {
	return (await save()) ? { name: bill.name, modified: bill.modified } : null
}

async function reloadBill() {
	if (!bill.name) return
	billLoadFailed.value = !(await load(bill.name))
}

function retryContext() {
	contextRequest.reload()
	shiftRequest.reload()
	heldRequest.reload()
	productsRequest.reload()
}

function startNewSale() {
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
	removedName: removedLine.value?.line.item_name ?? null,
}))
const cartEvents = {
	openLine,
	stepLine,
	changeUnit,
	changePrice,
	removeLine: removeFromBill,
	swipeRemoveLine: swipeRemove,
	undoRemove,
	customer: () => (customerOpen.value = true),
	clearCustomer: () => setCustomer(null),
	hold,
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

usePage().setActions(() =>
	shiftRequest.data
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
		class="-mb-32 flex h-[calc(100dvh-5.5rem)] min-h-[32rem] gap-4 max-lg:flex-col max-lg:gap-3 max-sm:h-[calc(100dvh-8rem-env(safe-area-inset-bottom,0px))] max-sm:min-h-0 sm:max-lg:pb-[env(safe-area-inset-bottom,0px)]"
	>
		<EmptyState
			v-if="contextFailed"
			class="m-auto"
			icon="lucide-store"
			:title="errorText(contextRequest.error) || __('The POS could not load')"
		>
			<Button size="lg" variant="solid" :label="__('Retry')" @click="retryContext" />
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
		</EmptyState>

		<EmptyState
			v-else-if="billLoadFailed"
			class="m-auto"
			icon="lucide-file-x"
			:title="__('This bill could not be opened')"
		>
			<Button size="lg" variant="solid" :label="__('Start a new bill')" @click="navigate('pos')" />
		</EmptyState>

		<template v-else>
			<div
				class="flex min-h-0 min-w-0 flex-1 flex-col gap-3 transition-opacity"
				:class="billLoading ? 'opacity-60' : ''"
				:inert="billBusy"
				:aria-busy="billBusy"
			>
				<div
					v-if="shiftOutdated"
					class="flex items-center gap-3 rounded-6 bg-surface-amber-2 px-4 py-2"
					role="alert"
				>
					<span class="lucide-triangle-alert size-5 shrink-0 text-ink-amber-8" aria-hidden="true" />
					<span class="flex-1 text-base font-medium text-ink-amber-8">
						{{ __('This shift is from an earlier day') }}
					</span>
					<Button :class="TAP_HEIGHT" :label="__('Close shift')" @click="closeShiftOpen = true" />
				</div>
				<SearchBar ref="searchBar" v-model="search" @submit="submitSearch" @camera="cameraOpen = true" />
				<CategoryTabs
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

			<CartPanel
				v-if="!compact"
				class="w-[24rem] shrink-0 xl:w-[26rem]"
				:inert="billLoading"
				v-bind="cartProps"
				v-on="cartEvents"
			/>
			<div
				v-else
				class="flex shrink-0 touch-none items-center gap-2 rounded-6 border border-outline-gray-2 bg-surface-base p-2"
				@pointerdown="startBarSwipe"
				@pointerup="endBarSwipe"
			>
				<button
					type="button"
					class="flex min-h-11 min-w-0 flex-1 select-none items-center gap-3 rounded-4 px-2 text-left touch-manipulation [-webkit-tap-highlight-color:transparent] active:bg-surface-gray-2"
					:aria-label="__('Open cart')"
					@click="cartOpen = true"
				>
					<span
						ref="countBadge"
						class="flex size-8 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-base font-semibold tabular-nums text-ink-gray-9"
					>
						{{ bill.lines.length }}
					</span>
					<span class="flex min-w-0 flex-col">
						<span
							class="truncate text-sm"
							:class="saveFailed ? 'text-ink-red-4' : 'text-ink-gray-5'"
						>
							{{ saveFailed ? __('Not saved') : itemCount(bill.lines.length) }}
						</span>
						<span class="whitespace-nowrap text-lg font-semibold tabular-nums text-ink-gray-9">
							{{ formatMoney(payableTotal) }}
						</span>
					</span>
					<span class="lucide-chevron-up ms-auto size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
				</button>
				<Button
					size="lg"
					variant="solid"
					class="px-6 text-lg"
					:class="PAY"
					:label="__('Pay')"
					:disabled="!bill.lines.length || billLoading"
					@click="pay"
				/>
			</div>
		</template>

		<BottomSheet v-if="compact" v-model:open="cartOpen">
			<CartPanel embedded class="h-[78dvh]" :inert="billLoading" v-bind="cartProps" v-on="cartEvents" />
		</BottomSheet>
		<UnitPicker
			v-model:open="unitPicker.open"
			:title="unitPicker.product?.item_name ?? findLine(unitPicker.lineKey)?.item_name"
			:units="unitPickerUnits"
			:selected="unitPickerSelected"
			:format-money="formatMoney"
			@pick="pickUnit"
		/>
		<QuantityPad
			v-model:open="quantityPad.open"
			:line="quantityLine"
			:adding="Boolean(quantityPad.product)"
			:allow-rate-change="allowRateChange"
			:format-money="formatMoney"
			@apply="applyQuantity"
			@remove="removeFromPad"
			@change-unit="changeUnit"
			@change-price="changePrice"
		/>
		<PriceChangeDialog
			v-model:open="priceDialog.open"
			:line="findLine(priceDialog.lineKey) ?? null"
			:format-money="formatMoney"
			@apply="(line, rate) => setRate(line.key, rate)"
		/>
		<CustomerPicker
			v-model:open="customerOpen"
			:walk-in-name="posContext?.walk_in_customer_name ?? ''"
			:selected="bill.is_walk_in ? null : bill.customer"
			@pick="setCustomer"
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
		<BarcodeScanner v-if="cameraOpen" v-model:open="cameraOpen" @scan="scan" />
	</div>
</template>
