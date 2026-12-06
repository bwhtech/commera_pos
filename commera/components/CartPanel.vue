<script setup>
import { computed, ref, watch } from 'vue'
import { Badge, Button, ContextMenu, Skeleton } from 'frappe-ui'
import { EmptyState, __ } from '@commera/admin'
import { formatQty, itemCount } from '../shared/format'
import { HIT_AREA, KEYPAD_KEY, useControlSize } from '../shared/sizes'
import CartLine from './CartLine.vue'
import DetailRow from './DetailRow.vue'
import ListPhotoStrip from './ListPhotoStrip.vue'
import PhotoInput from './PhotoInput.vue'
import RowButton from './RowButton.vue'

const props = defineProps({
	bill: { type: Object, required: true },
	payableTotal: { type: Number, default: 0 },
	localSubtotal: { type: Number, default: 0 },
	rounding: { type: Number, default: 0 },
	saveState: { type: String, default: 'saved' },
	saveProblem: { type: String, default: '' },
	heldCount: { type: Number, default: 0 },
	formatMoney: { type: Function, required: true },
	flashedLine: { type: String, default: null },
	checkReasons: { type: Object, default: () => ({}) },
	holding: { type: Boolean, default: false },
	loading: { type: Boolean, default: false },
	estimating: { type: Boolean, default: false },
	embedded: { type: Boolean, default: false },
	removedName: { type: String, default: null },
	allowRateChange: { type: Boolean, default: true },
})
const emit = defineEmits([
	'open-line',
	'step-line',
	'change-price',
	'remove-line',
	'undo-remove',
	'customer',
	'hold',
	'estimate',
	'held-bills',
	'pay',
	'retry-save',
	'reload',
	'view-list-photo',
	'speak',
	'photo',
	'clear-cart',
])

const controlSize = useControlSize()
const menuLine = ref(null)
const photoInput = ref(null)
const confirmingClear = ref(false)
watch(
	() => props.bill.lines.length,
	() => (confirmingClear.value = false)
)

function clearCart() {
	if (!confirmingClear.value) {
		confirmingClear.value = true
		return
	}
	confirmingClear.value = false
	emit('clear-cart')
}
const menuOptions = computed(() => {
	const line = menuLine.value
	if (!line) return []
	return [
		{ label: __('Change quantity or unit'), icon: 'lucide-hash', onClick: () => emit('open-line', line) },
		...(props.allowRateChange
			? [{ label: __('Change price'), icon: 'lucide-tag', onClick: () => emit('change-price', line) }]
			: []),
		{ label: __('Remove'), icon: 'lucide-trash-2', theme: 'red', onClick: () => emit('remove-line', line) },
	]
})

const totalQty = computed(() => props.bill.lines.reduce((sum, line) => sum + line.qty, 0))
const hasLines = computed(() => props.bill.lines.length > 0)
const hasCustomer = computed(() => Boolean(props.bill.customer) && !props.bill.is_walk_in)
const itemsText = computed(() => {
	const count = props.bill.lines.length
	const mixedUnits = new Set(props.bill.lines.map((line) => line.uom)).size > 1
	if (mixedUnits || Math.abs(totalQty.value - count) < 0.0005) return itemCount(count)
	return __('{0} · {1} qty', [itemCount(count), formatQty(totalQty.value)])
})
</script>

