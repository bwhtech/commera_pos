<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog, Skeleton } from 'frappe-ui'
import { __, useMethodAction, useMethodRead } from '@commera/admin'
import { errorText } from '../shared/format'
import { roundMoney, useAmountEntry, useKeypadKeys } from '../shared/keypad'
import Keypad from './Keypad.vue'
import { PAY } from '../shared/sizes'

const props = defineProps({
	paymentModes: { type: Array, default: () => [] },
	formatMoney: { type: Function, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['closed'])

const summaryRequest = useMethodRead('commera_pos.api.shift.get_shift_summary', {
	immediate: false,
	quiet: true,
})
const closeRequest = useMethodAction('commera_pos.api.shift.close_shift', { quiet: true })
const entry = useAmountEntry()
const closeError = ref('')

const summary = computed(() => summaryRequest.data)
const cashModeNames = computed(
	() => new Set(props.paymentModes.filter((mode) => mode.type === 'Cash').map((mode) => mode.mode_of_payment))
)
const rows = computed(() =>
	(summary.value?.rows ?? []).map((row) => {
		const counted = entry.entries[row.mode_of_payment] ?? ''
		return {
			...row,
			counted,
			isCash: cashModeNames.value.has(row.mode_of_payment),
			difference: counted === '' ? null : roundMoney(entry.amountOf(row.mode_of_payment) - row.expected),
		}
	})
)
const blockReason = computed(() => {
	const uncounted = rows.value.find((row) => row.counted === '')
	return uncounted ? __('Count {0}', [uncounted.mode_of_payment]) : ''
})

watch(open, async (isOpen) => {
	if (!isOpen) return
	closeError.value = ''
	entry.clear()
	try {
		await summaryRequest.submit()
	} catch (error) {
		closeError.value = errorText(error) || __('The shift summary could not be loaded.')
		return
	}
	for (const row of rows.value.filter((summaryRow) => !summaryRow.isCash)) {
		entry.entries[row.mode_of_payment] = String(roundMoney(row.expected))
	}
	const firstCash = rows.value.find((row) => row.isCash) ?? rows.value[0]
	if (firstCash) entry.select(firstCash.mode_of_payment)
})

async function closeShift() {
	if (blockReason.value || closeRequest.loading || !summary.value) return
	closeError.value = ''
	try {
		await closeRequest.submit({
			counted: rows.value.map((row) => ({
				mode_of_payment: row.mode_of_payment,
				amount: entry.amountOf(row.mode_of_payment),
			})),
		})
		open.value = false
		emit('closed')
	} catch (error) {
		closeError.value = errorText(error) || __('The shift could not be closed.')
	}
}

function differenceClass(difference) {
	if (difference === null || difference === 0) return 'text-ink-gray-5'
	return difference < 0 ? 'text-ink-red-6' : 'text-ink-amber-8'
}

function formatDifference(difference) {
	if (difference === null) return ''
	return difference > 0 ? `+${props.formatMoney(difference)}` : props.formatMoney(difference)
}

useKeypadKeys(() => open.value && !closeRequest.loading, { press: entry.press, enter: closeShift })
</script>

<template>
	<Dialog v-model:open="open" :title="__('Close shift')" size="4xl" :dismissible="!closeRequest.loading">
		<div class="grid gap-6 max-md:flex max-md:h-[calc(100dvh-11rem)] max-md:flex-col max-md:gap-3 md:grid-cols-[1fr_16rem]">
			<div class="flex min-w-0 flex-col gap-3 max-md:-mx-1 max-md:min-h-0 max-md:flex-1 max-md:overflow-y-auto max-md:overscroll-contain max-md:px-1">
				<template v-if="summaryRequest.loading && !summary">
					<Skeleton v-for="index in 3" :key="index" class="h-16 rounded-6" />
				</template>
				<template v-else-if="summary">
					<div class="grid grid-cols-[1fr_6.5rem_6.5rem_6.5rem] gap-3 px-4 text-sm text-ink-gray-5 max-md:hidden">
						<span>{{ __('Mode') }}</span>
						<span class="text-right">{{ __('Expected') }}</span>
						<span class="text-right">{{ __('Counted') }}</span>
						<span class="text-right">{{ __('Difference') }}</span>
					</div>
					<button
						v-for="row in rows"
						:key="row.mode_of_payment"
						type="button"
						class="grid min-h-16 items-center gap-x-3 gap-y-0.5 rounded-4 max-md:grid-cols-[1fr_auto] md:grid-cols-[1fr_6.5rem_6.5rem_6.5rem] border px-4 py-2 text-left touch-manipulation transition-transform duration-150 ease-out active:scale-[0.99]"
						:class="
							entry.selected.value === row.mode_of_payment
								? 'border-outline-gray-9 bg-surface-base'
								: 'border-outline-gray-2 bg-surface-gray-1'
						"
						:aria-pressed="entry.selected.value === row.mode_of_payment"
						@click="entry.select(row.mode_of_payment)"
					>
						<span class="flex min-w-0 flex-col max-md:row-span-2">
							<span class="truncate text-base font-medium text-ink-gray-9">{{ row.mode_of_payment }}</span>
							<span class="truncate text-sm tabular-nums text-ink-gray-5 md:hidden">
								{{ __('Expected {0}', [formatMoney(row.expected)]) }}
							</span>
							<span class="truncate text-sm tabular-nums text-ink-gray-5">
								{{ __('Opening {0}', [formatMoney(row.opening)]) }}
							</span>
							<span class="truncate text-sm tabular-nums text-ink-gray-5">
								{{ __('Sales {0}', [formatMoney(row.sales)]) }}
							</span>
						</span>
						<span class="text-right text-base tabular-nums text-ink-gray-7 max-md:hidden">{{ formatMoney(row.expected) }}</span>
						<span
							class="text-right text-xl font-semibold tabular-nums"
							:class="row.counted === '' ? 'text-ink-gray-4' : 'text-ink-gray-9'"
						>
							{{ row.counted === '' ? __('Count') : row.counted }}
						</span>
						<span class="text-right text-base font-medium tabular-nums" :class="differenceClass(row.difference)">
							{{ formatDifference(row.difference) }}
						</span>
					</button>
					<div class="mt-auto flex items-baseline justify-between gap-3 rounded-6 bg-surface-gray-2 px-4 py-3">
						<span class="text-base text-ink-gray-6">
							{{ summary.invoice_count === 1 ? __('1 bill') : __('{0} bills', [summary.invoice_count]) }}
						</span>
						<span class="text-2xl font-semibold tabular-nums text-ink-gray-9">
							{{ formatMoney(summary.grand_total) }}
						</span>
					</div>
				</template>
			</div>
			<div class="flex shrink-0 flex-col gap-3">
				<Keypad @press="entry.press" />
				<p
					v-if="closeError || blockReason"
					class="text-center text-base"
					:class="closeError ? 'text-ink-red-6' : 'text-ink-gray-6'"
					role="alert"
				>
					{{ closeError || blockReason }}
				</p>
				<Button
					size="lg"
					variant="solid"
					class="mt-auto w-full text-lg"
					:class="PAY"
					:label="__('Close shift')"
					:disabled="Boolean(blockReason) || !summary"
					:loading="closeRequest.loading"
					@click="closeShift"
				/>
			</div>
		</div>
	</Dialog>
</template>
