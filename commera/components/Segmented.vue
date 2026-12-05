<script setup>
import { Button } from 'frappe-ui'
import { HIT_AREA, useControlSize } from '../shared/sizes'

defineProps({
	options: { type: Array, default: () => [] },
	label: { type: String, default: '' },
})
const model = defineModel({ type: String, default: '' })
const controlSize = useControlSize()
</script>

<template>
	<div class="flex gap-1 rounded-5 bg-surface-gray-2 p-0.5" role="group" :aria-label="label">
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
