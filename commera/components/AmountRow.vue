<script setup>
import { ROW_MIN_HEIGHT } from '../shared/sizes'

defineProps({
	label: { type: String, required: true },
	amount: { type: String, default: '' },
	placeholder: { type: String, default: '0' },
	hint: { type: String, default: '' },
	selected: { type: Boolean, default: false },
})
const emit = defineEmits(['select'])
</script>

<template>
	<button
		type="button"
		class="flex w-full items-center justify-between gap-3 rounded-4 border px-4 text-left touch-manipulation transition-transform duration-150 ease-out active:scale-[0.98]"
		:class="[
			ROW_MIN_HEIGHT,
			selected
				? 'border-outline-gray-9 bg-surface-base'
				: 'border-outline-gray-2 bg-surface-gray-1 active:bg-surface-gray-2',
		]"
		:aria-pressed="selected"
		@click="emit('select')"
	>
		<span class="flex min-w-0 flex-col">
			<span class="truncate text-base font-medium text-ink-gray-9">{{ label }}</span>
			<span v-if="hint" class="truncate text-sm text-ink-gray-5">{{ hint }}</span>
		</span>
		<span
			class="shrink-0 text-xl font-semibold tabular-nums"
			:class="amount ? 'text-ink-gray-9' : 'text-ink-gray-4'"
		>
			{{ amount || placeholder }}
		</span>
	</button>
</template>
