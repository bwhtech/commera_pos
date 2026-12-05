<script setup>
import { Button, Skeleton } from 'frappe-ui'
import { EmptyState, __ } from '@commera/admin'
import ProductCard from './ProductCard.vue'

defineProps({
	products: { type: Array, default: () => [] },
	total: { type: Number, default: 0 },
	loading: { type: Boolean, default: false },
	formatMoney: { type: Function, required: true },
	flashedItem: { type: String, default: null },
})
defineEmits(['select', 'load-more'])
</script>

<template>
	<div class="min-h-0 flex-1 overflow-y-auto overscroll-contain pb-4">
		<div
			v-if="loading && !products.length"
			class="grid grid-cols-[repeat(auto-fill,minmax(9.5rem,1fr))] gap-3"
		>
			<Skeleton v-for="index in 8" :key="index" class="h-44 rounded-5" />
		</div>

		<EmptyState
			v-else-if="!products.length"
			icon="lucide-package-search"
			:title="__('No products found')"
			:description="__('Try another name, code or barcode.')"
		/>

		<template v-else>
			<div class="grid grid-cols-[repeat(auto-fill,minmax(9.5rem,1fr))] gap-3">
				<ProductCard
					v-for="product in products"
					:key="product.item_code"
					:product="product"
					:format-money="formatMoney"
					:flashed="flashedItem === product.item_code"
					@select="$emit('select', $event)"
				/>
			</div>
			<div v-if="products.length < total" class="flex justify-center pt-4">
				<Button
					size="lg"
					:label="__('Load more ({0} of {1})', [products.length, total])"
					:loading="loading"
					@click="$emit('load-more')"
				/>
			</div>
		</template>
	</div>
</template>
