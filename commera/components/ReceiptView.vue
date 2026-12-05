<script setup>
import { computed, onMounted, ref } from 'vue'
import { Button, Skeleton } from 'frappe-ui'
import { __, useMethodRead } from '@commera/admin'
import { errorText } from '../shared/format'
import { animate } from '../shared/motion'
import { PAY, TAP_HEIGHT } from '../shared/sizes'

const props = defineProps({
	result: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
})
const emit = defineEmits(['new-sale'])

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
	<div class="grid gap-6 max-md:flex max-md:h-[calc(100dvh-11rem)] max-md:flex-col max-md:gap-3 md:grid-cols-[auto_1fr]">
		<div
			class="flex h-[min(32rem,60dvh)] w-[calc(80mm+2rem)] justify-center rounded-6 bg-surface-gray-2 p-4 max-md:order-2 max-md:h-auto max-md:min-h-0 max-md:w-full max-md:flex-1 max-md:p-2"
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

		<div class="flex min-w-0 flex-col gap-4 max-md:contents">
			<div class="flex flex-col gap-1 rounded-6 bg-surface-gray-2 p-5 max-md:order-1 max-md:p-4">
				<span class="flex items-center gap-2 text-base text-ink-gray-6">
					<span
						ref="successMark"
						class="lucide-circle-check size-5 shrink-0 text-ink-green-3"
						aria-hidden="true"
					/>
					{{ result.change_amount > 0 ? __('Change due') : __('Paid in full') }}
				</span>
				<span class="text-5xl font-semibold tabular-nums text-ink-gray-9 max-md:text-4xl">
					{{ formatMoney(result.change_amount > 0 ? result.change_amount : result.paid_amount) }}
				</span>
			</div>
			<dl class="flex flex-col gap-2 text-base max-md:order-3 max-md:gap-1">
				<div class="flex justify-between gap-3">
					<dt class="text-ink-gray-6">{{ __('Bill total') }}</dt>
					<dd class="tabular-nums text-ink-gray-9">{{ formatMoney(result.grand_total) }}</dd>
				</div>
				<div class="flex justify-between gap-3">
					<dt class="text-ink-gray-6">{{ __('Received') }}</dt>
					<dd class="tabular-nums text-ink-gray-9">{{ formatMoney(result.paid_amount) }}</dd>
				</div>
				<div class="flex justify-between gap-3">
					<dt class="text-ink-gray-6">{{ __('Invoice') }}</dt>
					<dd class="truncate tabular-nums text-ink-gray-9">{{ result.sales_invoice }}</dd>
				</div>
			</dl>
			<div class="mt-auto flex flex-col gap-2 max-md:order-4 max-md:shrink-0">
				<Button
					class="w-full"
					:class="TAP_HEIGHT"
					icon-left="lucide-printer"
					:label="__('Print')"
					:disabled="!receiptDocument"
					@click="print"
				/>
				<Button
					size="lg"
					variant="solid"
					class="w-full text-lg"
					:class="PAY"
					icon-left="lucide-plus"
					:label="__('New sale')"
					@click="emit('new-sale')"
				/>
			</div>
		</div>
	</div>
</template>
