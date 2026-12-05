<script setup>
import { computed, ref, watch } from 'vue'
import { BottomSheet, Button, Dialog, Skeleton } from 'frappe-ui'
import { EmptyState, __, shortDate } from '@commera/admin'
import { itemCount } from '../shared/format'
import { FILL_LABEL, HIT_AREA, useControlSize } from '../shared/sizes'
import EstimateView from './EstimateView.vue'

defineProps({
	bills: { type: Array, default: () => [] },
	loading: { type: Boolean, default: false },
	discarding: { type: String, default: null },
	formatMoney: { type: Function, required: true },
	asSheet: { type: Boolean, default: false },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['resume', 'discard'])

const controlSize = useControlSize()
const confirming = ref(null)
const estimateName = ref(null)
const title = computed(() => (estimateName.value ? __('Estimate {0}', [estimateName.value]) : __('Held bills')))
watch(open, () => {
	confirming.value = null
	estimateName.value = null
})

function discard(name) {
	if (confirming.value !== name) {
		confirming.value = name
		return
	}
	confirming.value = null
	emit('discard', name)
}

function heldAt(modified) {
	const date = new Date(modified.replace(' ', 'T'))
	const time = date.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })
	return date.toDateString() === new Date().toDateString() ? time : `${shortDate(modified)} ${time}`
}
</script>

<template>
	<component
		:is="asSheet ? BottomSheet : Dialog"
		v-model:open="open"
		:title="title"
		v-bind="asSheet ? {} : { size: '2xl' }"
	>
		<div
			v-if="estimateName"
			class="flex flex-col gap-2"
			:class="asSheet ? 'px-4 pb-[max(1rem,env(safe-area-inset-bottom))]' : ''"
		>
			<Button
				class="self-start"
				variant="ghost"
				:size="controlSize"
				:class="HIT_AREA"
				icon-left="lucide-arrow-left"
				:label="__('Back')"
				@click="estimateName = null"
			/>
			<EstimateView
				:class="asSheet ? 'h-[calc(90dvh-9rem)]' : 'h-[min(36rem,70dvh)]'"
				:bill-name="estimateName"
			/>
		</div>
		<div
			v-else
			class="flex flex-col"
			:class="
				asSheet
					? 'px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))]'
					: 'max-h-[60dvh] overflow-y-auto overscroll-contain'
			"
		>
			<template v-if="loading && !bills.length">
				<Skeleton v-for="index in 3" :key="index" class="mb-2 h-16 rounded-6" />
			</template>
			<EmptyState
				v-else-if="!bills.length"
				icon="lucide-layers"
				:title="__('No held bills')"
			/>
			<ul v-else class="divide-y divide-outline-gray-1">
				<li
					v-for="heldBill in bills"
					:key="heldBill.name"
					class="flex items-center gap-3 py-2 max-sm:gap-2"
				>
					<Button
						:class="FILL_LABEL"
						variant="ghost"
						size="lg"
						class="h-auto min-h-14 min-w-0 flex-1 px-2 py-1.5"
						@click="emit('resume', heldBill.name)"
					>
						<span class="flex w-full min-w-0 flex-col gap-0.5 text-left">
							<span class="flex items-center gap-3">
								<span class="min-w-0 flex-1 truncate">{{ heldBill.customer_name || __('Walk-in customer') }}</span>
								<span class="shrink-0 font-semibold tabular-nums text-ink-gray-9">
									{{ formatMoney(heldBill.grand_total) }}
								</span>
							</span>
							<span class="truncate text-xs font-normal tabular-nums text-ink-gray-5">
								{{ heldBill.name }} · {{ itemCount(heldBill.item_count) }} · {{ heldAt(heldBill.modified) }}
							</span>
						</span>
					</Button>
					<div class="flex shrink-0 gap-2">
						<Button
							variant="subtle"
							:size="controlSize"
							:class="HIT_AREA"
							icon="lucide-printer"
							:aria-label="__('Print estimate')"
							@click="estimateName = heldBill.name"
						/>
						<Button
							v-if="asSheet && confirming !== heldBill.name"
							variant="subtle"
							:size="controlSize"
							:class="HIT_AREA"
							icon="lucide-trash-2"
							:aria-label="__('Discard')"
							:loading="discarding === heldBill.name"
							@click="discard(heldBill.name)"
						/>
						<Button
							v-else
							:size="controlSize"
							:class="HIT_AREA"
							:theme="confirming === heldBill.name ? 'red' : 'gray'"
							:variant="confirming === heldBill.name ? 'solid' : 'ghost'"
							:icon-left="confirming === heldBill.name ? undefined : 'lucide-trash-2'"
							:label="confirming === heldBill.name ? __('Confirm discard') : __('Discard')"
							:loading="discarding === heldBill.name"
							@click="discard(heldBill.name)"
						/>
						<Button
							v-if="!asSheet"
							variant="subtle"
							:size="controlSize"
							:class="HIT_AREA"
							:label="__('Resume')"
							@click="emit('resume', heldBill.name)"
						/>
					</div>
				</li>
			</ul>
		</div>
	</component>
</template>
