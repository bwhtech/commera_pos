<script setup>
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { formatQty } from '../shared/format'
import { FILL_LABEL, HIT_AREA } from '../shared/sizes'

defineProps({
	units: { type: Array, default: () => [] },
	selected: { type: String, default: null },
	stockUom: { type: String, default: '' },
	formatMoney: { type: Function, required: true },
})
const emit = defineEmits(['pick'])
</script>

<template>
	<ul class="flex flex-col gap-2" :aria-label="__('Choose a unit')">
		<li v-for="unit in units" :key="unit.uom">
			<Button
				size="lg"
				class="w-full"
				:class="[HIT_AREA, FILL_LABEL]"
				:variant="unit.uom === selected ? 'subtle' : 'outline'"
				:aria-pressed="unit.uom === selected"
				@click="emit('pick', unit.uom)"
			>
				<span class="flex w-full items-center justify-between gap-3">
					<span class="flex min-w-0 items-baseline gap-2">
						<span class="truncate">{{ unit.uom }}</span>
						<span
							v-if="unit.conversion_factor !== 1 && stockUom"
							class="shrink-0 text-sm font-normal text-ink-gray-5"
						>
							{{ formatQty(unit.conversion_factor) }} {{ stockUom }}
						</span>
					</span>
					<span class="flex shrink-0 items-center gap-2 tabular-nums">
						{{ formatMoney(unit.rate) }}
						<span v-if="unit.uom === selected" class="lucide-check size-4" aria-hidden="true" />
					</span>
				</span>
			</Button>
		</li>
	</ul>
</template>
