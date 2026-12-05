<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog, TabButtons } from 'frappe-ui'
import { __ } from '@commera/admin'
import { formatQty, roundQty } from '../shared/format'
import { pressKey, useKeypadKeys } from '../shared/keypad'
import Keypad from './Keypad.vue'
import { TAP_HEIGHT } from '../shared/sizes'

const props = defineProps({
	line: { type: Object, default: null },
	formatMoney: { type: Function, required: true },
	adding: { type: Boolean, default: false },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['apply', 'remove', 'change-unit', 'change-price'])

const mode = ref('qty')
const entry = ref('')
const fresh = ref(true)

const allowsDecimals = computed(() => !props.line?.must_be_whole_number)
const modes = computed(() => [
	{ label: __('Quantity'), value: 'qty' },
	{ label: __('Amount'), value: 'amount', disabled: !allowsDecimals.value },
])
const enteredNumber = computed(() => Number(entry.value) || 0)
const resultQty = computed(() => {
	if (!props.line) return 0
	const qty = mode.value === 'amount' ? enteredNumber.value / props.line.rate : enteredNumber.value
	return roundQty(qty, props.line.must_be_whole_number)
})
const preview = computed(() =>
	mode.value === 'amount'
		? `${formatQty(resultQty.value)} ${props.line?.uom ?? ''}`
		: props.formatMoney(resultQty.value * (props.line?.rate ?? 0))
)

watch(open, (isOpen) => {
	if (!isOpen || !props.line) return
	mode.value = 'qty'
	entry.value = String(props.line.qty)
	fresh.value = true
})
watch(mode, () => {
	entry.value = ''
	fresh.value = false
})

function press(key) {
	const current = fresh.value ? '' : entry.value
	fresh.value = false
	entry.value = pressKey(current, key, {
		allowDecimals: allowsDecimals.value,
		maxDecimals: mode.value === 'amount' ? 2 : 3,
	})
}

function apply() {
	if (resultQty.value <= 0) return emit('remove', props.line)
	emit('apply', props.line, resultQty.value)
	open.value = false
}

useKeypadKeys(() => open.value, { press, enter: apply })
</script>

<template>
	<Dialog v-model:open="open" :title="line?.item_name" size="sm">
		<div v-if="line" class="flex flex-col gap-3">
			<TabButtons v-model="mode" :options="modes" />
			<div class="flex items-baseline justify-between gap-3 rounded-6 bg-surface-gray-2 px-4 py-3">
				<span class="text-3xl font-semibold tabular-nums text-ink-gray-9">
					{{ entry || '0' }}
					<span v-if="mode === 'qty'" class="text-lg font-normal text-ink-gray-5">{{ line.uom }}</span>
				</span>
				<span class="text-base tabular-nums text-ink-gray-6">= {{ preview }}</span>
			</div>
			<p class="text-sm text-ink-gray-5">
				{{ formatMoney(line.rate) }} / {{ line.uom }}
				<template v-if="!allowsDecimals"> · {{ __('Whole numbers only') }}</template>
			</p>
			<Keypad :allow-decimals="allowsDecimals" @press="press" />
			<div v-if="!adding" class="flex gap-2">
				<Button
					class="flex-1"
					:class="TAP_HEIGHT"
					icon-left="lucide-ruler"
					:label="__('Unit')"
					@click="emit('change-unit', line)"
				/>
				<Button
					class="flex-1"
					:class="TAP_HEIGHT"
					icon-left="lucide-tag"
					:label="__('Price')"
					@click="emit('change-price', line)"
				/>
				<Button
					theme="red"
					class="flex-1"
					:class="TAP_HEIGHT"
					icon-left="lucide-trash-2"
					:label="__('Remove')"
					@click="emit('remove', line)"
				/>
			</div>
			<Button variant="solid" class="w-full" :class="TAP_HEIGHT" :label="adding ? __('Add to bill') : __('Set quantity')" @click="apply" />
		</div>
	</Dialog>
</template>
