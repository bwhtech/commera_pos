<script setup>
import { computed } from 'vue'
import { Skeleton, TabButtons } from 'frappe-ui'
import { __ } from '@commera/admin'
import { TAB_HEIGHT } from '../shared/sizes'

const props = defineProps({
	itemGroups: { type: Array, default: () => [] },
	hasFavorites: { type: Boolean, default: false },
	loading: { type: Boolean, default: false },
})
const category = defineModel({ type: String, default: 'all' })

const options = computed(() => [
	...(props.hasFavorites ? [{ label: __('Favorites'), value: 'favorites', iconLeft: 'lucide-star' }] : []),
	{ label: __('All'), value: 'all' },
	...props.itemGroups.map((group) => ({ label: group.label, value: group.name })),
])
</script>

<template>
	<Skeleton v-if="loading" class="h-8 w-96 max-w-full rounded-4 [@media(pointer:coarse)]:h-[2.875rem]" />
	<div v-else class="-mx-1 overflow-x-auto px-1 [scrollbar-width:none]">
		<TabButtons
			v-model="category"
			:options="options"
			size="md"
			class="[&_[data-slot=tab-button]]:items-center"
			:class="TAB_HEIGHT"
		/>
	</div>
</template>
