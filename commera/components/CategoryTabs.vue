<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { Button, Skeleton, TabButtons } from 'frappe-ui'
import { __ } from '@commera/admin'
import { categoryOptions } from '../shared/product'
import { HIT_AREA, useControlSize } from '../shared/sizes'

const CHIP_SIZE = 'md'

const props = defineProps({
	itemGroups: { type: Array, default: () => [] },
	hasFavorites: { type: Boolean, default: false },
	loading: { type: Boolean, default: false },
})
const category = defineModel({ type: String, default: 'all' })

const controlSize = useControlSize()
const options = computed(() => categoryOptions(props.itemGroups, props.hasFavorites))
const strip = ref(null)
const overflowing = ref(false)
const atEnd = ref(false)
const expanded = ref(false)
let resizeObserver = null

watch(strip, (element) => {
	resizeObserver?.disconnect()
	if (!element) return
	resizeObserver = new ResizeObserver(measure)
	resizeObserver.observe(element)
	if (element.firstElementChild) resizeObserver.observe(element.firstElementChild)
	measure()
})
watch(category, () => {
	expanded.value = false
	showActiveTab()
})
onBeforeUnmount(() => resizeObserver?.disconnect())

function measure() {
	const element = strip.value
	if (!element) return
	overflowing.value = element.scrollWidth > element.clientWidth + 1
	atEnd.value = element.scrollLeft + element.clientWidth >= element.scrollWidth - 1
}

async function showActiveTab() {
	await nextTick()
	strip.value?.querySelector('[aria-checked="true"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
}

function collapse() {
	expanded.value = false
	showActiveTab()
}
</script>

<template>
	<Skeleton v-if="loading" class="h-8 w-96 max-w-full rounded-4 [@media(pointer:coarse)]:h-10" />
	<div v-else-if="expanded" class="flex flex-wrap gap-1.5" role="group" :aria-label="__('Categories')">
		<Button
			v-for="option in options"
			:key="option.value"
			:size="CHIP_SIZE"
			:class="HIT_AREA"
			:variant="option.value === category ? 'outline' : 'subtle'"
			:icon-left="option.iconLeft"
			:label="option.label"
			:aria-pressed="option.value === category"
			@click="category = option.value"
		/>
		<Button
			variant="ghost"
			:size="CHIP_SIZE"
			:class="HIT_AREA"
			icon-left="lucide-chevron-up"
			:label="__('Less')"
			@click="collapse"
		/>
	</div>
	<div v-else class="flex min-w-0 items-center gap-1.5">
		<div
			ref="strip"
			class="-mx-1 min-w-0 flex-1 overflow-x-auto px-1 [scrollbar-width:none]"
			:class="overflowing && !atEnd ? '[mask-image:linear-gradient(to_right,black_calc(100%-3rem),transparent)]' : ''"
			@scroll.passive="measure"
		>
			<TabButtons
				v-model="category"
				:options="options"
				:size="controlSize"
				class="[&_[data-slot=tab-button]]:items-center"
			/>
		</div>
		<Button
			v-if="overflowing"
			variant="subtle"
			:size="CHIP_SIZE"
			:class="HIT_AREA"
			icon-left="lucide-chevron-down"
			:label="__('More')"
			@click="expanded = true"
		/>
	</div>
</template>
