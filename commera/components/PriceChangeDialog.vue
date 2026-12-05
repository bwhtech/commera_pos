<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import { __ } from '@commera/admin'
import { TAP_HEIGHT } from '../shared/sizes'

const props = defineProps({
	line: { type: Object, default: null },
	formatMoney: { type: Function, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['apply'])

const rate = ref('')
const rateNumber = computed(() => Number(rate.value))
const isValid = computed(() => rate.value !== '' && Number.isFinite(rateNumber.value) && rateNumber.value >= 0)

watch(open, (isOpen) => {
	if (isOpen && props.line) rate.value = String(props.line.rate)
})

function apply() {
	if (!isValid.value) return
	const isListPrice = Math.abs(rateNumber.value - props.line.price_list_rate) < 0.0001
	emit('apply', props.line, isListPrice ? null : rateNumber.value)
	open.value = false
}

function reset() {
	emit('apply', props.line, null)
	open.value = false
}
</script>

<template>
	<Dialog v-model:open="open" :title="__('Change price')" size="sm">
		<form v-if="line" class="flex flex-col gap-4" @submit.prevent="apply">
			<div class="flex items-baseline justify-between gap-3 text-base">
				<span class="truncate text-ink-gray-9">{{ line.item_name }} · {{ line.uom }}</span>
				<span class="shrink-0 tabular-nums text-ink-gray-6">
					{{ __('List price {0}', [formatMoney(line.price_list_rate)]) }}
				</span>
			</div>
			<FormControl
				v-model="rate"
				type="number"
				size="lg"
				:label="__('Price per {0}', [line.uom])"
				inputmode="decimal"
				min="0"
				step="0.01"
				autofocus
				:error="rate !== '' && !isValid ? __('Enter a price of 0 or more') : ''"
			/>
			<div class="flex gap-2">
				<Button
					class="flex-1"
					:class="TAP_HEIGHT"
					:label="__('Use list price')"
					:disabled="line.override_rate == null"
					@click="reset"
				/>
				<Button
					variant="solid"
					class="flex-1"
					:class="TAP_HEIGHT"
					type="submit"
					:label="__('Apply')"
					:disabled="!isValid"
				/>
			</div>
		</form>
	</Dialog>
</template>
