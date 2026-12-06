<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { BottomSheet } from 'frappe-ui'
import { __, useMethodRead, usePlugin } from '@commera/admin'
import { CATALOG_API } from '../shared/api'
import { leaveLayers, useBackHistory } from '../shared/backHistory'
import { useBill } from '../shared/bill'
import { useBillViews } from '../shared/billViews'
import { useCartActions } from '../shared/cartActions'
import { createMoneyFormatter, errorText, saveProblemText } from '../shared/format'
import { useHeldBills } from '../shared/heldBills'
import { useKeyReader } from '../shared/keys'
import { useCompact, useContainedOverscroll, usePhone } from '../shared/layout'
import { useProductSearch } from '../shared/productSearch'
import { useShift } from '../shared/shift'
import { useToastPlacement } from '../shared/toastPlacement'
import { useListPhoto } from '../shared/voiceOrder'
import BillPanel from './BillPanel.vue'
import BillViews from './BillViews.vue'
import BlockedState from './BlockedState.vue'
import CartBar from './CartBar.vue'
import CatalogPane from './CatalogPane.vue'
import CloseShiftDialog from './CloseShiftDialog.vue'
import HeldBillsSheet from './HeldBillsSheet.vue'
import OpenShiftDialog from './OpenShiftDialog.vue'
import PosMenuSheet from './PosMenuSheet.vue'

const props = defineProps({ billName: { type: String, default: null } })

const { navigate: navigateTo, toast } = usePlugin()
const contextRequest = useMethodRead(`${CATALOG_API}get_pos_context`, { quiet: true })

const posContext = computed(() => contextRequest.data)
const {
	bill,
	saveState,
	online,
	roundsTotal,
	checkReasons,
	rounding,
	loading: billLoading,
	localSubtotal,
	payableTotal,
	save,
	load,
	attachRoute,
	reset,
} = useBill()
const compact = useCompact()
const phone = usePhone()
const catalog = useProductSearch(posContext, phone)
const paymentResult = ref(null)
const views = useBillViews({ compact, findLine: useBill().findLine, paymentResult })
const { navigation, cartOpen, view } = views
const held = useHeldBills()
const { shiftRequest, openShiftOpen, closeShiftOpen, shiftMissing, shiftOutdated, shiftClosed, shiftOpened } =
	useShift(phone)

const catalogPane = ref(null)
const { photoPanelOpen, dismissListPhoto, picks: photoPicks } = useListPhoto()
const cartBar = ref(null)
const paymentBusy = ref(false)
const menuOpen = ref(false)
const billLoadFailed = ref(false)
const holding = ref(false)
const estimating = ref(false)
const billBusy = computed(() => billLoading.value || holding.value || estimating.value)

const cart = useCartActions({ views, catalog, isBusy: () => billBusy.value, onAdded: () => cartBar.value?.bump() })

const formatMoney = computed(() => createMoneyFormatter(posContext.value?.currency, posContext.value?.number_format))
const contextFailed = computed(() => Boolean(contextRequest.error) && !posContext.value)
const paymentModes = computed(() => posContext.value?.payment_modes ?? [])
const saveProblem = computed(() => saveProblemText(saveState.value, online.value))
const canOpenCommera = computed(() => Boolean(posContext.value?.can_open_commera))
const customerLabel = computed(() =>
	bill.is_walk_in || !bill.customer ? __('Walk-in customer') : bill.customer_name
)
const keepsRoute = computed(
	() => holding.value || estimating.value || ['payment', 'estimate'].includes(view.value.name)
)
const anyDialogOpen = computed(
	() =>
		openShiftOpen.value ||
		closeShiftOpen.value ||
		held.heldOpen.value ||
		menuOpen.value ||
		cartOpen.value ||
		(!compact.value && view.value.name !== 'cart')
)

