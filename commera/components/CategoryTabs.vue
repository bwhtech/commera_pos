<script setup>
import { computed } from 'vue'
import { Skeleton, TabButtons } from 'frappe-ui'
import { categoryOptions } from '../shared/product'
import { useControlSize } from '../shared/sizes'

const props = defineProps({
	itemGroups: { type: Array, default: () => [] },
	hasFavorites: { type: Boolean, default: false },
	loading: { type: Boolean, default: false },
})
const category = defineModel({ type: String, default: 'all' })

const controlSize = useControlSize()
const options = computed(() => categoryOptions(props.itemGroups, props.hasFavorites))
</script>

<template>
	<Skeleton v-if="loading" class="h-8 w-96 max-w-full rounded-4 [@media(pointer:coarse)]:h-10" />
	<div v-else class="-mx-1 overflow-x-auto px-1 [scrollbar-width:none]">
		<TabButtons
			v-model="category"
			:options="options"
			:size="controlSize"
			class="[&_[data-slot=tab-button]]:items-center"
		/>
	</div>
</template>
