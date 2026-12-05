<script setup>
import { onMounted, ref } from 'vue'
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { animate } from '../shared/motion'
import { HIT_AREA, KEYPAD_KEY, useControlSize } from '../shared/sizes'
import DetailRow from './DetailRow.vue'
import PrintPreview from './PrintPreview.vue'

const props = defineProps({
	result: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
})
const emit = defineEmits(['new-sale'])
const controlSize = useControlSize()

const receiptPreview = ref(null)
const successMark = ref(null)

onMounted(() =>
	animate(
		successMark.value,
		[
			{ opacity: 0, transform: 'scale(0.6) rotate(-12deg)' },
			{ opacity: 1, transform: 'scale(1) rotate(0deg)' },
		],
		{ duration: 300, easing: 'cubic-bezier(0.23, 1, 0.32, 1)' }
	)
)
function print() {
	receiptPreview.value?.print()
}
</script>

<template>
	<div class="flex flex-col gap-3">
		<div class="flex flex-col gap-1 rounded-6 bg-surface-gray-2 p-4">
			<span class="flex items-center gap-2 text-base text-ink-gray-6">
				<span ref="successMark" class="lucide-circle-check size-5 shrink-0 text-ink-green-7" aria-hidden="true" />
				{{ result.change_amount > 0 ? __('Change due') : __('Paid in full') }}
			</span>
			<span class="text-4xl font-semibold tabular-nums text-ink-gray-9">
				{{ formatMoney(result.change_amount > 0 ? result.change_amount : result.paid_amount) }}
			</span>
		</div>
		<PrintPreview
			ref="receiptPreview"
			class="h-[min(28rem,50dvh)] w-full"
			method="commera_pos.api.bill.get_receipt_html"
			:params="{ sales_invoice: result.sales_invoice }"
			:title="__('Receipt {0}', [result.sales_invoice])"
			:failed-text="__('The receipt could not be loaded.')"
		/>
		<dl class="flex flex-col gap-1 text-base">
			<DetailRow :label="__('Bill total')">{{ formatMoney(result.grand_total) }}</DetailRow>
			<DetailRow :label="__('Received')">{{ formatMoney(result.paid_amount) }}</DetailRow>
			<DetailRow :label="__('Invoice')">{{ result.sales_invoice }}</DetailRow>
		</dl>
		<div data-toast-above class="sticky bottom-0 -mx-3 -mb-3 flex flex-col gap-2 bg-surface-base px-3 pb-3 pt-1">
			<Button
				variant="subtle"
				:size="controlSize"
				class="w-full"
				:class="HIT_AREA"
				icon-left="lucide-printer"
				:label="__('Print')"
				:disabled="!receiptPreview?.ready"
				@click="print"
			/>
			<Button
				size="lg"
				variant="solid"
				class="w-full"
				:class="KEYPAD_KEY"
				icon-left="lucide-plus"
				:label="__('New sale')"
				@click="emit('new-sale')"
			/>
		</div>
	</div>
</template>
