<script setup>
import { computed } from 'vue'
import { Button } from 'frappe-ui'
import { HIT_AREA, useControlSize } from '../shared/sizes'
import RowButton from './RowButton.vue'

const props = defineProps({
	options: { type: Array, default: () => [] },
	label: { type: String, default: '' },
})
const model = defineModel({ type: String, default: '' })
const controlSize = useControlSize()
const LONG_LABEL = 10
const stacked = computed(
	() => props.options.length > 3 || props.options.some((option) => option.label.length > LONG_LABEL)
)
</script>

<template>
	<div v-if="stacked" class="grid grid-cols-2 gap-2" role="group" :aria-label="label">
		<RowButton
			v-for="option in options"
			:key="option.value"
			:selected="option.value === model"
			@click="model = option.value"
		>
			<span class="min-w-0 flex-1 text-sm leading-tight [overflow-wrap:anywhere]">{{ option.label }}</span>
		</RowButton>
	</div>
	<div v-else class="flex gap-1 rounded-5 bg-surface-gray-2 p-0.5" role="group" :aria-label="label">
		<Button
			v-for="option in options"
			:key="option.value"
			class="min-w-0 flex-1"
			:class="HIT_AREA"
			:size="controlSize"
			:variant="option.value === model ? 'outline' : 'ghost'"
			:aria-pressed="option.value === model"
			:label="option.label"
			@click="model = option.value"
		/>
	</div>
</template>
