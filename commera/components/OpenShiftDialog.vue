<script setup>
import { computed, ref, watch } from 'vue'
import { Button, ErrorMessage } from 'frappe-ui'
import { __, useMethodAction } from '@commera/admin'
import { errorText } from '../shared/format'
import { useAmountEntry, useKeypadKeys } from '../shared/keypad'
import AmountRow from './AmountRow.vue'
import Keypad from './Keypad.vue'
import { KEYPAD_KEY } from '../shared/sizes'
import ResponsiveSheet from './ResponsiveSheet.vue'
import SummaryBox from './SummaryBox.vue'

const props = defineProps({
	paymentModes: { type: Array, default: () => [] },
	formatMoney: { type: Function, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['opened'])

const openRequest = useMethodAction('commera_pos.api.shift.open_shift', { quiet: true })
const entry = useAmountEntry()
const openError = ref('')

const cashModes = computed(() => props.paymentModes.filter((mode) => mode.type === 'Cash'))
const openingTotal = computed(() =>
	cashModes.value.reduce((sum, mode) => sum + entry.amountOf(mode.mode_of_payment), 0)
)

watch(open, (isOpen) => {
	if (!isOpen) return
	openError.value = ''
	entry.clear()
	if (cashModes.value[0]) entry.select(cashModes.value[0].mode_of_payment)
})

async function openShift() {
	if (openRequest.loading) return
	openError.value = ''
	try {
		const shift = await openRequest.submit({
			balances: cashModes.value.map((mode) => ({
				mode_of_payment: mode.mode_of_payment,
				amount: entry.amountOf(mode.mode_of_payment),
			})),
		})
		open.value = false
		emit('opened', shift)
	} catch (error) {
		openError.value = errorText(error) || __('The shift could not be opened.')
	}
}

useKeypadKeys(() => open.value && !openRequest.loading, { press: entry.press, enter: openShift })
</script>

<template>
	<ResponsiveSheet
		v-model:open="open"
		:title="__('Open shift')"
		size="2xl"
		:dismissible="!openRequest.loading"
	>
		<AmountRow
			v-for="mode in cashModes"
			:key="mode.mode_of_payment"
			:label="mode.mode_of_payment"
			:amount="entry.entries[mode.mode_of_payment] ? formatMoney(entry.amountOf(mode.mode_of_payment)) : ''"
			:placeholder="formatMoney(0)"
			:selected="entry.selected.value === mode.mode_of_payment"
			@select="entry.select(mode.mode_of_payment)"
		/>
		<SummaryBox class="mt-auto" :label="__('Opening cash')">
			<span class="text-2xl font-semibold tabular-nums text-ink-gray-9">
				{{ formatMoney(openingTotal) }}
			</span>
		</SummaryBox>
		<template #actions>
			<Keypad @press="entry.press" />
			<ErrorMessage v-if="openError" :message="openError" />
			<Button
				size="lg"
				variant="solid"
				class="mt-auto w-full"
				:class="KEYPAD_KEY"
				:label="__('Open shift')"
				:loading="openRequest.loading"
				@click="openShift"
			/>
		</template>
	</ResponsiveSheet>
</template>
