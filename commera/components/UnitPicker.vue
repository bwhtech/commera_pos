<script setup>
import { Dialog } from 'frappe-ui'
import { __ } from '@commera/admin'

defineProps({
	title: { type: String, default: '' },
	units: { type: Array, default: () => [] },
	selected: { type: String, default: null },
	formatMoney: { type: Function, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['pick'])

function pick(unit) {
	emit('pick', unit.uom)
	open.value = false
}
</script>

<template>
	<Dialog v-model:open="open" :title="title || __('Choose a unit')" size="sm">
		<ul class="flex flex-col gap-2">
			<li v-for="unit in units" :key="unit.uom">
				<button
					type="button"
					class="flex min-h-14 w-full items-center justify-between gap-3 rounded-5 border px-4 text-left touch-manipulation select-none [-webkit-tap-highlight-color:transparent] active:bg-surface-gray-2"
					:class="unit.uom === selected ? 'border-outline-gray-5 bg-surface-gray-1' : 'border-outline-gray-2'"
					@click="pick(unit)"
				>
					<span class="flex flex-col">
						<span class="text-base font-medium text-ink-gray-9">{{ unit.uom }}</span>
						<span v-if="unit.conversion_factor !== 1" class="text-sm text-ink-gray-5">
							{{ __('{0} per unit', [unit.conversion_factor]) }}
						</span>
					</span>
					<span class="flex items-center gap-2 text-base font-semibold tabular-nums text-ink-gray-9">
						{{ formatMoney(unit.rate) }}
						<span
							v-if="unit.uom === selected"
							class="lucide-check size-4 text-ink-gray-7"
							:aria-label="__('Last used')"
						/>
					</span>
				</button>
			</li>
		</ul>
	</Dialog>
</template>
