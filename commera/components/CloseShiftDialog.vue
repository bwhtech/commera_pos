<script setup>
import { computed, ref, watch } from 'vue'
import { Button, ErrorMessage, Skeleton } from 'frappe-ui'
import { __, useMethodAction, useMethodRead } from '@commera/admin'
import { errorText } from '../shared/format'
import { roundMoney, useAmountEntry, useKeypadKeys } from '../shared/keypad'
import Keypad from './Keypad.vue'
import { FILL_LABEL, KEYPAD_KEY } from '../shared/sizes'
import ResponsiveSheet from './ResponsiveSheet.vue'
import SummaryBox from './SummaryBox.vue'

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
	if (!uncounted) return ''
	return uncounted.isCash ? __('Count cash') : __('Count {0}', [uncounted.mode_of_payment])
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
	<ResponsiveSheet v-model:open="open" :title="__('Close shift')" :dismissible="!closeRequest.loading">
		<template #default="{ compact }">
			<template v-if="summaryRequest.loading && !summary">
				<Skeleton v-for="index in 3" :key="index" class="h-16 rounded-6" />
			</template>
			<template v-else-if="summary && compact">
				<Button
					:class="FILL_LABEL"
					v-for="row in rows"
					:key="row.mode_of_payment"
					size="lg"
					class="h-auto w-full py-2"
					:variant="entry.selected.value === row.mode_of_payment ? 'subtle' : 'outline'"
					:aria-pressed="entry.selected.value === row.mode_of_payment"
					@click="entry.select(row.mode_of_payment)"
				>
					<span class="flex w-full flex-col gap-0.5 text-left">
						<span class="flex items-baseline justify-between gap-3">
							<span class="truncate">{{ row.mode_of_payment }}</span>
							<span v-if="row.counted === ''" class="shrink-0 font-normal text-ink-gray-4">
								{{ __('Count') }}
							</span>
							<span v-else class="shrink-0 text-xl font-semibold tabular-nums text-ink-gray-9">
								{{ formatMoney(entry.amountOf(row.mode_of_payment)) }}
							</span>
						</span>
						<span class="flex items-baseline justify-between gap-3 text-sm font-normal tabular-nums">
							<span class="truncate text-ink-gray-6">{{ __('Expected {0}', [formatMoney(row.expected)]) }}</span>
							<span
								v-if="row.difference !== null"
								class="shrink-0 font-medium"
								:class="differenceClass(row.difference)"
							>
								{{ formatDifference(row.difference) }}
							</span>
						</span>
						<span class="truncate text-sm font-normal tabular-nums text-ink-gray-5">
							{{ __('Opening {0}', [formatMoney(row.opening)]) }} · {{ __('Sales {0}', [formatMoney(row.sales)]) }}
						</span>
					</span>
				</Button>
				<p class="flex justify-between gap-3 px-1 text-base text-ink-gray-6">
					{{ summary.invoice_count === 1 ? __('1 bill') : __('{0} bills', [summary.invoice_count]) }}
					<span class="font-semibold tabular-nums text-ink-gray-9">{{ formatMoney(summary.grand_total) }}</span>
				</p>
			</template>
			<template v-else-if="summary">
				<div class="flex flex-col gap-3">
					<div class="grid grid-cols-[1fr_6.5rem_6.5rem_6.5rem] gap-3 px-4 text-sm text-ink-gray-5">
						<span>{{ __('Mode') }}</span>
						<span class="text-right">{{ __('Expected') }}</span>
						<span class="text-right">{{ __('Counted') }}</span>
						<span class="text-right">{{ __('Difference') }}</span>
					</div>
					<Button
						:class="FILL_LABEL"
						v-for="row in rows"
						:key="row.mode_of_payment"
						size="lg"
						class="h-auto min-h-16 w-full py-2"
						:variant="entry.selected.value === row.mode_of_payment ? 'subtle' : 'outline'"
						:aria-pressed="entry.selected.value === row.mode_of_payment"
						@click="entry.select(row.mode_of_payment)"
					>
						<span class="grid w-full grid-cols-[1fr_6.5rem_6.5rem_6.5rem] items-center gap-x-3 text-left">
							<span class="flex min-w-0 flex-col">
								<span class="truncate">{{ row.mode_of_payment }}</span>
								<span class="truncate text-sm font-normal tabular-nums text-ink-gray-5">
									{{ __('Opening {0}', [formatMoney(row.opening)]) }}
								</span>
								<span class="truncate text-sm font-normal tabular-nums text-ink-gray-5">
									{{ __('Sales {0}', [formatMoney(row.sales)]) }}
								</span>
							</span>
							<span class="text-right text-base font-normal tabular-nums text-ink-gray-7">
								{{ formatMoney(row.expected) }}
							</span>
							<span
								class="text-right text-xl font-semibold tabular-nums"
								:class="row.counted === '' ? 'text-ink-gray-4' : 'text-ink-gray-9'"
							>
								{{ row.counted === '' ? __('Count') : formatMoney(entry.amountOf(row.mode_of_payment)) }}
							</span>
							<span class="text-right text-base font-medium tabular-nums" :class="differenceClass(row.difference)">
								{{ formatDifference(row.difference) }}
							</span>
						</span>
					</Button>
				</div>
				<SummaryBox
					class="mt-auto"
					:label="summary.invoice_count === 1 ? __('1 bill') : __('{0} bills', [summary.invoice_count])"
				>
					<span class="text-2xl font-semibold tabular-nums text-ink-gray-9">
						{{ formatMoney(summary.grand_total) }}
					</span>
				</SummaryBox>
			</template>
		</template>
		<template #actions>
			<Keypad @press="entry.press" />
			<ErrorMessage v-if="closeError" :message="closeError" />
			<p v-else-if="blockReason" class="text-center text-base text-ink-gray-6">{{ blockReason }}</p>
			<Button
				size="lg"
				variant="solid"
				class="mt-auto w-full"
				:class="KEYPAD_KEY"
				:label="__('Close shift')"
				:disabled="Boolean(blockReason) || !summary"
				:loading="closeRequest.loading"
				@click="closeShift"
			/>
		</template>
	</ResponsiveSheet>
</template>
