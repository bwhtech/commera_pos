<script setup>
import { BottomSheet, Badge, Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { FILL_LABEL, HIT_AREA } from '../shared/sizes'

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
			<Button
				v-for="option in categories"
				:key="option.value"
				:variant="option.value === category ? 'subtle' : 'ghost'"
				size="lg"
				class="w-full"
				:class="[HIT_AREA, FILL_LABEL]"
				:icon-left="option.iconLeft || 'lucide-tag'"
				:aria-pressed="option.value === category"
				@click="pick(option.value)"
			>
				<span class="flex w-full items-center justify-between gap-3 text-left">
					<span class="truncate">{{ option.label }}</span>
					<span v-if="option.value === category" class="lucide-check size-4 shrink-0" aria-hidden="true" />
				</span>
			</Button>
			<div class="mx-3 my-2 border-t border-outline-gray-1" />
			<Button
				variant="ghost"
				size="lg"
				class="w-full"
				:class="[HIT_AREA, FILL_LABEL]"
				icon-left="lucide-layers"
				@click="choose('held-bills')"
			>
				<span class="flex w-full items-center justify-between gap-3 text-left">
					{{ __('Held bills') }}
					<Badge v-if="heldCount" theme="gray" variant="subtle" :label="String(heldCount)" />
				</span>
			</Button>
			<Button
				v-if="canCloseShift"
				variant="ghost"
				size="lg"
				class="w-full"
				:class="[HIT_AREA, FILL_LABEL]"
				icon-left="lucide-clock"
				@click="choose('close-shift')"
			>
				<span class="block w-full text-left">{{ __('Close shift') }}</span>
			</Button>
			<Button
				v-if="canOpenCommera"
				variant="ghost"
				size="lg"
				class="w-full"
				:class="[HIT_AREA, FILL_LABEL]"
				icon-left="lucide-arrow-left"
				@click="choose('open-commera')"
			>
				<span class="block w-full text-left">{{ __('Back to Commera') }}</span>
			</Button>
		</div>
	</BottomSheet>
</template>
