<script setup>
import { ref, watch } from 'vue'
import { Dialog } from 'frappe-ui'
import { __ } from '@commera/admin'
import PaymentPanel from './PaymentPanel.vue'

defineProps({
	total: { type: Number, required: true },
	paymentModes: { type: Array, default: () => [] },
	formatMoney: { type: Function, required: true },
	save: { type: Function, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['new-sale', 'outdated-shift', 'reload'])

const result = ref(null)
const paying = ref(false)

watch(open, (isOpen) => {
	if (isOpen || !result.value) return
	result.value = null
	emit('new-sale')
})

function reload() {
	open.value = false
	emit('reload')
}
</script>

<template>
	<Dialog v-model:open="open" :title="result ? __('Paid') : __('Payment')" size="4xl" :dismissible="!paying">
		<PaymentPanel
			v-model:result="result"
			:total="total"
			:payment-modes="paymentModes"
			:format-money="formatMoney"
			:save="save"
			:active="open"
			@busy="paying = $event"
			@new-sale="open = false"
			@outdated-shift="emit('outdated-shift')"
			@reload="reload"
		/>
	</Dialog>
</template>
