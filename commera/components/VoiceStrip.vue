<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Button, ErrorMessage } from 'frappe-ui'
import { __ } from '@commera/admin'
import { HIT_AREA, useControlSize } from '../shared/sizes'

// A fade only on the side that has more chips, so a full row never looks cut off by accident.
const EDGE_FADES = {
	none: '',
	end: '[mask-image:linear-gradient(to_right,black_65%,transparent_95%)]',
	start: '[mask-image:linear-gradient(to_left,black_75%,transparent)]',
	both: '[mask-image:linear-gradient(to_right,transparent,black_20%,black_65%,transparent_95%)]',
}

const props = defineProps({
	picks: { type: Array, default: () => [] },
	transcript: { type: String, default: '' },
	problem: { type: String, default: '' },
})
const emit = defineEmits(['pick', 'skip', 'dismiss', 'dismiss-problem'])
const controlSize = useControlSize()
const chipSize = computed(() => (controlSize.value === 'lg' ? 'md' : 'sm'))
const chipRow = ref(null)
const edges = ref({ start: false, end: false })
const showFullTranscript = ref(false)
const edgeFade = computed(() => {
	const { start, end } = edges.value
	return EDGE_FADES[start && end ? 'both' : start ? 'start' : end ? 'end' : 'none']
})

function measureEdges() {
	const row = chipRow.value
	if (!row) return
	const scrolled = Math.abs(row.scrollLeft)
	edges.value = { start: scrolled > 2, end: scrolled + row.clientWidth < row.scrollWidth - 2 }
}

function scrollChips() {
	const row = chipRow.value
	if (!row) return
	const direction = getComputedStyle(row).direction === 'rtl' ? -1 : 1
	row.scrollBy({ left: direction * row.clientWidth * 0.8, behavior: 'smooth' })
}

const resizeObserver = new ResizeObserver(measureEdges)
watch(chipRow, (row, oldRow) => {
	if (oldRow) resizeObserver.unobserve(oldRow)
	if (row) resizeObserver.observe(row)
})
watch(
	() => props.picks.length,
	() => requestAnimationFrame(measureEdges)
)
watch(
	() => props.transcript,
	() => (showFullTranscript.value = false)
)
onBeforeUnmount(() => resizeObserver.disconnect())
</script>

<template>
	<div v-if="problem || picks.length || transcript" class="flex flex-col gap-2">
		<div v-if="problem" class="flex items-center gap-2 rounded-6 bg-surface-gray-2 py-1 pe-1 ps-3">
			<ErrorMessage class="min-w-0 flex-1" :message="problem" />
			<Button
				variant="ghost"
				:size="controlSize"
				:class="HIT_AREA"
				icon="lucide-x"
				:aria-label="__('Dismiss')"
				@click="emit('dismiss-problem')"
			/>
		</div>
		<div
			v-if="picks.length || transcript"
			class="flex min-w-0 flex-col gap-1 rounded-6 bg-surface-amber-2 py-1 pe-1 ps-3"
			role="status"
		>
			<div class="flex min-w-0 items-center gap-2">
				<span v-if="picks.length" class="min-w-0 flex-1 text-sm font-medium text-ink-amber-8">
					{{ __('Not sure · {0}', [picks.length]) }}
				</span>
				<button
					v-else
					type="button"
					class="min-w-0 flex-1 py-1 text-start text-sm text-ink-amber-8 [overflow-wrap:anywhere]"
					:class="showFullTranscript ? '' : 'line-clamp-2'"
					:aria-expanded="showFullTranscript"
					@click="showFullTranscript = !showFullTranscript"
				>
					{{ __('Heard: {0}', [transcript]) }}
				</button>
				<Button
					variant="ghost"
					:size="controlSize"
					:class="HIT_AREA"
					:icon="picks.length ? undefined : 'lucide-x'"
					:label="picks.length ? __('Skip all') : undefined"
					:aria-label="picks.length ? __('Skip all') : __('Dismiss')"
					@click="emit('dismiss')"
				/>
			</div>
			<!-- one scrolling row keeps the strip one chip tall however long the list; contain stops Android's back swipe -->
			<div v-if="picks.length" class="relative -me-1 -ms-3">
			<div
				ref="chipRow"
				class="flex gap-1.5 overflow-x-auto overscroll-x-contain pb-1.5 pe-12 ps-3 [scrollbar-width:none]"
				:class="edgeFade"
				@scroll.passive="measureEdges"
			>
				<span v-for="(pick, index) in picks" :key="index" class="inline-flex shrink-0 items-center">
					<Button
						variant="outline"
						:size="chipSize"
						class="max-w-44 touch-manipulation rounded-e-none"
						:class="HIT_AREA"
						icon-left="lucide-search"
						:tooltip="pick.heard || pick.item_name"
						:aria-label="__('Search for {0}', [pick.suggestions?.[0]?.item_name || pick.heard])"
						@click="emit('pick', pick)"
					>
						<span class="truncate">{{ pick.heard || pick.item_name }}</span>
					</Button>
					<Button
						variant="outline"
						:size="chipSize"
						class="-ms-px touch-manipulation rounded-s-none"
						:class="HIT_AREA"
						icon="lucide-x"
						:aria-label="__('Skip {0}', [pick.heard || pick.item_name])"
						@click="emit('skip', pick)"
					/>
				</span>
			</div>
			<span v-if="edges.end" class="absolute inset-y-0 end-1.5 flex items-center pb-1.5">
				<Button
					variant="outline"
					size="sm"
					class="rounded-full shadow-md"
					:class="HIT_AREA"
					icon="lucide-chevron-right"
					:aria-label="__('More names')"
					@click="scrollChips"
				/>
			</span>
			</div>
			<button
				v-if="picks.length && transcript"
				type="button"
				class="pb-1 pe-2 text-start text-sm text-ink-amber-8 [overflow-wrap:anywhere]"
				:class="showFullTranscript ? '' : 'line-clamp-2'"
				:aria-expanded="showFullTranscript"
				@click="showFullTranscript = !showFullTranscript"
			>
				{{ __('Heard: {0}', [transcript]) }}
			</button>
		</div>
	</div>
</template>
