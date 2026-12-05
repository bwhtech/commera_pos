<script setup>
defineProps({ label: { type: String, default: '' } })
</script>

<template>
	<div class="flex items-baseline justify-between gap-3 rounded-6 bg-surface-gray-2 px-4 py-3">
		<slot name="label">
			<span class="text-base text-ink-gray-6">{{ label }}</span>
		</slot>
		<slot />
	</div>
</template>
