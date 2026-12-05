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
	<div class="grid gap-6 max-sm:flex max-sm:h-[calc(90dvh-6rem)] max-sm:flex-col max-sm:gap-3 sm:grid-cols-[auto_1fr]">
		<PrintPreview
			ref="receiptPreview"
			class="h-[min(32rem,60dvh)] w-[calc(80mm+2rem)] max-sm:order-2 max-sm:h-auto max-sm:min-h-0 max-sm:w-full max-sm:flex-1"
			method="commera_pos.api.bill.get_receipt_html"
			:params="{ sales_invoice: result.sales_invoice }"
			:title="__('Receipt {0}', [result.sales_invoice])"
			:failed-text="__('The receipt could not be loaded.')"
		/>

		<div class="flex min-w-0 flex-col gap-4 max-sm:contents">
			<div class="flex flex-col gap-1 rounded-6 bg-surface-gray-2 p-5 max-sm:order-1 max-sm:p-4">
				<span class="flex items-center gap-2 text-base text-ink-gray-6">
					<span
						ref="successMark"
						class="lucide-circle-check size-5 shrink-0 text-ink-green-7"
						aria-hidden="true"
					/>
					{{ result.change_amount > 0 ? __('Change due') : __('Paid in full') }}
				</span>
				<span class="text-5xl font-semibold tabular-nums text-ink-gray-9 max-sm:text-4xl">
					{{ formatMoney(result.change_amount > 0 ? result.change_amount : result.paid_amount) }}
				</span>
			</div>
			<dl class="flex flex-col gap-2 text-base max-sm:order-3 max-sm:gap-1">
				<DetailRow :label="__('Bill total')">{{ formatMoney(result.grand_total) }}</DetailRow>
				<DetailRow :label="__('Received')">{{ formatMoney(result.paid_amount) }}</DetailRow>
				<DetailRow :label="__('Invoice')">{{ result.sales_invoice }}</DetailRow>
			</dl>
			<div class="mt-auto flex flex-col gap-2 max-sm:order-4 max-sm:shrink-0">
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
	</div>
</template>