<template>
	<section
		class="flex min-h-0 flex-col overflow-hidden bg-surface-base"
		:class="embedded ? '' : 'rounded-6 border border-outline-gray-1'"
		:aria-label="__('Current bill')"
	>
		<header class="flex items-center gap-1 border-b border-outline-gray-1 p-2">
			<RowButton variant="ghost" class="flex-1" @click="emit('customer')">
				<span class="lucide-user-round size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
				<span class="min-w-0 flex-1 truncate">{{ hasCustomer ? bill.customer_name : __('Walk-in customer') }}</span>
				<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
			</RowButton>
			<Button
				v-if="hasLines"
				theme="red"
				:variant="confirmingClear ? 'solid' : 'ghost'"
				:size="controlSize"
				:class="HIT_AREA"
				:icon="confirmingClear ? undefined : 'lucide-trash-2'"
				:label="confirmingClear ? __('Clear cart') : undefined"
				:tooltip="confirmingClear ? undefined : __('Clear cart')"
				:aria-label="__('Clear cart')"
				@click="clearCart"
			/>
		</header>

		<ContextMenu :options="menuOptions">
			<ul class="flex min-h-0 flex-1 flex-col gap-1.5 overflow-y-auto overscroll-contain p-2">
				<ListPhotoStrip
					v-if="!loading"
					:bill-name="bill.name || ''"
					:check-count="Object.keys(checkReasons).length"
					@view="emit('view-list-photo')"
				/>
				<li
					v-if="removedName"
					class="flex shrink-0 items-center justify-between gap-2 rounded-6 bg-surface-gray-2 py-1 pe-1 ps-3"
					role="status"
				>
					<span class="truncate text-base text-ink-gray-7">{{ __('{0} removed', [removedName]) }}</span>
					<Button
						variant="ghost"
						:size="controlSize"
						:class="HIT_AREA"
						icon-left="lucide-undo-2"
						:label="__('Undo')"
						@click="emit('undo-remove')"
					/>
				</li>
				<template v-if="loading">
					<li v-for="index in 3" :key="index" class="px-3 py-2"><Skeleton class="h-14 rounded-6" /></li>
				</template>
				<CartLine
					v-for="line in loading ? [] : bill.lines"
					:key="line.key"
					:line="line"
					:format-money="formatMoney"
					:flashed="flashedLine === line.key"
					:check-reason="checkReasons[line.key] ?? ''"
					@open="emit('open-line', $event)"
					@step="(stepLine, delta) => emit('step-line', stepLine, delta)"
					@menu="menuLine = $event"
					@remove="emit('remove-line', $event)"
				/>
				<li v-if="!loading && !hasLines && !removedName" class="m-auto flex w-full max-w-xs flex-col gap-2">
					<EmptyState icon="lucide-scan-barcode" :title="__('No items yet')" />
					<Button
						variant="subtle"
						size="lg"
						:class="KEYPAD_KEY"
						icon-left="lucide-mic"
						:label="__('Speak the order')"
						@click="emit('speak')"
					/>
					<Button
						variant="subtle"
						size="lg"
						:class="KEYPAD_KEY"
						icon-left="lucide-camera"
						:label="__('Photo of a list')"
						@click="photoInput?.open()"
					/>
					<PhotoInput ref="photoInput" @pick="emit('photo', $event)" />
				</li>
			</ul>
		</ContextMenu>

		<footer
			data-toast-above
			class="flex flex-col gap-3 border-t border-outline-gray-1 p-3"
			:class="embedded ? 'pb-[max(0.75rem,env(safe-area-inset-bottom))]' : ''"
		>
			<dl v-if="hasLines" class="flex flex-col gap-1 text-base">
				<DetailRow :label="__('Items')" tone="muted">{{ itemsText }}</DetailRow>
				<DetailRow :label="__('Subtotal')" tone="muted">{{ formatMoney(localSubtotal) }}</DetailRow>
				<DetailRow v-if="bill.discount_amount" :label="__('Discount')" tone="green">
					−{{ formatMoney(bill.discount_amount) }}
				</DetailRow>
				<DetailRow v-if="bill.tax_total" :label="__('Tax')" tone="muted">{{ formatMoney(bill.tax_total) }}</DetailRow>
				<DetailRow v-if="rounding" :label="__('Rounding')" tone="muted">{{ formatMoney(rounding) }}</DetailRow>
			</dl>

			<p
				v-if="saveProblem"
				class="flex items-center gap-1 text-sm text-ink-red-4"
				aria-live="polite"
			>
				<span class="lucide-cloud-off size-3.5" aria-hidden="true" />
				{{ saveProblem }}
				<Button
					v-if="saveState === 'error'"
					variant="ghost"
					:size="controlSize"
					:class="HIT_AREA"
					:label="__('Retry')"
					@click="emit('retry-save')"
				/>
				<Button
					v-if="saveState === 'conflict'"
					variant="ghost"
					:size="controlSize"
					:class="HIT_AREA"
					:label="__('Reload')"
					@click="emit('reload')"
				/>
			</p>

			<div v-if="hasLines" class="grid grid-cols-[1fr_1fr_auto] gap-2">
				<Button
					variant="subtle"
					:size="controlSize"
					:class="HIT_AREA"
					icon-left="lucide-pause"
					:aria-label="__('Hold')"
					:loading="holding"
					@click="emit('hold')"
				>
					<span class="[@media(max-width:379.98px)]:sr-only">{{ __('Hold') }}</span>
				</Button>
				<Button
					variant="subtle"
					:size="controlSize"
					:class="HIT_AREA"
					icon-left="lucide-printer"
					:aria-label="__('Estimate')"
					:loading="estimating"
					@click="emit('estimate')"
				>
					<span class="[@media(max-width:379.98px)]:sr-only">{{ __('Estimate') }}</span>
				</Button>
				<Button
					variant="subtle"
					:size="controlSize"
					:class="HIT_AREA"
					icon-left="lucide-layers"
					:aria-label="__('Held bills')"
					@click="emit('held-bills')"
				>
					<span class="[@media(max-width:379.98px)]:sr-only lg:max-xl:sr-only">
						{{ __('Held') }}
					</span>
					<template v-if="heldCount" #suffix>
						<Badge theme="gray" variant="subtle" :label="String(heldCount)" />
					</template>
				</Button>
			</div>

			<Button
				v-if="!hasLines"
				variant="subtle"
				size="lg"
				class="w-full"
				:class="KEYPAD_KEY"
				icon-left="lucide-layers"
				:disabled="!heldCount"
				@click="emit('held-bills')"
			>
				{{ __('Held bills') }}
				<template v-if="heldCount" #suffix>
					<Badge theme="gray" variant="subtle" :label="String(heldCount)" />
				</template>
			</Button>
			<Button
				v-else
				variant="solid"
				size="lg"
				class="w-full"
				:class="KEYPAD_KEY"
				:label="__('Pay {0}', [formatMoney(payableTotal)])"
				@click="emit('pay')"
			/>
		</footer>
	</section>
</template>
