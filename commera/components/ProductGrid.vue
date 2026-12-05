<script setup>
import { Button, Skeleton } from 'frappe-ui'
import { EmptyState, __ } from '@commera/admin'
import { TAP_HEIGHT } from '../shared/sizes'
import ProductCard from './ProductCard.vue'

defineProps({
	products: { type: Array, default: () => [] },
	total: { type: Number, default: 0 },
	loading: { type: Boolean, default: false },
	formatMoney: { type: Function, required: true },
	flashedItem: { type: String, default: null },
	emptyTitle: { type: String, default: '' },
	failed: { type: Boolean, default: false },
})
defineEmits(['select', 'hold', 'load-more', 'retry'])
</script>

<template>
	<div class="min-h-0 flex-1 overflow-y-auto overscroll-contain pb-4">
		<div
			v-if="loading && !products.length"
			class="grid grid-cols-[repeat(auto-fill,minmax(10rem,1fr))] gap-3"
		>
			<Skeleton v-for="index in 12" :key="index" class="aspect-square rounded-6" />
		</div>

		<EmptyState
			v-else-if="failed && !products.length"
			icon="lucide-cloud-off"
			:title="__('Products could not load')"
		>
			<Button :class="TAP_HEIGHT" :label="__('Retry')" @click="$emit('retry')" />
		</EmptyState>

		<EmptyState
			v-else-if="!products.length"
			icon="lucide-package-search"
			:title="emptyTitle || __('No products found')"
		/>

		<template v-else>
			<div class="grid grid-cols-[repeat(auto-fill,minmax(10rem,1fr))] gap-3">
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
					:class="TAP_HEIGHT"
					:label="__('Load more ({0} of {1})', [products.length, total])"
					:loading="loading"
					@click="$emit('load-more')"
				/>
			</div>
		</template>
	</div>
</template>
