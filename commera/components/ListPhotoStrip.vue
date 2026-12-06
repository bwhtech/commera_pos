<script setup>
import { computed } from 'vue'
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { HIT_AREA, useControlSize } from '../shared/sizes'
import { useListPhoto } from '../shared/voiceOrder'

const props = defineProps({
	billName: { type: String, default: '' },
	checkCount: { type: Number, default: 0 },
})
const emit = defineEmits(['view'])
const controlSize = useControlSize()
const { listPhoto, picks, dismissListPhoto } = useListPhoto()
const shown = computed(() => listPhoto.value && listPhoto.value.bill === props.billName)
const toCheck = computed(() => props.checkCount + picks.value.length)
const status = computed(() => {
	const parts = []
	if (props.checkCount) parts.push(__('{0} to check', [props.checkCount]))
	if (picks.value.length) parts.push(__('{0} not found', [picks.value.length]))
	if (listPhoto.value?.notSold) parts.push(__('{0} not sold', [listPhoto.value.notSold]))
	return parts.length ? parts.join(' · ') : __('All lines checked')
})
</script>

<template>
	<li
		v-if="shown"
		class="flex shrink-0 items-center gap-2 rounded-6 py-1 pe-1 ps-1"
		:class="toCheck ? 'bg-surface-amber-2' : 'bg-surface-gray-2'"
		role="status"
	>
		<button
			type="button"
			class="shrink-0 overflow-hidden rounded-4"
			:aria-label="__('View list photo')"
			@click="emit('view')"
		>
			<img :src="listPhoto.url" alt="" class="size-10 object-cover" />
		</button>
		<div class="flex min-w-0 flex-1 flex-col">
			<span class="truncate text-base font-medium" :class="toCheck ? 'text-ink-amber-8' : 'text-ink-gray-8'">
				{{ __('List read · {0} lines', [listPhoto.lineCount]) }}
			</span>
			<span class="text-sm" :class="toCheck ? 'text-ink-amber-7' : 'text-ink-gray-5'">
				{{ status }}
			</span>
			<span v-if="listPhoto.warning" class="text-sm font-medium text-ink-amber-8">
				{{ listPhoto.warning }}
			</span>
		</div>
		<Button variant="subtle" :size="controlSize" :class="HIT_AREA" :label="__('View list')" @click="emit('view')" />
		<Button
			variant="ghost"
			:size="controlSize"
			:class="HIT_AREA"
			icon="lucide-x"
			:aria-label="__('Close list photo')"
			@click="dismissListPhoto"
		/>
	</li>
</template>