const blocked = computed(() => {
	if (contextFailed.value) {
		return {
			state: {
				icon: 'lucide-store',
				title: errorText(contextRequest.error) || __('The POS could not load'),
				actionLabel: __('Retry'),
			},
			action: retryContext,
			canLeave: phone.value,
		}
	}
	if (shiftMissing.value) {
		return {
			state: {
				icon: 'lucide-lock',
				title: __('Open a shift to start selling'),
				actionLabel: __('Open shift'),
				actionDisabled: !posContext.value,
			},
			action: () => (openShiftOpen.value = true),
			canLeave: phone.value && canOpenCommera.value,
		}
	}
	if (!billLoadFailed.value) return null
	return {
		state: {
			icon: 'lucide-file-x',
			title: __('This bill could not be opened'),
			actionLabel: __('Start a new bill'),
		},
		action: () => navigate('pos'),
		canLeave: phone.value && canOpenCommera.value,
	}
})

function navigate(path) {
	leaveLayers()
	navigateTo(path)
}

function layerDepth() {
	const stack = navigation.stack.value
	const viewDepth = compact.value
		? cartOpen.value
			? stack.length - (stack[1]?.closeOnDone ? 1 : 0)
			: 0
		: stack.length - 1
	const sheets = [menuOpen, held.heldOpen, openShiftOpen, closeShiftOpen].filter((open) => open.value).length
	return viewDepth + sheets + (held.heldOpen.value && held.estimateName.value ? 1 : 0)
}

function closeTopLayer() {
	if (paymentBusy.value) return false
	if (held.heldOpen.value && held.estimateName.value) return (held.estimateName.value = null)
	for (const sheet of [menuOpen, held.heldOpen, openShiftOpen, closeShiftOpen]) {
		if (sheet.value) return (sheet.value = false)
	}
	const stack = navigation.stack.value
	if (compact.value && (stack.length === 1 || (stack.length === 2 && stack[1].closeOnDone))) {
		return views.closeSheet()
	}
	goBack()
}

useBackHistory({ depth: layerDepth, closeTop: closeTopLayer })
useToastPlacement()
useContainedOverscroll()

function sheetClosed() {
	if (paymentResult.value) startNewSale()
	views.sheetClosed()
}

function goBack() {
	if (paymentBusy.value) return
	if (view.value.name === 'payment' && paymentResult.value) return finishSale()
	navigation.back()
}

async function hold() {
	holding.value = true
	const saved = await save({ force: true })
	holding.value = false
	if (!saved) return
	toast.success(__('Bill {0} held', [bill.name]))
	held.heldRequest.reload()
	reset()
	if (props.billName) navigate('pos')
}

async function printEstimate() {
	if (!bill.lines.length || billBusy.value) return
	estimating.value = true
	const saved = await save()
	estimating.value = false
	if (!saved || !bill.name) return
	const estimate = views.makeView({ name: 'estimate', billName: bill.name })
	if (compact.value && cartOpen.value) return navigation.push(estimate)
	navigation.reset(estimate)
	if (compact.value) cartOpen.value = true
}

function openHeldBills() {
	views.closeSheet(held.showHeldBills)
}

async function pay() {
	if (!bill.lines.length || shiftOutdated.value || billLoading.value || view.value.name === 'payment') return
	paymentResult.value = null
	const payment = views.makeView({ name: 'payment' })
	if (!compact.value) return navigation.reset(payment)
	if (cartOpen.value) return navigation.push(payment)
	navigation.reset(payment)
	cartOpen.value = true
}

function finishSale() {
	if (compact.value) return views.closeSheet()
	startNewSale()
	navigation.reset()
}

async function saveForPayment() {
	return (await save()) ? { name: bill.name, modified: bill.modified } : null
}

async function reloadBill() {
	if (!bill.name) return
	views.closeSheet()
	billLoadFailed.value = !(await load(bill.name))
}

function retryContext() {
	contextRequest.reload()
	shiftRequest.reload()
	held.heldRequest.reload()
	catalog.reload()
}

function openCommera() {
	navigate('/')
}

async function clearCart() {
	if (saveState.value === 'saving') await save()
	if (!(await held.discardOpenBill())) return
	dismissListPhoto()
	photoPicks.value = []
	views.closeSheet()
	startNewSale()
	toast.success(__('Cart cleared'))
}

