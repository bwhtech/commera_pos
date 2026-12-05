<script setup>
import { computed, ref } from 'vue'
import { Badge, Button, ContextMenu } from 'frappe-ui'
import { EmptyState, __ } from '@commera/admin'
import { formatQty, itemCount } from '../shared/format'
import { FILL_LABEL, HIT_AREA, KEYPAD_KEY, useControlSize } from '../shared/sizes'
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
	'swipe-remove-line',
	'undo-remove',
	'customer',
	'clear-customer',
	'hold',
	'estimate',
	'held-bills',
	'pay',
	'retry-save',
	'reload',
])

const controlSize = useControlSize()
const menuLine = ref(null)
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
	if (Math.abs(totalQty.value - count) < 0.0005) return itemCount(count)
	return __('{0} · {1} qty', [itemCount(count), formatQty(totalQty.value)])
})
const saveFailed = computed(() => ['error', 'conflict'].includes(props.saveState))
const saveLabel = computed(
	() =>
		({
			error: __('Not saved'),
			conflict: __('Changed on another screen'),
		})[props.saveState] ?? ''
)
</script>

<template>
	<section
		class="flex min-h-0 flex-col overflow-hidden bg-surface-base"
		:class="embedded ? '' : 'rounded-6 border border-outline-gray-1'"
		:aria-label="__('Current bill')"
	>
		<header class="flex items-center gap-1 border-b border-outline-gray-1 p-2">
			<Button
				variant="ghost"
				:size="controlSize"
				class="min-w-0 flex-1"
				:class="[HIT_AREA, FILL_LABEL]"
				icon-left="lucide-user-round"
				icon-right="lucide-chevron-right"
				@click="emit('customer')"
			>
				<span class="block w-full truncate text-left">
					{{ hasCustomer ? bill.customer_name : __('Walk-in customer') }}
				</span>
			</Button>
			<Button
				v-if="hasCustomer"
				variant="ghost"
				:size="controlSize"
				:class="HIT_AREA"
				icon="lucide-x"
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
						:size="controlSize"
						:class="HIT_AREA"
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
				<li v-if="!hasLines && !removedName" class="m-auto">
					<EmptyState icon="lucide-scan-barcode" :title="__('No items yet')" />
				</li>
			</ul>
		</ContextMenu>

		<footer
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
			</dl>

			<p
				v-if="saveFailed"
				class="flex items-center gap-1 text-sm text-ink-red-4"
				aria-live="polite"
			>
				<span class="lucide-cloud-off size-3.5" aria-hidden="true" />
				{{ saveLabel }}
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
					:label="__('Hold')"
					:loading="holding"
					@click="emit('hold')"
				/>
				<Button
					variant="subtle"
					:size="controlSize"
					:class="HIT_AREA"
					icon-left="lucide-printer"
					:label="__('Estimate')"
					:loading="estimating"
					@click="emit('estimate')"
				/>
				<Button
					variant="subtle"
					:size="controlSize"
					:class="HIT_AREA"
					icon-left="lucide-layers"
					:aria-label="__('Held bills')"
					@click="emit('held-bills')"
				>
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
