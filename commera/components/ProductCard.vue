<script setup>
import { computed, ref, watch } from 'vue'
import { __ } from '@commera/admin'
import { formatQty } from '../shared/format'
import { useLongPress } from '../shared/gestures'
import { displayUnitOf, initialsTone, isLowStock, productInitials } from '../shared/product'

const props = defineProps({
	product: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
	flashed: { type: Boolean, default: false },
})
const emit = defineEmits(['select', 'hold'])
const longPress = useLongPress(() => emit('hold', props.product))

const imageLoaded = ref(false)
const imageFailed = ref(false)

watch(
	() => props.product.image,
	() => {
		imageLoaded.value = false
		imageFailed.value = false
	},
)

const outOfStock = computed(() => props.product.stock_qty <= 0)
const hasUnits = computed(() => props.product.uoms?.length > 1)
const showImage = computed(() => Boolean(props.product.image) && !imageFailed.value)
const unit = computed(() => displayUnitOf(props.product))
const price = computed(() => props.formatMoney(unit.value.rate))
const initials = computed(() => productInitials(props.product.item_name))
const tone = computed(() => initialsTone(props.product.item_name))
const detail = computed(() =>
	[hasUnits.value ? __('per {0}', [unit.value.uom]) : '', stockLabel.value].filter(Boolean).join(' · ')
)
const stockLabel = computed(() => {
	if (outOfStock.value) return __('Out of stock')
	if (!isLowStock(props.product.stock_qty)) return ''
	return __('{0} {1} left', [formatQty(props.product.stock_qty), props.product.stock_uom])
})
</script>

<template>
	<button
		type="button"
		class="group relative block aspect-square w-full touch-manipulation select-none overflow-hidden rounded-6 border p-0 text-left transition-[transform,border-color] ease-out motion-reduce:transition-none [-webkit-tap-highlight-color:transparent] [-webkit-touch-callout:none] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4 disabled:cursor-not-allowed disabled:opacity-50"
		:class="
			longPress.pressing.value
				? 'scale-[0.94] border-outline-gray-3 duration-[450ms]'
				: 'border-outline-gray-2 duration-200 active:scale-[0.97] [@media(hover:hover)]:enabled:hover:border-outline-gray-3'
		"
		:disabled="outOfStock"
		:aria-label="`${product.item_name}, ${price}`"
		v-bind="longPress.handlers"
		@click="emit('select', product)"
	>
		<div class="absolute inset-0 flex flex-col" :class="showImage ? 'bg-surface-gray-2' : tone">
			<div v-if="showImage" class="absolute inset-0">
				<div v-if="!imageLoaded" class="absolute inset-0 animate-pulse bg-surface-gray-3" />
				<img
					:src="product.image"
					alt=""
					draggable="false"
					loading="lazy"
					decoding="async"
					width="400"
					height="400"
					class="size-full object-cover transition-opacity duration-200 ease-out"
					:class="imageLoaded ? 'opacity-100' : 'opacity-0'"
					@load="imageLoaded = true"
					@error="imageFailed = true"
				/>
			</div>
			<div v-else class="flex min-h-0 flex-1 items-center justify-center overflow-hidden pt-7">
				<span class="text-2xl font-semibold leading-none tracking-tight" aria-hidden="true">{{ initials }}</span>
			</div>
			<div
				v-if="showImage"
				class="pointer-events-none absolute inset-x-0 bottom-0 h-3/5 bg-gradient-to-t from-black/75 via-black/35 to-transparent"
			/>
			<div class="relative mt-auto flex flex-col p-2">
				<span
					class="line-clamp-2 text-sm font-semibold leading-tight [overflow-wrap:anywhere] xl:text-base"
					:class="showImage ? 'text-white drop-shadow-sm' : 'text-ink-gray-9'"
				>
					{{ product.item_name }}
				</span>
				<span
					v-if="detail"
					class="truncate text-sm tabular-nums"
					:class="showImage ? 'text-white/85 drop-shadow-sm' : 'text-ink-gray-6'"
				>
					{{ detail }}
				</span>
			</div>
		</div>

		<div class="absolute inset-x-0 top-0 flex items-start justify-end p-1.5">
			<span
				class="whitespace-nowrap rounded-4 bg-surface-base/90 px-1.5 py-0.5 font-semibold tabular-nums text-ink-gray-9 backdrop-blur-sm"
				:class="price.length > 10 ? 'text-xs' : 'text-sm'"
			>
				{{ price }}
			</span>
		</div>

		<span
			class="pointer-events-none absolute inset-0 rounded-6 ring-inset transition-shadow duration-200"
			:class="flashed ? 'ring-[3px] ring-outline-gray-5' : 'ring-0'"
			aria-hidden="true"
		/>
	</button>
</template>
