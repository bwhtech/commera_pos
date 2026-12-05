<script setup>
import { Badge, BottomSheet } from 'frappe-ui'
import { __ } from '@commera/admin'
import RowButton from './RowButton.vue'

defineProps({
	categories: { type: Array, default: () => [] },
	heldCount: { type: Number, default: 0 },
	canCloseShift: { type: Boolean, default: false },
	canOpenCommera: { type: Boolean, default: false },
})
const open = defineModel('open', { type: Boolean, default: false })
const category = defineModel('category', { type: String, default: 'all' })
const emit = defineEmits(['held-bills', 'close-shift', 'open-commera'])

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
			<p class="px-3 pb-1 pt-2 text-sm font-medium text-ink-gray-5">{{ __('Category') }}</p>
			<RowButton
				v-for="option in categories"
				:key="option.value"
				variant="ghost"
				:selected="option.value === category"
				@click="pick(option.value)"
			>
				<span class="size-4 shrink-0 text-ink-gray-6" :class="option.iconLeft || 'lucide-tag'" aria-hidden="true" />
				<span class="min-w-0 flex-1 truncate">{{ option.label }}</span>
			</RowButton>
			<div class="mx-3 my-2 border-t border-outline-gray-1" />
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
		</div>
	</BottomSheet>
</template>
