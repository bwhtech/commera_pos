<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Skeleton, TextInput } from 'frappe-ui'
import { EmptyState, __, shortDate } from '@commera/admin'
import { itemCount } from '../shared/format'
import { HIT_AREA, useControlSize } from '../shared/sizes'
import EstimateView from './EstimateView.vue'
import ResponsiveSheet from './ResponsiveSheet.vue'
import RowButton from './RowButton.vue'

const props = defineProps({
	bills: { type: Array, default: () => [] },
	loading: { type: Boolean, default: false },
	discarding: { type: String, default: null },
	discardingAll: { type: Boolean, default: false },
	formatMoney: { type: Function, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const estimateName = defineModel('estimate', { type: String, default: null })
const emit = defineEmits(['resume', 'discard', 'discard-all'])

const controlSize = useControlSize()
const SEARCH_FROM = 10
const confirming = ref(null)
const confirmingAll = ref(false)
const search = ref('')
const title = computed(() => (estimateName.value ? __('Estimate') : __('Held bills')))
const shownBills = computed(() => {
	const text = search.value.trim().toLowerCase()
	if (!text) return props.bills
	return props.bills.filter((heldBill) =>
		[heldBill.customer_name, heldBill.name].some((value) => value?.toLowerCase().includes(text))
	)
})
watch(open, () => {
	confirming.value = null
	confirmingAll.value = false
	estimateName.value = null
	search.value = ''
})

function discard(name) {
	if (confirming.value !== name) {
		confirming.value = name
		return
	}
	confirming.value = null
	emit('discard', name)
}

function discardAll() {
	if (!confirmingAll.value) {
		confirmingAll.value = true
		return
	}
	confirmingAll.value = false
	emit('discard-all')
}

function heldAt(modified) {
	const date = new Date(modified.replace(' ', 'T'))
	const time = date.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })
	return date.toDateString() === new Date().toDateString() ? time : `${shortDate(modified)} ${time}`
}
</script>

<template>
	<ResponsiveSheet v-model:open="open" :title="title" size="2xl">
		<template #default="{ compact }">
			<div v-if="estimateName" class="flex flex-col gap-2">
				<Button
					class="self-start"
					variant="ghost"
					:size="controlSize"
					:class="HIT_AREA"
					icon-left="lucide-arrow-left"
					:label="__('Back')"
					@click="estimateName = null"
				/>
				<EstimateView :class="compact ? 'max-h-[calc(90dvh-9rem)]' : 'max-h-[70dvh]'" :bill-name="estimateName" />
			</div>
			<div v-else class="flex flex-col" :class="compact ? '' : 'max-h-[60dvh] overflow-y-auto overscroll-contain'">
				<template v-if="loading && !bills.length">
					<Skeleton v-for="index in 3" :key="index" class="mb-2 h-16 rounded-6" />
				</template>
				<EmptyState v-else-if="!bills.length" icon="lucide-layers" :title="__('No held bills')" />
				<TextInput
					v-if="bills.length > SEARCH_FROM"
					v-model="search"
					class="mb-1 [&_input::-webkit-search-cancel-button]:appearance-none"
					:size="controlSize"
					type="search"
					:placeholder="__('Search name or bill')"
					enterkeyhint="search"
					autocomplete="off"
				>
					<template #prefix>
						<span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" />
					</template>
				</TextInput>
				<EmptyState
					v-if="bills.length && !shownBills.length"
					icon="lucide-search"
					:title="__('No held bills match “{0}”', [search.trim()])"
				/>
				<div v-if="bills.length > 1 && !search.trim()" class="flex justify-end gap-2 pb-1">
					<Button
						v-if="confirmingAll"
						variant="subtle"
						:size="controlSize"
						:class="HIT_AREA"
						:label="__('Cancel')"
						@click="confirmingAll = false"
					/>
					<Button
						theme="red"
						:variant="confirmingAll ? 'solid' : 'ghost'"
						:size="controlSize"
						:class="HIT_AREA"
						:icon-left="confirmingAll ? undefined : 'lucide-trash-2'"
						:label="confirmingAll ? __('Discard {0} bills', [bills.length]) : __('Discard all')"
						:loading="discardingAll"
						@click="discardAll"
					/>
				</div>
				<ul v-if="shownBills.length" class="divide-y divide-outline-gray-1">
					<li v-for="heldBill in shownBills" :key="heldBill.name" class="flex items-center gap-2 py-2">
						<RowButton variant="ghost" class="flex-1 px-2" @click="emit('resume', heldBill.name)">
							<span class="flex min-w-0 flex-1 flex-col gap-0.5">
								<span class="flex items-start gap-3">
									<span class="line-clamp-2 min-w-0 flex-1 [overflow-wrap:anywhere]">{{ heldBill.customer_name || __('Walk-in customer') }}</span>
									<span class="shrink-0 whitespace-nowrap font-semibold tabular-nums text-ink-gray-9">
										{{ formatMoney(heldBill.grand_total) }}
									</span>
								</span>
								<span class="truncate text-sm font-normal tabular-nums text-ink-gray-5">
									{{ heldBill.name }} · {{ itemCount(heldBill.item_count) }} · {{ heldAt(heldBill.modified) }}
								</span>
							</span>
						</RowButton>
						<Button
							v-if="confirming !== heldBill.name"
							variant="subtle"
							:size="controlSize"
							:class="HIT_AREA"
							icon="lucide-printer"
							:aria-label="__('Print estimate')"
							@click="estimateName = heldBill.name"
						/>
						<Button
							v-if="confirming !== heldBill.name"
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
							theme="red"
							variant="solid"
							:size="controlSize"
							:class="HIT_AREA"
							:label="__('Discard')"
							:loading="discarding === heldBill.name"
							@click="discard(heldBill.name)"
						/>
					</li>
				</ul>
			</div>
		</template>
	</ResponsiveSheet>
</template>
