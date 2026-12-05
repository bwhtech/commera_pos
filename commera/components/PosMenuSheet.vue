<script setup>
import { computed, ref, watch } from 'vue'
import { Badge, BottomSheet } from 'frappe-ui'
import { __ } from '@commera/admin'
import RowButton from './RowButton.vue'

const props = defineProps({
	categories: { type: Array, default: () => [] },
	heldCount: { type: Number, default: 0 },
	canCloseShift: { type: Boolean, default: false },
	canOpenCommera: { type: Boolean, default: false },
})
const open = defineModel('open', { type: Boolean, default: false })
const category = defineModel('category', { type: String, default: 'all' })
const emit = defineEmits(['held-bills', 'close-shift', 'open-commera'])

const SHOWN_CATEGORIES = 6
const showAll = ref(false)
const hiddenCount = computed(() => Math.max(props.categories.length - SHOWN_CATEGORIES, 0))
const shownCategories = computed(() => {
	if (showAll.value || !hiddenCount.value) return props.categories
	const shown = props.categories.slice(0, SHOWN_CATEGORIES)
	const selected = props.categories.find((option) => option.value === category.value)
	return selected && !shown.includes(selected) ? [...shown, selected] : shown
})
watch(open, (isOpen) => {
	if (!isOpen) showAll.value = false
})

function pick(value) {
	category.value = value
	open.value = false
}

let pendingAction = null

function choose(action) {
	pendingAction = action
	open.value = false
}

function closed() {
	const action = pendingAction
	pendingAction = null
	if (action) emit(action)
}
</script>

<template>
	<BottomSheet v-model:open="open" :title="__('Menu')" @after-leave="closed">
		<div class="flex flex-col gap-0.5 px-2 pb-[max(1.5rem,env(safe-area-inset-bottom))]">
			<RowButton variant="ghost" @click="choose('held-bills')">
				<span class="lucide-layers size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
				<span class="min-w-0 flex-1 truncate">{{ __('Held bills') }}</span>
				<Badge v-if="heldCount" theme="gray" variant="subtle" :label="String(heldCount)" />
			</RowButton>
			<RowButton v-if="canCloseShift" variant="ghost" @click="choose('close-shift')">
				<span class="lucide-clock size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
				<span class="min-w-0 flex-1 truncate">{{ __('Close shift') }}</span>
			</RowButton>
			<RowButton v-if="canOpenCommera" variant="ghost" @click="choose('open-commera')">
				<span class="lucide-arrow-left size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
				<span class="min-w-0 flex-1 truncate">{{ __('Back to Commera') }}</span>
			</RowButton>
			<div class="mx-3 my-2 border-t border-outline-gray-1" />
			<p class="px-3 pb-1 text-sm font-medium text-ink-gray-5">{{ __('Category') }}</p>
			<RowButton
				v-for="option in shownCategories"
				:key="option.value"
				variant="ghost"
				:selected="option.value === category"
				@click="pick(option.value)"
			>
				<span class="size-4 shrink-0 text-ink-gray-6" :class="option.iconLeft || 'lucide-tag'" aria-hidden="true" />
				<span class="min-w-0 flex-1 [overflow-wrap:anywhere]">{{ option.label }}</span>
			</RowButton>
			<RowButton v-if="hiddenCount && !showAll" variant="ghost" :aria-expanded="false" @click="showAll = true">
				<span class="lucide-chevron-down size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
				<span class="min-w-0 flex-1 truncate">{{ __('All categories') }}</span>
				<Badge theme="gray" variant="subtle" :label="String(categories.length)" />
			</RowButton>
		</div>
	</BottomSheet>
</template>
