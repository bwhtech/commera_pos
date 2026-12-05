<script setup>
import { computed, ref } from 'vue'
import { Badge, Button, ContextMenu } from 'frappe-ui'
import { __ } from '@commera/admin'
import { formatQty } from '../shared/format'
import { PAY, TAP_HEIGHT, TAP_MIN_HEIGHT, TAP_SQUARE } from '../shared/sizes'
import CartLine from './CartLine.vue'
import DetailRow from './DetailRow.vue'

const props = defineProps({
	bill: { type: Object, required: true },
	payableTotal: { type: Number, default: 0 },
	localSubtotal: { type: Number, default: 0 },
	saveState: { type: String, default: 'saved' },
	heldCount: { type: Number, default: 0 },
	formatMoney: { type: Function, required: true },
	flashedLine: { type: String, default: null },
	holding: { type: Boolean, default: false },
	embedded: { type: Boolean, default: false },
	removedName: { type: String, default: null },
	allowRateChange: { type: Boolean, default: true },
})
const emit = defineEmits([
	'open-line',
	'step-line',
	'change-unit',
	'change-price',
	'remove-line',
	'swipe-remove-line',
	'undo-remove',
	'customer',
	'clear-customer',
	'hold',
	'held-bills',
	'pay',
	'retry-save',
	'reload',
])

const menuLine = ref(null)
const menuOptions = computed(() => {
	const line = menuLine.value
	if (!line) return []
	return [
		{ label: __('Change quantity'), icon: 'lucide-hash', onClick: () => emit('open-line', line) },
		{ label: __('Change unit'), icon: 'lucide-ruler', onClick: () => emit('change-unit', line) },
		...(props.allowRateChange
			? [{ label: __('Change price'), icon: 'lucide-tag', onClick: () => emit('change-price', line) }]
			: []),
		{ label: __('Remove'), icon: 'lucide-trash-2', theme: 'red', onClick: () => emit('remove-line', line) },
	]
})

const totalQty = computed(() => props.bill.lines.reduce((sum, line) => sum + line.qty, 0))
const hasLines = computed(() => props.bill.lines.length > 0)
const saveFailed = computed(() => ['error', 'conflict'].includes(props.saveState))
const saveLabel = computed(
	() =>
		({
			pending: __('Unsaved changes'),
			saving: __('Saving…'),
			error: __('Not saved'),
			conflict: __('Changed on another screen'),
		})[props.saveState] ?? (props.bill.name ? __('Saved') : '')
)
</script>

