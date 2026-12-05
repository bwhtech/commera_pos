<script setup>
import { ref, watch } from 'vue'
import { Button, Dialog, Skeleton } from 'frappe-ui'
import { EmptyState, __, shortDate } from '@commera/admin'

defineProps({
	bills: { type: Array, default: () => [] },
	loading: { type: Boolean, default: false },
	discarding: { type: String, default: null },
	formatMoney: { type: Function, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['resume', 'discard'])

const confirming = ref(null)
watch(open, () => (confirming.value = null))

function discard(name) {
	if (confirming.value !== name) {
		confirming.value = name
		return
	}
	confirming.value = null
	emit('discard', name)
}

function timeOf(modified) {
	return new Date(modified.replace(' ', 'T')).toLocaleTimeString(undefined, {
		hour: 'numeric',
		minute: '2-digit',
	})
}
</script>

<template>
	<Dialog v-model:open="open" :title="__('Held bills')" size="2xl">
		<div class="flex max-h-[60dvh] flex-col overflow-y-auto overscroll-contain">
			<template v-if="loading && !bills.length">
				<Skeleton v-for="index in 3" :key="index" class="mb-2 h-16 rounded-5" />
			</template>
			<EmptyState
				v-else-if="!bills.length"
				icon="lucide-layers"
				:title="__('No held bills')"
				:description="__('Bills you hold show here so you can finish them later.')"
			/>
			<ul v-else class="divide-y divide-outline-gray-1">
				<li v-for="heldBill in bills" :key="heldBill.name" class="flex items-center gap-3 py-2">
					<button
						type="button"
						class="flex min-h-14 min-w-0 flex-1 items-center gap-3 rounded-4 px-2 text-left touch-manipulation active:bg-surface-gray-2"
						@click="emit('resume', heldBill.name)"
					>
						<span class="flex min-w-0 flex-1 flex-col">
							<span class="truncate text-base font-medium text-ink-gray-9">
								{{ heldBill.customer_name || __('Walk-in customer') }}
							</span>
							<span class="truncate text-sm tabular-nums text-ink-gray-5">
								{{ __('{0} items', [heldBill.item_count]) }} · {{ shortDate(heldBill.modified) }}
								{{ timeOf(heldBill.modified) }} · {{ heldBill.name }}
							</span>
						</span>
						<span class="text-base font-semibold tabular-nums text-ink-gray-9">
							{{ formatMoney(heldBill.grand_total) }}
						</span>
					</button>
					<Button
						size="lg"
						class="h-11"
						:theme="confirming === heldBill.name ? 'red' : 'gray'"
						:variant="confirming === heldBill.name ? 'solid' : 'subtle'"
						:icon-left="confirming === heldBill.name ? undefined : 'lucide-trash-2'"
						:label="confirming === heldBill.name ? __('Confirm discard') : __('Discard')"
						:loading="discarding === heldBill.name"
						@click="discard(heldBill.name)"
					/>
					<Button
						size="lg"
						variant="solid"
						class="h-11"
						:label="__('Resume')"
						@click="emit('resume', heldBill.name)"
					/>
				</li>
			</ul>
		</div>
	</Dialog>
</template>
