<script setup>
const props = defineProps({
	label: { type: String, required: true },
	tone: { type: String, default: 'strong' },
})

const TONES = {
	strong: { term: 'text-ink-gray-6', value: 'text-ink-gray-9' },
	muted: { term: 'text-ink-gray-6', value: 'text-ink-gray-6' },
	green: { term: 'text-ink-green-3', value: 'text-ink-green-3' },
}
const tone = TONES[props.tone] ?? TONES.strong
</script>

<template>
	<div class="flex justify-between gap-3">
		<dt class="min-w-0" :class="tone.term">{{ label }}</dt>
		<dd class="shrink-0 whitespace-nowrap text-right tabular-nums" :class="tone.value"><slot /></dd>
	</div>
</template>
