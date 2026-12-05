<script setup>
import { Button, Skeleton } from 'frappe-ui'
import { EmptyState, __ } from '@commera/admin'
import { usePhone } from '../shared/layout'
import { HIT_AREA, useControlSize } from '../shared/sizes'
import ProductCard from './ProductCard.vue'
import ProductRow from './ProductRow.vue'

defineProps({
	products: { type: Array, default: () => [] },
	total: { type: Number, default: 0 },
	loading: { type: Boolean, default: false },
	loadingMore: { type: Boolean, default: false },
	formatMoney: { type: Function, required: true },
	flashedItem: { type: String, default: null },
	emptyTitle: { type: String, default: '' },
	failed: { type: Boolean, default: false },
})
defineEmits(['select', 'hold', 'load-more', 'retry'])
const phone = usePhone()
const controlSize = useControlSize()
</script>

<template>
	<div class="min-h-0 flex-1 overflow-y-auto overscroll-contain pb-4">
		<template v-if="loading && !products.length">
			<div v-if="phone" class="flex flex-col">
				<div v-for="index in 12" :key="index" class="flex h-14 items-center gap-3 border-b border-outline-gray-1 px-3">
					<Skeleton class="size-10 shrink-0 rounded-4" />
					<Skeleton class="h-4 flex-1 rounded-3" />
				</div>
			</div>
			<div v-else class="grid grid-cols-[repeat(auto-fill,minmax(7rem,1fr))] gap-3">
				<Skeleton v-for="index in 15" :key="index" class="aspect-square rounded-6" />
			</div>
		</template>

		<EmptyState
			v-else-if="failed && !products.length"
			icon="lucide-cloud-off"
			:title="__('Products could not load')"
		>
			<Button variant="subtle" :size="controlSize" :class="HIT_AREA" :label="__('Retry')" @click="$emit('retry')" />
		</EmptyState>

		<EmptyState
			v-else-if="!products.length"
			icon="lucide-package-search"
			:title="emptyTitle || __('No products found')"
		/>

		<template v-else>
			<ul v-if="phone" class="flex flex-col">
				<ProductRow
					v-for="product in products"
					:key="product.item_code"
					:product="product"
					:format-money="formatMoney"
					:flashed="flashedItem === product.item_code"
					@select="$emit('select', $event)"
					@hold="$emit('hold', $event)"
				/>
			</ul>
			<div v-else class="grid grid-cols-[repeat(auto-fill,minmax(7rem,1fr))] gap-3">
				<ProductCard
					v-for="product in products"
					:key="product.item_code"
					:product="product"
					:format-money="formatMoney"
					:flashed="flashedItem === product.item_code"
					@select="$emit('select', $event)"
					@hold="$emit('hold', $event)"
				/>
			</div>
			<div v-if="products.length < total" class="flex justify-center pt-4">
				<Button
					variant="subtle"
					:size="controlSize"
					:class="HIT_AREA"
					:label="__('Load more ({0} of {1})', [products.length, total])"
					:loading="loadingMore"
					@click="$emit('load-more')"
				/>
			</div>
		</template>
	</div>
</template>
