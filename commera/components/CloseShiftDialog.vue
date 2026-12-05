<script setup>
import { computed, ref, watch } from 'vue'
import { Button, ErrorMessage, Skeleton } from 'frappe-ui'
import { __, useMethodAction, useMethodRead } from '@commera/admin'
import { errorText } from '../shared/format'
import { roundMoney, useAmountEntry, useKeypadKeys } from '../shared/keypad'
import { KEYPAD_KEY } from '../shared/sizes'
import Keypad from './Keypad.vue'
import ResponsiveSheet from './ResponsiveSheet.vue'
import RowButton from './RowButton.vue'
import SummaryBox from './SummaryBox.vue'

const props = defineProps({
	paymentModes: { type: Array, default: () => [] },
	formatMoney: { type: Function, required: true },
	unpaidBills: { type: Number, default: 0 },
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
const confirmingUnpaid = ref(false)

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
	if (!uncounted) return ''
	return uncounted.isCash ? __('Count cash') : __('Count {0}', [uncounted.mode_of_payment])
})

watch(open, async (isOpen) => {
	if (!isOpen) return
	closeError.value = ''
	confirmingUnpaid.value = false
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
	if (props.unpaidBills && !confirmingUnpaid.value) {
		confirmingUnpaid.value = true
		return
	}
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
	return difference < 0 ? 'text-ink-red-4' : 'text-ink-amber-8'
}

function formatDifference(difference) {
	if (difference === null) return ''
	return difference > 0 ? `+${props.formatMoney(difference)}` : props.formatMoney(difference)
}

useKeypadKeys(() => open.value && !closeRequest.loading, { press: entry.press, enter: closeShift })
</script>

<template>
	<ResponsiveSheet v-model:open="open" :title="__('Close shift')" :dismissible="!closeRequest.loading">
		<template v-if="summaryRequest.loading && !summary">
			<Skeleton v-for="index in 3" :key="index" class="h-16 rounded-6" />
		</template>
		<template v-else-if="summary">
			<RowButton
				v-for="row in rows"
				:key="row.mode_of_payment"
				class="py-2"
				:selected="entry.selected.value === row.mode_of_payment"
				@click="entry.select(row.mode_of_payment)"
			>
				<span class="flex min-w-0 flex-1 flex-col gap-0.5">
					<span class="flex items-baseline justify-between gap-3">
						<span class="truncate">{{ row.mode_of_payment }}</span>
						<span v-if="row.counted === ''" class="shrink-0 font-normal text-ink-gray-5">{{ __('Count') }}</span>
						<span v-else class="shrink-0 text-xl font-semibold tabular-nums text-ink-gray-9">
							{{ formatMoney(entry.amountOf(row.mode_of_payment)) }}
						</span>
					</span>
					<span class="flex items-baseline justify-between gap-3 text-sm font-normal tabular-nums">
						<span class="truncate text-ink-gray-6">{{ __('Expected {0}', [formatMoney(row.expected)]) }}</span>
						<span v-if="row.difference" class="shrink-0 font-medium" :class="differenceClass(row.difference)">
							{{ formatDifference(row.difference) }}
						</span>
					</span>
					<span class="truncate text-sm font-normal tabular-nums text-ink-gray-5">
						{{ __('Opening {0}', [formatMoney(row.opening)]) }} · {{ __('Sales {0}', [formatMoney(row.sales)]) }}
					</span>
				</span>
			</RowButton>
			<SummaryBox :label="summary.invoice_count === 1 ? __('1 bill') : __('{0} bills', [summary.invoice_count])">
				<span class="text-xl font-semibold tabular-nums text-ink-gray-9">{{ formatMoney(summary.grand_total) }}</span>
			</SummaryBox>
		</template>
		<template #actions>
			<Keypad @press="entry.press" />
			<ErrorMessage v-if="closeError" :message="closeError" />
			<p v-else-if="blockReason" class="text-center text-base text-ink-gray-6">{{ blockReason }}</p>
			<p
				v-if="unpaidBills"
				class="flex items-center gap-2 rounded-6 bg-surface-amber-2 px-3 py-2 text-base text-ink-amber-8"
				role="alert"
			>
				<span class="lucide-triangle-alert size-4 shrink-0" aria-hidden="true" />
				{{ unpaidBills === 1 ? __('1 unpaid bill stays open') : __('{0} unpaid bills stay open', [unpaidBills]) }}
			</p>
			<Button
				size="lg"
				variant="solid"
				class="mt-auto w-full"
				:class="KEYPAD_KEY"
				:theme="confirmingUnpaid ? 'red' : 'gray'"
				:label="confirmingUnpaid ? __('Close anyway') : __('Close shift')"
				:disabled="Boolean(blockReason) || !summary"
				:loading="closeRequest.loading"
				@click="closeShift"
			/>
		</template>
	</ResponsiveSheet>
</template>
