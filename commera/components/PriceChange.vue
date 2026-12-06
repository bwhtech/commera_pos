<script setup>
import { computed } from 'vue'
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { useKeypadKeys, useNumberEntry } from '../shared/keypad'
import { HIT_AREA, KEYPAD_KEY, useControlSize } from '../shared/sizes'
import Keypad from './Keypad.vue'
import SummaryBox from './SummaryBox.vue'

const props = defineProps({
	line: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
	active: { type: Boolean, default: true },
})
const emit = defineEmits(['apply'])
const controlSize = useControlSize()

const { value: entry, set: setEntry, press } = useNumberEntry(() => ({ maxDecimals: 2, maxIntegerDigits: 7 }))
setEntry(String(props.line.rate))

const currencySymbol = computed(() => props.formatMoney(0).replace(/[\d.,\s]/g, ''))
const isValid = computed(() => entry.value !== '' && entry.value !== '.')
const rateNumber = computed(() => Number(entry.value) || 0)

function apply() {
	if (!isValid.value) return
	const isListPrice = Math.abs(rateNumber.value - props.line.price_list_rate) < 0.0001
	emit('apply', isListPrice ? null : rateNumber.value)
}

useKeypadKeys(() => props.active, { press, enter: apply })
</script>

<template>
	<div class="flex flex-col gap-3">
		<SummaryBox>
			<template #label>
				<span class="flex min-w-0 flex-col">
					<span class="text-3xl font-semibold tabular-nums text-ink-gray-9">
						<span class="text-lg font-normal text-ink-gray-5">{{ currencySymbol }}</span>
						{{ entry || '0' }}
					</span>
					<span class="text-sm text-ink-gray-5 [overflow-wrap:anywhere]">
						{{ __('per {0}', [line.uom]) }}
					</span>
				</span>
			</template>
			<span class="min-w-0 text-right text-base tabular-nums text-ink-gray-6 [overflow-wrap:anywhere]">
				= {{ formatMoney(rateNumber * line.qty) }}
			</span>
		</SummaryBox>
		<p class="text-sm text-ink-gray-5">
			{{ __('List price {0}', [formatMoney(line.price_list_rate)]) }} / {{ line.uom }}
		</p>
		<Keypad allow-decimals @press="press" />
		<Button
			variant="solid"
			size="lg"
			class="w-full"
			:class="KEYPAD_KEY"
			:label="__('Apply')"
			:disabled="!isValid"
			@click="apply"
		/>
		<Button
			class="w-full"
			:class="HIT_AREA"
			variant="subtle"
			:size="controlSize"
			:label="__('Use list price')"
			:disabled="line.override_rate == null"
			@click="emit('apply', null)"
		/>
	</div>
</template>
