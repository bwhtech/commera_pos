<script setup>
import { computed, onMounted, ref } from 'vue'
import { Button, Skeleton } from 'frappe-ui'
import { __, useMethodRead } from '@commera/admin'
import { errorText } from '../shared/format'
import { animate } from '../shared/motion'
import { HIT_AREA, KEYPAD_KEY, useControlSize } from '../shared/sizes'
import DetailRow from './DetailRow.vue'

const props = defineProps({
	result: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
})
const emit = defineEmits(['new-sale'])
const controlSize = useControlSize()

const receiptFrame = ref(null)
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
const receiptRequest = useMethodRead('commera_pos.api.bill.get_receipt_html', {
	params: () => ({ sales_invoice: props.result.sales_invoice }),
	quiet: true,
})

const receiptDocument = computed(() => {
	const receipt = receiptRequest.data
	if (!receipt) return ''
	return `<!doctype html><html><head><meta charset="utf-8"><style>${receipt.style || ''}</style><style>body{margin:0;padding:8px 0;background:#fff;color:#000}</style></head><body>${receipt.html}</body></html>`
})

function print() {
	receiptFrame.value?.contentWindow?.print()
}
</script>

<template>
	<div class="grid gap-6 max-sm:flex max-sm:h-[calc(90dvh-6rem)] max-sm:flex-col max-sm:gap-3 sm:grid-cols-[auto_1fr]">
		<div
			class="flex h-[min(32rem,60dvh)] w-[calc(80mm+2rem)] justify-center rounded-6 bg-surface-gray-2 p-4 max-sm:order-2 max-sm:h-auto max-sm:min-h-0 max-sm:w-full max-sm:flex-1 max-sm:p-2"
		>
			<Skeleton v-if="receiptRequest.loading && !receiptDocument" class="h-full w-full rounded-3" />
			<p v-else-if="receiptRequest.error" class="m-auto text-center text-base text-ink-red-6">
				{{ errorText(receiptRequest.error) || __('The receipt could not be loaded.') }}
			</p>
			<iframe
				v-else
				ref="receiptFrame"
				class="h-full w-[80mm] rounded-3 shadow-sm"
				sandbox="allow-same-origin allow-modals"
				:title="__('Receipt {0}', [result.sales_invoice])"
				:srcdoc="receiptDocument"
			/>
		</div>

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
					:disabled="!receiptDocument"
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
