<script setup>
import { __ } from '@commera/admin'
import { formatQty } from '../shared/format'
import RowButton from './RowButton.vue'

defineProps({
	units: { type: Array, default: () => [] },
	stockUom: { type: String, default: '' },
	formatMoney: { type: Function, required: true },
})
const emit = defineEmits(['pick'])
</script>

<template>
	<ul class="flex flex-col gap-2" :aria-label="__('Choose a unit')">
		<li v-for="unit in units" :key="unit.uom">
			<RowButton @click="emit('pick', unit.uom)">
				<span class="flex min-w-0 flex-1 flex-col">
					<span class="[overflow-wrap:anywhere]">{{ unit.uom }}</span>
					<span
						v-if="unit.conversion_factor !== 1 && stockUom"
						class="text-sm font-normal text-ink-gray-5 [overflow-wrap:anywhere]"
					>
						{{ formatQty(unit.conversion_factor) }} {{ stockUom }}
					</span>
				</span>
				<span class="shrink-0 whitespace-nowrap tabular-nums">{{ formatMoney(unit.rate) }}</span>
			</RowButton>
		</li>
	</ul>
</template>
