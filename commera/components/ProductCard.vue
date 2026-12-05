<script setup>
import { computed } from 'vue'
import { Badge } from 'frappe-ui'
import { __ } from '@commera/admin'
import { formatQty } from '../shared/format'

const props = defineProps({
	product: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
	flashed: { type: Boolean, default: false },
})
defineEmits(['select'])

const outOfStock = computed(() => props.product.stock_qty <= 0)
const hasUnits = computed(() => props.product.uoms?.length > 1)
</script>

<template>
	<button
		type="button"
		class="flex h-full min-h-32 flex-col overflow-hidden rounded-5 border text-left transition-colors duration-300 touch-manipulation select-none [-webkit-tap-highlight-color:transparent] active:bg-surface-gray-2 disabled:cursor-not-allowed disabled:opacity-60"
		:class="flashed ? 'border-outline-amber-3 bg-surface-amber-2' : 'border-outline-gray-1 bg-surface-base'"
		:disabled="outOfStock"
		@click="$emit('select', product)"
	>
		<div class="relative flex aspect-video w-full items-center justify-center bg-surface-gray-1">
			<img
				v-if="product.image"
				:src="product.image"
				:alt="product.item_name"
				class="size-full object-cover"
				loading="lazy"
			/>
			<span v-else class="text-2xl font-semibold text-ink-gray-4" aria-hidden="true">
				{{ product.item_name.slice(0, 2).toUpperCase() }}
			</span>
			<Badge
				v-if="outOfStock"
				class="absolute left-2 top-2"
				theme="red"
				variant="solid"
				:label="__('Out of stock')"
			/>
			<Badge
				v-else-if="hasUnits"
				class="absolute left-2 top-2"
				theme="blue"
				:label="__('{0} units', [product.uoms.length])"
			/>
		</div>
		<div class="flex flex-1 flex-col gap-1 p-2.5">
			<span class="line-clamp-2 text-base font-medium leading-snug text-ink-gray-9">
				{{ product.item_name }}
			</span>
			<div class="mt-auto flex flex-col">
				<span class="truncate text-base font-semibold tabular-nums text-ink-gray-9">
					{{ formatMoney(product.rate) }}
					<span class="text-sm font-normal text-ink-gray-5">/ {{ product.default_uom }}</span>
				</span>
				<span class="text-sm tabular-nums" :class="outOfStock ? 'text-ink-red-4' : 'text-ink-gray-5'">
					{{ __('{0} {1} in stock', [formatQty(product.stock_qty), product.stock_uom]) }}
				</span>
			</div>
		</div>
	</button>
</template>