function startNewSale() {
	paymentResult.value = null
	held.heldRequest.reload()
	reset()
	if (props.billName) navigate('pos')
}

const cartProps = computed(() => ({
	bill,
	payableTotal: payableTotal.value,
	localSubtotal: localSubtotal.value,
	rounding: rounding.value,
	saveState: saveState.value,
	saveProblem: saveProblem.value,
	heldCount: held.heldBills.value.length,
	allowRateChange: Boolean(posContext.value?.allow_rate_change),
	formatMoney: formatMoney.value,
	flashedLine: cart.flashedLine.value,
	checkReasons,
	holding: holding.value,
	loading: billLoading.value,
	estimating: estimating.value,
	removedName: cart.removedLine.value?.line.item_name ?? null,
}))
const cartEvents = {
	openLine: cart.openLine,
	stepLine: cart.stepLine,
	changePrice: cart.openPrice,
	removeLine: cart.removeWithUndo,
	undoRemove: cart.undoRemove,
	customer: () => views.showView({ name: 'customer' }),
	hold,
	estimate: printEstimate,
	heldBills: openHeldBills,
	pay,
	retrySave: save,
	reload: reloadBill,
	clearCart,
	viewListPhoto: () => (compact.value ? views.showView({ name: 'list-photo' }) : (photoPanelOpen.value = true)),
	// both start inside the tap so Safari allows the mic; on a phone the cart sheet closes to show progress
	speak: () => {
		catalogPane.value?.speak()
		views.closeSheet()
	},
	photo: (file) => {
		catalogPane.value?.readPhoto(file)
		views.closeSheet()
	},
}

watch(posContext, (context) => context && (roundsTotal.value = Boolean(context.rounds_total)))
watch(closeShiftOpen, (isOpen) => isOpen && held.heldRequest.reload())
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

function readShortcut(event) {
	if (event.key === 'F4' && !anyDialogOpen.value) {
		event.preventDefault()
		catalogPane.value?.focus()
	} else if (event.key === 'F9' && !anyDialogOpen.value && !shiftMissing.value) {
		event.preventDefault()
		pay()
	} else if (event.key === 'F8' && !anyDialogOpen.value && !shiftMissing.value) {
		event.preventDefault()
		printEstimate()
	} else if (event.key === 'Escape' && !compact.value && navigation.canGoBack.value) {
		goBack()
	}
}

useKeyReader({
	isActive: () => !anyDialogOpen.value && !shiftMissing.value && !billBusy.value,
	onScan: cart.scan,
})
onMounted(async () => {
	window.addEventListener('keydown', readShortcut)
	const opened = await attachRoute(props.billName)
	if (!props.billName && bill.name) return navigate(`pos/${bill.name}`)
	billLoadFailed.value = !opened
})
onBeforeUnmount(() => window.removeEventListener('keydown', readShortcut))
</script>

