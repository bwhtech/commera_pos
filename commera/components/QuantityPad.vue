<script setup>
import { computed, ref, watch } from 'vue'
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { formatQty, roundQty } from '../shared/format'
import { useKeypadKeys, useNumberEntry } from '../shared/keypad'
import { HIT_AREA, KEYPAD_KEY, useControlSize } from '../shared/sizes'
import Keypad from './Keypad.vue'
import Segmented from './Segmented.vue'
import SummaryBox from './SummaryBox.vue'

const props = defineProps({
	line: { type: Object, required: true },
	units: { type: Array, default: () => [] },
	formatMoney: { type: Function, required: true },
	adding: { type: Boolean, default: false },
	allowRateChange: { type: Boolean, default: true },
	active: { type: Boolean, default: true },
	checkReason: { type: String, default: '' },
})
const emit = defineEmits(['apply', 'remove', 'change-unit', 'change-price'])

const controlSize = useControlSize()
const mode = ref('qty')
const allowsDecimals = computed(() => !props.line.must_be_whole_number)
const { value: entry, set: setEntry, press } = useNumberEntry(() => ({
	allowDecimals: allowsDecimals.value || mode.value === 'amount',
	maxDecimals: mode.value === 'amount' ? 2 : 3,
	maxIntegerDigits: mode.value === 'amount' ? 7 : 5,
}))

const currencySymbol = computed(() => props.formatMoney(0).replace(/[\d.,\s]/g, ''))
const modes = computed(() => [
	{ label: __('Quantity'), value: 'qty' },
	{ label: __('Amount ({0})', [currencySymbol.value]), value: 'amount' },
])
const unitOptions = computed(() => props.units.map((unit) => ({ label: unit.uom, value: unit.uom })))
const enteredNumber = computed(() => Number(entry.value) || 0)
const resultQty = computed(() => {
	const qty = mode.value === 'amount' ? enteredNumber.value / props.line.rate : enteredNumber.value
	return roundQty(qty, props.line.must_be_whole_number)
})
const preview = computed(() =>
	mode.value === 'amount'
		? `${formatQty(resultQty.value)} ${props.line.uom}`
		: props.formatMoney(resultQty.value * props.line.rate)
)

function switchMode(value) {
	mode.value = value
	setEntry('')
}

watch(
	() => [props.line.key, props.line.uom],
	() => {
		mode.value = 'qty'
		setEntry(String(props.line.qty))
	},
	{ immediate: true }
)

function apply() {
	if (resultQty.value <= 0) return emit('remove')
	emit('apply', resultQty.value)
}

useKeypadKeys(() => props.active, { press, enter: apply })
</script>

<template>
	<div class="flex flex-col gap-3">
		<p v-if="checkReason" class="flex items-start gap-2 rounded-6 bg-surface-amber-2 px-3 py-2 text-base text-ink-amber-8">
			<span class="lucide-triangle-alert mt-1 size-4 shrink-0" aria-hidden="true" />
			<span class="min-w-0 [overflow-wrap:anywhere]">{{ checkReason }}</span>
		</p>
		<Segmented
			v-if="unitOptions.length > 1"
			:model-value="line.uom"
			:options="unitOptions"
			:label="__('Unit')"
			@update:model-value="emit('change-unit', $event)"
		/>
		<Segmented
			v-if="allowsDecimals"
			:model-value="mode"
			:options="modes"
			:label="__('Enter by')"
			@update:model-value="switchMode"
		/>
		<SummaryBox>
			<template #label>
				<span class="flex min-w-0 flex-col">
					<span class="text-3xl font-semibold tabular-nums text-ink-gray-9">
						<span v-if="mode === 'amount'" class="text-lg font-normal text-ink-gray-5">{{ currencySymbol }}</span>
						{{ entry || '0' }}
					</span>
					<span v-if="mode === 'qty'" class="text-sm text-ink-gray-5 [overflow-wrap:anywhere]">{{ line.uom }}</span>
				</span>
			</template>
			<span
				class="text-right text-base tabular-nums text-ink-gray-6"
				:class="mode === 'qty' ? 'shrink-0 whitespace-nowrap' : 'min-w-0 [overflow-wrap:anywhere]'"
			>
				= {{ preview }}
			</span>
		</SummaryBox>
		<p class="text-sm text-ink-gray-5">
			{{ formatMoney(line.rate) }} / {{ line.uom }}
			<template v-if="!allowsDecimals"> · {{ __('Whole numbers only') }}</template>
		</p>
		<Keypad :allow-decimals="allowsDecimals || mode === 'amount'" @press="press" />
		<Button
			variant="solid"
			size="lg"
			class="w-full"
			:class="KEYPAD_KEY"
			:label="adding ? __('Add to bill') : __('Set quantity')"
			@click="apply"
		/>
		<div v-if="!adding" class="flex gap-2">
			<Button
				v-if="allowRateChange"
				class="flex-1"
				:class="HIT_AREA"
				variant="subtle"
				:size="controlSize"
				icon-left="lucide-tag"
				:label="__('Price')"
				@click="emit('change-price')"
			/>
			<Button
				theme="red"
				variant="subtle"
				:size="controlSize"
				class="flex-1"
				:class="HIT_AREA"
				icon-left="lucide-trash-2"
				:label="__('Remove')"
				@click="emit('remove')"
			/>
		</div>
	</div>
</template>
