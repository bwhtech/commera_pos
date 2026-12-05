<script setup>
import RowButton from './RowButton.vue'

defineProps({
	label: { type: String, required: true },
	amount: { type: String, default: '' },
	placeholder: { type: String, default: '0' },
	selected: { type: Boolean, default: false },
})
const emit = defineEmits(['select'])
</script>

<template>
	<RowButton :selected="selected" @click="emit('select')">
		<span class="min-w-0 flex-1 truncate">{{ label }}</span>
		<span class="shrink-0 text-xl font-semibold tabular-nums" :class="amount ? 'text-ink-gray-9' : 'text-ink-gray-5'">
			{{ amount || placeholder }}
		</span>
	</RowButton>
</template>
