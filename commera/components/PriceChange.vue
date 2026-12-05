<script setup>
import { computed, ref } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import { __ } from '@commera/admin'
import { HIT_AREA, useControlSize } from '../shared/sizes'

const props = defineProps({
	line: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
})
const emit = defineEmits(['apply'])
const controlSize = useControlSize()

const rate = ref(String(props.line.rate))
const rateNumber = computed(() => Number(rate.value))
const isValid = computed(() => rate.value !== '' && Number.isFinite(rateNumber.value) && rateNumber.value >= 0)

function apply() {
	if (!isValid.value) return
	const isListPrice = Math.abs(rateNumber.value - props.line.price_list_rate) < 0.0001
	emit('apply', isListPrice ? null : rateNumber.value)
}
</script>

<template>
	<form class="flex flex-col gap-4" @submit.prevent="apply">
		<div class="flex items-baseline justify-between gap-3 text-base">
			<span class="truncate text-ink-gray-9">{{ line.uom }}</span>
			<span class="shrink-0 tabular-nums text-ink-gray-6">
				{{ __('List price {0}', [formatMoney(line.price_list_rate)]) }}
			</span>
		</div>
		<FormControl
			v-model="rate"
			type="number"
			:size="controlSize"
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
				:class="HIT_AREA"
				variant="subtle"
				:size="controlSize"
				:label="__('Use list price')"
				:disabled="line.override_rate == null"
				@click="emit('apply', null)"
			/>
			<Button
				variant="solid"
				size="lg"
				class="flex-1"
				type="submit"
				:label="__('Apply')"
				:disabled="!isValid"
			/>
		</div>
	</form>
</template>
