<script setup>
import { computed, ref, watch } from 'vue'
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { formatQty } from '../shared/format'
import { useLongPress } from '../shared/gestures'
import { HIT_AREA, useControlSize } from '../shared/sizes'
import { displayUnitOf, initialsTone, productInitials } from '../shared/product'

const props = defineProps({
	product: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
	flashed: { type: Boolean, default: false },
})
const emit = defineEmits(['select', 'hold'])
const longPress = useLongPress(() => emit('hold', props.product))
const controlSize = useControlSize()

const imageFailed = ref(false)
const imageLoaded = ref(false)
watch(
	() => props.product.image,
	() => {
		imageFailed.value = false
		imageLoaded.value = false
	},
)

const outOfStock = computed(() => props.product.stock_qty <= 0)
const showImage = computed(() => Boolean(props.product.image) && !imageFailed.value)
const unit = computed(() => displayUnitOf(props.product))
const price = computed(() => props.formatMoney(unit.value.rate))
const detail = computed(() =>
	unit.value.uom === props.product.stock_uom
		? __('per {0} · {1} in stock', [unit.value.uom, formatQty(props.product.stock_qty)])
		: __('per {0} · {1} {2} in stock', [unit.value.uom, formatQty(props.product.stock_qty), props.product.stock_uom])
)
</script>

<template>
	<li
		class="flex items-center gap-2 border-b border-outline-gray-1 pe-3 transition-colors duration-200 motion-reduce:transition-none"
		:class="flashed ? 'bg-surface-gray-3' : longPress.pressing.value ? 'bg-surface-gray-2' : ''"
	>
		<button
			type="button"
			class="flex min-h-14 min-w-0 flex-1 items-center gap-3 py-2 ps-3 text-left touch-manipulation select-none [-webkit-tap-highlight-color:transparent] [-webkit-touch-callout:none] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-outline-gray-4 disabled:cursor-not-allowed"
			:disabled="outOfStock"
			:aria-label="`${product.item_name}, ${price}`"
			v-bind="longPress.handlers"
			@click="emit('select', product)"
		>
			<span
				class="relative flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-4"
				:class="[showImage ? 'bg-surface-gray-2' : initialsTone(product.item_name), outOfStock ? 'opacity-50' : '']"
			>
				<span v-if="showImage && !imageLoaded" class="absolute inset-0 animate-pulse bg-surface-gray-3" />
				<img
					v-if="showImage"
					:src="product.image"
					alt=""
					draggable="false"
					loading="lazy"
					decoding="async"
					width="80"
					height="80"
					class="size-full object-cover"
					@load="imageLoaded = true"
					@error="imageFailed = true"
				/>
				<span v-else class="text-sm font-semibold" aria-hidden="true">
					{{ productInitials(product.item_name) }}
				</span>
			</span>
			<span class="flex min-w-0 flex-1 flex-col">
				<span class="text-base font-medium leading-snug text-ink-gray-9 [overflow-wrap:anywhere]">
					{{ product.item_name }}
				</span>
				<span v-if="outOfStock" class="truncate text-sm text-ink-red-4">{{ __('Out of stock') }}</span>
				<span v-else class="line-clamp-2 text-sm tabular-nums text-ink-gray-5 [overflow-wrap:anywhere]">{{ detail }}</span>
			</span>
			<span class="shrink-0 whitespace-nowrap text-base font-semibold tabular-nums text-ink-gray-9">{{ price }}</span>
		</button>
		<Button
			variant="subtle"
			:size="controlSize"
			:class="HIT_AREA"
			icon="lucide-plus"
			:disabled="outOfStock"
			:aria-label="__('Add {0}', [product.item_name])"
			@click="emit('select', product)"
		/>
	</li>
</template>