<template>
	<section
		class="flex min-h-0 flex-col overflow-hidden bg-surface-base"
		:class="embedded ? '' : 'rounded-6 border border-outline-gray-1'"
		:aria-label="__('Current bill')"
	>
		<header class="flex items-center gap-2 border-b border-outline-gray-1 p-2">
			<button
				type="button"
				class="flex min-w-0 flex-1 items-center gap-2 rounded-4 px-2 text-left touch-manipulation select-none [-webkit-tap-highlight-color:transparent] active:bg-surface-gray-2"
				:class="TAP_MIN_HEIGHT"
				@click="emit('customer')"
			>
				<span class="lucide-user-round size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
				<span class="truncate text-base font-medium text-ink-gray-9">
					{{ bill.is_walk_in || !bill.customer ? __('Walk-in customer') : bill.customer_name }}
				</span>
				<span class="lucide-chevron-down size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
			</button>
			<Button
				v-if="bill.customer && !bill.is_walk_in"
				variant="ghost"
				icon="lucide-x"
				:class="TAP_SQUARE"
				:aria-label="__('Clear customer')"
				@click="emit('clear-customer')"
			/>
		</header>

		<ContextMenu :options="menuOptions">
			<ul class="flex min-h-0 flex-1 flex-col gap-1.5 overflow-y-auto overscroll-contain p-2">
				<li
					v-if="removedName"
					class="flex shrink-0 items-center justify-between gap-2 rounded-6 bg-surface-gray-2 py-1 pe-1 ps-3"
					role="status"
				>
					<span class="truncate text-base text-ink-gray-7">{{ __('{0} removed', [removedName]) }}</span>
					<Button
						variant="ghost"
						:class="TAP_HEIGHT"
						icon-left="lucide-undo-2"
						:label="__('Undo')"
						@click="emit('undo-remove')"
					/>
				</li>
				<CartLine
					v-for="line in bill.lines"
					:key="line.key"
					:line="line"
					:format-money="formatMoney"
					:flashed="flashedLine === line.key"
					@open="emit('open-line', $event)"
					@step="(stepLine, delta) => emit('step-line', stepLine, delta)"
					@menu="menuLine = $event"
					@remove="emit('swipe-remove-line', $event)"
				/>
				<li
					v-if="!hasLines && !removedName"
					class="flex flex-1 flex-col items-center justify-center gap-2 p-6 text-center"
				>
					<span class="lucide-scan-barcode size-8 text-ink-gray-4" aria-hidden="true" />
					<span class="text-base font-medium text-ink-gray-7">{{ __('No items yet') }}</span>
				</li>
			</ul>
		</ContextMenu>

		<footer
			class="flex flex-col gap-3 border-t border-outline-gray-1 p-3"
			:class="embedded ? 'pb-[max(0.75rem,env(safe-area-inset-bottom))]' : ''"
		>
			<dl class="flex flex-col gap-1 text-base">
				<DetailRow :label="__('Items')" tone="muted">
					{{ bill.lines.length }} · {{ formatQty(totalQty) }} {{ __('qty') }}
				</DetailRow>
				<DetailRow :label="__('Subtotal')" tone="muted">{{ formatMoney(localSubtotal) }}</DetailRow>
				<DetailRow v-if="bill.discount_amount" :label="__('Discount')" tone="green">
					−{{ formatMoney(bill.discount_amount) }}
				</DetailRow>
				<DetailRow v-if="bill.tax_total" :label="__('Tax')" tone="muted">{{ formatMoney(bill.tax_total) }}</DetailRow>
			</dl>

			<div class="flex items-center justify-between gap-2">
				<span
					class="flex items-center gap-1 text-sm"
					:class="saveFailed ? 'text-ink-red-4' : 'text-ink-gray-5'"
					aria-live="polite"
				>
					<span v-if="saveFailed" class="lucide-cloud-off size-3.5" aria-hidden="true" />
					{{ saveLabel }}
					<Button
						v-if="saveState === 'error'"
						size="sm"
						variant="ghost"
						:label="__('Retry')"
						@click="emit('retry-save')"
					/>
					<Button
						v-if="saveState === 'conflict'"
						size="sm"
						variant="ghost"
						:label="__('Reload')"
						@click="emit('reload')"
					/>
				</span>
				<span class="flex items-center gap-1.5">
					<Badge v-if="bill.name" variant="outline" :label="bill.name" />
				</span>
			</div>

			<div class="grid grid-cols-2 gap-2">
				<Button
					variant="subtle"
					:class="TAP_HEIGHT"
					icon-left="lucide-pause"
					:label="__('Hold')"
					:disabled="!hasLines"
					:loading="holding"
					@click="emit('hold')"
				/>
				<Button variant="subtle" :class="TAP_HEIGHT" icon-left="lucide-layers" @click="emit('held-bills')">
					{{ __('Held bills') }}
					<template #suffix>
						<Badge v-if="heldCount" theme="blue" variant="solid" :label="String(heldCount)" />
					</template>
				</Button>
			</div>

			<Button
				size="lg"
				variant="solid"
				class="w-full"
				:class="PAY"
				:disabled="!hasLines"
				@click="emit('pay')"
			>
				<span class="flex items-center gap-3 text-lg font-semibold">
					<span>{{ __('Pay') }}</span>
					<span class="tabular-nums">{{ formatMoney(payableTotal) }}</span>
				</span>
			</Button>
		</footer>
	</section>
</template>
