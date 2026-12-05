<script setup>
import { Button } from 'frappe-ui'
import { FILL_LABEL, HIT_AREA } from '../shared/sizes'

defineProps({
	label: { type: String, required: true },
	amount: { type: String, default: '' },
	placeholder: { type: String, default: '0' },
	selected: { type: Boolean, default: false },
})
const emit = defineEmits(['select'])
</script>

<template>
	<Button
		size="lg"
		class="w-full"
		:class="[HIT_AREA, FILL_LABEL]"
		:variant="selected ? 'subtle' : 'outline'"
		:aria-pressed="selected"
		@click="emit('select')"
	>
		<span class="flex w-full items-center justify-between gap-3">
			<span class="truncate">{{ label }}</span>
			<span class="shrink-0 text-xl font-semibold tabular-nums" :class="amount ? 'text-ink-gray-9' : 'text-ink-gray-4'">
				{{ amount || placeholder }}
			</span>
		</span>
	</Button>
</template>
