<script setup>
import { computed, ref, watch } from 'vue'
import { __ } from '@commera/admin'
import { formatQty } from '../shared/format'

const props = defineProps({
	product: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
	flashed: { type: Boolean, default: false },
})
defineEmits(['select'])

const initialsTones = [
	'bg-surface-blue-3 text-ink-blue-7',
	'bg-surface-green-3 text-ink-green-7',
	'bg-surface-amber-3 text-ink-amber-7',
	'bg-surface-violet-3 text-ink-violet-7',
	'bg-surface-pink-3 text-ink-pink-7',
	'bg-surface-cyan-3 text-ink-cyan-7',
]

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
const price = computed(() => props.formatMoney(props.product.rate))

const initials = computed(() => {
	const words = props.product.item_name.trim().split(/\s+/)
	if (words.length === 1) return words[0].slice(0, 2).toUpperCase()
	return (words[0][0] + words[words.length - 1][0]).toUpperCase()
})

const initialsTone = computed(() => {
	let hash = 0
	for (const character of props.product.item_name) {
		hash = (character.charCodeAt(0) + ((hash << 5) - hash)) | 0
	}
	return initialsTones[Math.abs(hash) % initialsTones.length]
})

const stockLabel = computed(() =>
	outOfStock.value
		? __('Out of stock')
		: __('{0} {1} in stock', [formatQty(props.product.stock_qty), props.product.stock_uom]),
)
</script>

<template>
	<button
		type="button"
		class="group relative block aspect-square w-full touch-manipulation select-none overflow-hidden rounded-lg border p-0 text-left transition-[transform,box-shadow,border-color] duration-200 ease-out [-webkit-tap-highlight-color:transparent] [-webkit-touch-callout:none] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4 disabled:cursor-not-allowed disabled:opacity-40"
		:class="
			flashed
				? 'z-10 scale-[1.03] border-outline-gray-9 ring-2 ring-outline-gray-9'
				: 'border-outline-gray-2 active:scale-[0.97] [@media(hover:hover)]:enabled:hover:-translate-y-1 [@media(hover:hover)]:enabled:hover:border-outline-gray-3 [@media(hover:hover)]:enabled:hover:shadow-xl'
		"
		:disabled="outOfStock"
		:aria-label="`${product.item_name}, ${price}`"
		@click="$emit('select', product)"
	>
		<div class="absolute inset-0 bg-surface-gray-2">
			<template v-if="showImage">
				<div v-if="!imageLoaded" class="absolute inset-0 animate-pulse bg-surface-gray-3" />
				<img
					:src="product.image"
					alt=""
					draggable="false"
					loading="lazy"
					decoding="async"
					width="400"
					height="400"
					class="size-full object-cover transition-[transform,opacity] duration-500 ease-out [@media(hover:hover)]:group-hover:scale-105"
					:class="imageLoaded ? 'opacity-100' : 'opacity-0'"
					@load="imageLoaded = true"
					@error="imageFailed = true"
				/>
			</template>
			<div v-else class="flex size-full items-center justify-center" :class="initialsTone">
				<span class="text-2xl font-semibold tracking-tight" aria-hidden="true">{{ initials }}</span>
			</div>
		</div>

		<div class="absolute inset-x-0 top-0 flex items-start gap-1 p-1.5">
			<div class="flex min-w-0 flex-1 flex-col items-start gap-1">
				<span
					class="max-w-full truncate rounded-md border border-outline-gray-2/60 bg-surface-base/85 px-1.5 py-1 text-xs font-medium leading-tight text-ink-gray-9 backdrop-blur-sm"
				>
					{{ product.item_name }}
				</span>
				<span
					v-if="hasUnits"
					class="rounded-md border border-outline-gray-2/60 bg-surface-base/85 px-1.5 py-0.5 text-xs font-medium leading-tight text-ink-gray-7 backdrop-blur-sm"
				>
					{{ __('{0} units', [product.uoms.length]) }}
				</span>
			</div>
			<span
				class="shrink-0 rounded-md border border-outline-gray-2/60 bg-surface-base/85 px-1.5 py-1 text-xs font-medium leading-tight tabular-nums text-ink-gray-9 backdrop-blur-sm"
			>
				{{ price }}
			</span>
		</div>

		<div
			class="pointer-events-none absolute inset-x-0 bottom-0 h-12 bg-gradient-to-t from-black/50 via-black/20 to-transparent dark:h-24 dark:from-black/80 dark:via-black/30"
		/>

		<span
			class="absolute bottom-2.5 left-2.5 max-w-[calc(100%-3.5rem)] truncate text-xs tabular-nums drop-shadow-sm"
			:class="outOfStock ? 'text-red-300' : 'text-white/80'"
		>
			{{ stockLabel }}
		</span>

		<span
			v-if="!outOfStock"
			class="absolute bottom-2 right-2 flex size-7 items-center justify-center rounded-lg border border-outline-gray-2/70 bg-surface-base/60 text-ink-gray-9 backdrop-blur-sm transition-[transform,opacity] duration-200 ease-out [@media(hover:hover)]:scale-90 [@media(hover:hover)]:opacity-0 [@media(hover:hover)]:group-hover:scale-100 [@media(hover:hover)]:group-hover:opacity-100"
			aria-hidden="true"
		>
			<span class="lucide-plus size-3.5" />
		</span>
	</button>
</template>
