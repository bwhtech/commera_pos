<script>
export const plugin = { label: 'Point of Sale', condition: 'commera_pos.conditions.is_pos_order' }
</script>

<script setup>
import { computed, watch } from 'vue'
import { __, money, useCard, useMethodRead, usePlugin } from '@commera/admin'
import DetailRow from '../../../components/DetailRow.vue'

const { record } = usePlugin()
const card = useCard()

const saleRequest = useMethodRead('commera_pos.api.order.get_pos_sale', {
	params: () => ({ sales_order: record.value.name }),
	quiet: true,
})

const sale = computed(() => saleRequest.data)
const details = computed(() =>
	sale.value
		? [
				{ label: __('Cashier'), value: sale.value.cashier_name || sale.value.cashier },
				{ label: __('Counter'), value: sale.value.pos_profile },
				{ label: __('Shift'), value: sale.value.shift || __('Unknown') },
				{ label: __('Invoice'), value: sale.value.sales_invoice },
			]
		: []
)
watch(sale, (data) => card.setHidden(!data), { immediate: true })
</script>

<template>
	<div v-if="sale" class="flex flex-col gap-3">
		<dl class="flex flex-col gap-1 text-base">
			<DetailRow v-for="detail in details" :key="detail.label" :label="detail.label">{{ detail.value }}</DetailRow>
		</dl>
		<dl class="flex flex-col gap-1 border-t border-outline-gray-1 pt-2 text-base">
			<DetailRow v-for="payment in sale.payments" :key="payment.mode_of_payment" :label="payment.mode_of_payment">
				{{ money(payment.amount) }}
			</DetailRow>
			<DetailRow v-if="sale.change_amount" :label="__('Change given')">{{ money(sale.change_amount) }}</DetailRow>
		</dl>
	</div>
</template>
