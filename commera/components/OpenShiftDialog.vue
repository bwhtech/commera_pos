<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog } from 'frappe-ui'
import { __, useMethodAction } from '@commera/admin'
import { errorText } from '../shared/format'
import { useAmountEntry, useKeypadKeys } from '../shared/keypad'
import AmountRow from './AmountRow.vue'
import Keypad from './Keypad.vue'
import { PAY } from '../shared/sizes'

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
	<Dialog v-model:open="open" :title="__('Open shift')" size="2xl" :dismissible="!openRequest.loading">
		<div class="grid gap-6 max-md:gap-4 md:grid-cols-[1fr_16rem]">
			<div class="flex min-w-0 flex-col gap-3">
				<p class="text-base text-ink-gray-6">{{ __('Cash in the drawer') }}</p>
				<AmountRow
					v-for="mode in cashModes"
					:key="mode.mode_of_payment"
					:label="mode.mode_of_payment"
					:amount="entry.entries[mode.mode_of_payment] ?? ''"
					:selected="entry.selected.value === mode.mode_of_payment"
					@select="entry.select(mode.mode_of_payment)"
				/>
				<div class="mt-auto flex items-baseline justify-between gap-3 rounded-6 bg-surface-gray-2 px-4 py-3">
					<span class="text-base text-ink-gray-6">{{ __('Opening cash') }}</span>
					<span class="text-2xl font-semibold tabular-nums text-ink-gray-9">
						{{ formatMoney(openingTotal) }}
					</span>
				</div>
			</div>
			<div class="flex flex-col gap-3">
				<Keypad @press="entry.press" />
				<p v-if="openError" class="text-center text-base text-ink-red-6" role="alert">{{ openError }}</p>
				<Button
					size="lg"
					variant="solid"
					class="mt-auto w-full text-lg"
					:class="PAY"
					:label="__('Open shift')"
					:loading="openRequest.loading"
					@click="openShift"
				/>
			</div>
		</div>
	</Dialog>
</template>
