<script setup>
defineProps({
	variant: { type: String, default: 'outline' },
	selected: { type: Boolean, default: null },
})
</script>

<template>
	<button
		type="button"
		class="flex min-h-9 w-full min-w-0 items-center gap-3 rounded-6 px-3 py-1.5 text-left text-base font-medium text-ink-gray-8 transition-colors touch-manipulation select-none [-webkit-tap-highlight-color:transparent] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4 disabled:cursor-not-allowed disabled:opacity-50 [@media(pointer:coarse)_and_(min-height:700px)]:min-h-12 [@media(pointer:coarse)_and_(max-height:699.98px)]:min-h-10"
		:class="[
			variant === 'outline'
				? selected
					? 'border border-outline-gray-9 bg-surface-base ring-1 ring-inset ring-outline-gray-9'
					: 'border border-outline-gray-2 bg-surface-base enabled:hover:bg-surface-gray-1 enabled:active:bg-surface-gray-2'
				: selected
					? 'bg-surface-gray-2'
					: 'enabled:hover:bg-surface-gray-2 enabled:active:bg-surface-gray-3',
		]"
		:aria-pressed="selected ?? undefined"
	>
		<slot />
		<span v-if="selected" class="lucide-check size-4 shrink-0 text-ink-gray-9" aria-hidden="true" />
	</button>
</template>
