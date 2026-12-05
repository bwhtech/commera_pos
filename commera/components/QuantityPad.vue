<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Button, Dialog, TabButtons } from 'frappe-ui'
import { __ } from '@commera/admin'
import { formatQty, roundQty } from '../shared/format'

const props = defineProps({
	line: { type: Object, default: null },
	formatMoney: { type: Function, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['apply', 'remove', 'change-unit', 'change-price'])

const KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '0', 'backspace']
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
	if (key === 'backspace') {
		entry.value = current.slice(0, -1)
		return
	}
	if (key === '.' && !allowsDecimals.value) return
	if (key === '.' && current.includes('.')) return
	const decimals = current.split('.')[1]
	if (decimals && decimals.length >= (mode.value === 'amount' ? 2 : 3)) return
	entry.value = current === '0' && key !== '.' ? key : current + key
}

function apply() {
	if (resultQty.value <= 0) return emit('remove', props.line)
	emit('apply', props.line, resultQty.value)
	open.value = false
}

function readKey(event) {
	if (!open.value) return
	if (/^[0-9.]$/.test(event.key)) press(event.key)
	else if (event.key === 'Backspace') press('backspace')
	else if (event.key === 'Enter') apply()
	else return
	event.preventDefault()
}

onMounted(() => window.addEventListener('keydown', readKey))
onBeforeUnmount(() => window.removeEventListener('keydown', readKey))
</script>

<template>
	<Dialog v-model:open="open" :title="line?.item_name" size="sm">
		<div v-if="line" class="flex flex-col gap-3">
			<TabButtons v-model="mode" :options="modes" />
			<div class="flex items-baseline justify-between gap-3 rounded-5 bg-surface-gray-2 px-4 py-3">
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
			<div class="grid grid-cols-3 gap-2">
				<Button
					v-for="key in KEYS"
					:key="key"
					size="lg"
					class="h-14 w-full text-xl"
					:disabled="key === '.' && !allowsDecimals"
					:icon="key === 'backspace' ? 'lucide-delete' : undefined"
					:label="key === 'backspace' ? undefined : key"
					:aria-label="key === 'backspace' ? __('Delete') : key"
					@click="press(key)"
				/>
			</div>
			<div class="flex gap-2">
				<Button
					size="lg"
					class="h-11 flex-1"
					icon-left="lucide-ruler"
					:label="__('Unit')"
					@click="emit('change-unit', line)"
				/>
				<Button
					size="lg"
					class="h-11 flex-1"
					icon-left="lucide-tag"
					:label="__('Price')"
					@click="emit('change-price', line)"
				/>
				<Button
					size="lg"
					theme="red"
					class="h-11 flex-1"
					icon-left="lucide-trash-2"
					:label="__('Remove')"
					@click="emit('remove', line)"
				/>
			</div>
			<Button size="lg" variant="solid" class="h-12 w-full" :label="__('Set quantity')" @click="apply" />
		</div>
	</Dialog>
</template>
