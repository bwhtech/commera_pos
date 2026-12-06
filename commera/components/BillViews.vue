<script setup>
import CartPanel from './CartPanel.vue'
import CustomerPicker from './CustomerPicker.vue'
import EstimateView from './EstimateView.vue'
import ListPhotoView from './ListPhotoView.vue'
import PaymentPanel from './PaymentPanel.vue'
import PriceChange from './PriceChange.vue'
import QuantityPad from './QuantityPad.vue'
import UnitPicker from './UnitPicker.vue'

defineProps({
	view: { type: Object, required: true },
	viewLine: { type: Object, default: null },
	viewUnits: { type: Array, default: () => [] },
	active: { type: Boolean, default: false },
	cartProps: { type: Object, required: true },
	cartEvents: { type: Object, required: true },
	posContext: { type: Object, default: null },
	bill: { type: Object, required: true },
	payableTotal: { type: Number, default: 0 },
	formatMoney: { type: Function, required: true },
	saveForPayment: { type: Function, required: true },
})
const paymentResult = defineModel('paymentResult', { type: Object, default: null })
const emit = defineEmits([
	'review-lines',
	'pick-customer',
	'create-customer',
	'apply-quantity',
	'remove',
	'change-unit',
	'change-price',
	'apply-price',
	'pick-unit',
	'payment-busy',
	'new-sale',
	'outdated-shift',
	'reload',
])
</script>

<template>
	<CartPanel v-if="view.name === 'cart'" class="min-h-0 flex-1" embedded v-bind="cartProps" v-on="cartEvents" />
	<EstimateView
		v-else-if="view.name === 'estimate'"
		class="min-h-0 flex-1 p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
		:bill-name="view.billName"
	/>
	<ListPhotoView
		v-else-if="view.name === 'list-photo'"
		class="p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
	/>
	<PaymentPanel
		v-else-if="view.name === 'payment'"
		v-model:result="paymentResult"
		:total="payableTotal"
		:payment-modes="posContext?.payment_modes ?? []"
		:format-money="formatMoney"
		:save="saveForPayment"
		:active="active"
		:check-count="Object.keys(cartProps.checkReasons).length"
		@review="emit('review-lines')"
		@busy="emit('payment-busy', $event)"
		@new-sale="emit('new-sale')"
		@outdated-shift="emit('outdated-shift')"
		@reload="emit('reload')"
	/>
	<div v-else class="min-h-0 flex-1 overflow-y-auto overscroll-contain p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
		<CustomerPicker
			v-if="view.name === 'customer' || view.name === 'new-customer'"
			:mode="view.name === 'new-customer' ? 'create' : 'search'"
			:initial-text="view.text ?? ''"
			:walk-in="posContext?.walk_in_customer ?? ''"
			:walk-in-name="posContext?.walk_in_customer_name ?? ''"
			:selected="bill.is_walk_in ? null : bill.customer"
			@pick="emit('pick-customer', $event)"
			@create="emit('create-customer', $event)"
		/>
		<QuantityPad
			v-else-if="(view.name === 'line' || view.name === 'add') && viewLine"
			:line="viewLine"
			:units="viewUnits"
			:adding="view.name === 'add'"
			:check-reason="view.reason ?? ''"
			:allow-rate-change="Boolean(posContext?.allow_rate_change)"
			:format-money="formatMoney"
			:active="active"
			@apply="emit('apply-quantity', $event)"
			@remove="emit('remove')"
			@change-unit="emit('change-unit', $event)"
			@change-price="emit('change-price')"
		/>
		<PriceChange
			v-else-if="view.name === 'price' && viewLine"
			:line="viewLine"
			:format-money="formatMoney"
			:active="active"
			@apply="emit('apply-price', $event)"
		/>
		<UnitPicker
			v-else-if="view.name === 'unit'"
			:units="view.product.uoms"
			:stock-uom="view.product.stock_uom"
			:format-money="formatMoney"
			@pick="emit('pick-unit', $event)"
		/>
	</div>
</template>