<template>
	<div
		class="flex gap-4 max-lg:flex-col max-lg:gap-3 max-sm:h-dvh max-sm:min-h-0 max-sm:gap-0 max-sm:pb-[env(safe-area-inset-bottom,0px)] max-sm:pe-[env(safe-area-inset-right,0px)] max-sm:ps-[env(safe-area-inset-left,0px)] max-sm:pt-[env(safe-area-inset-top,0px)] sm:-mb-32 sm:h-[calc(100dvh-5.5rem)] sm:min-h-[32rem] sm:max-lg:pb-[env(safe-area-inset-bottom,0px)]"
	>
		<BlockedState
			v-if="blocked"
			v-bind="blocked.state"
			:can-leave="blocked.canLeave"
			@action="blocked.action"
			@leave="openCommera"
		/>
		<template v-else>
			<CatalogPane
				ref="catalogPane"
				:catalog="catalog"
				:pos-context="posContext"
				:context-loading="!posContext && contextRequest.loading"
				:phone="phone"
				:shift-outdated="shiftOutdated"
				:loading="billLoading"
				:busy="billBusy || (!compact && view.name === 'payment')"
				:scan-paused="anyDialogOpen"
				:scan="cart.scan"
				:add-voice-lines="cart.addVoiceLines"
				:flashed-item="cart.flashedItem.value"
				:format-money="formatMoney"
				@close-shift="closeShiftOpen = true"
				@menu="menuOpen = true"
				@submit="(text) => cart.submitSearch(text, () => catalogPane?.clear())"
				@select="cart.selectProduct"
				@hold="cart.holdProduct"
			/>
			<CartBar
				v-if="compact"
				ref="cartBar"
				:line-count="bill.lines.length"
				:customer-label="customerLabel"
				:save-problem="saveProblem"
				:check-count="Object.keys(checkReasons).length"
				:held-count="held.heldBills.value.length"
				:pay-label="__('Pay {0}', [formatMoney(payableTotal)])"
				:loading="billLoading"
				@open="cartOpen = true"
				@held-bills="openHeldBills"
				@pay="pay"
			/>
		</template>

		<component
			:is="compact ? BottomSheet : 'div'"
			v-if="compact || !blocked"
			v-bind="
				compact
					? { open: cartOpen, 'onUpdate:open': (value) => (cartOpen = value), onAfterLeave: sheetClosed, dismissible: !paymentBusy }
					: { class: 'flex w-[22rem] shrink-0 flex-col xl:w-[26rem]' }
			"
		>
			<BillPanel
				:class="compact ? '' : 'flex-1'"
				:embedded="compact"
				:full-height="view.name === 'customer'"
				:view-key="String(view.id ?? 'cart')"
				:title="views.viewTitle.value"
				:can-go-back="navigation.canGoBack.value"
				:direction="navigation.direction.value"
				:inert="billLoading"
				@back="goBack"
			>
				<BillViews
					v-model:payment-result="paymentResult"
					:view="view"
					:view-line="views.viewLine.value"
					:view-units="views.viewUnits.value"
					:active="views.viewOpen.value"
					:cart-props="cartProps"
					:cart-events="cartEvents"
					:pos-context="posContext"
					:bill="bill"
					:payable-total="payableTotal"
					:format-money="formatMoney"
					:save-for-payment="saveForPayment"
					@pick-customer="cart.pickCustomer"
					@create-customer="(text) => views.showView({ name: 'new-customer', text })"
					@apply-quantity="cart.applyQuantity"
					@remove="cart.removeFromView"
					@change-unit="cart.changeViewUnit"
					@change-price="views.showView({ name: 'price', key: view.key })"
					@apply-price="cart.applyPrice"
					@pick-unit="cart.pickUnit"
					@payment-busy="paymentBusy = $event"
					@new-sale="finishSale"
					@review-lines="navigation.reset()"
					@outdated-shift="shiftRequest.reload()"
					@reload="reloadBill"
				/>
			</BillPanel>
		</component>

		<PosMenuSheet
			v-if="phone"
			v-model:open="menuOpen"
			v-model:category="catalog.category.value"
			:categories="catalog.categories.value"
			:held-count="held.heldBills.value.length"
			:can-close-shift="Boolean(shiftRequest.data)"
			:can-open-commera="canOpenCommera"
			@held-bills="openHeldBills"
			@close-shift="closeShiftOpen = true"
			@open-commera="openCommera"
		/>
		<HeldBillsSheet
			v-model:open="held.heldOpen.value"
			:as-sheet="compact"
			:bills="held.heldBills.value"
			:loading="held.heldRequest.loading"
			v-model:estimate="held.estimateName.value"
			:discarding="held.discardingName.value"
			:discarding-all="held.discardingAll.value"
			:format-money="formatMoney"
			@resume="held.resumeBill"
			@discard="held.discardBill"
			@discard-all="held.discardAllBills"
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
			:unpaid-bills="held.heldBills.value.length + (bill.lines.length ? 1 : 0)"
			@closed="shiftClosed"
		/>
	</div>
</template>
