<script setup>
import { computed, ref, watch } from 'vue'
import { Button, ErrorMessage } from 'frappe-ui'
import { __, useMethodAction } from '@commera/admin'
import { errorText } from '../shared/format'
import { isConflict } from '../shared/bill'
import { roundMoney, useAmountEntry, useKeypadKeys } from '../shared/keypad'
import { HIT_AREA, KEYPAD_KEY, useControlSize } from '../shared/sizes'
import AmountRow from './AmountRow.vue'
import Keypad from './Keypad.vue'
import ReceiptView from './ReceiptView.vue'
import SummaryBox from './SummaryBox.vue'

const props = defineProps({
	total: { type: Number, required: true },
	paymentModes: { type: Array, default: () => [] },
	formatMoney: { type: Function, required: true },
	save: { type: Function, required: true },
	phone: { type: Boolean, default: false },
	active: { type: Boolean, default: true },
})
const result = defineModel('result', { type: Object, default: null })
const emit = defineEmits(['new-sale', 'outdated-shift', 'reload', 'busy'])

const QUICK_CASH_STEPS = [50, 100, 500]
const TAP_GUARD_MS = 400
const controlSize = useControlSize()
const payRequest = useMethodAction('commera_pos.api.bill.pay_bill', { quiet: true })
const entry = useAmountEntry()
const paying = ref(false)
const payError = ref('')
const cashFollowsDue = ref(true)
const payConflict = computed(() => isConflict(payError.value))

const modes = computed(() =>
	[...props.paymentModes].sort((first, second) => second.is_default - first.is_default)
)
const required = computed(() => roundMoney(props.total))
const paidTotal = computed(() => roundMoney(sumOf(modes.value)))
const nonCashTotal = computed(() => roundMoney(sumOf(modes.value.filter((mode) => !isCash(mode)))))
const remaining = computed(() => roundMoney(required.value - paidTotal.value))
const change = computed(() => (nonCashTotal.value > required.value ? 0 : roundMoney(-remaining.value)))
const blockReason = computed(() => {
	if (nonCashTotal.value > required.value) return __('Only cash can be more than the bill')
	if (remaining.value > 0) return __('{0} still to pay', [props.formatMoney(remaining.value)])
	return ''
})
const firstCashMode = computed(() => modes.value.find(isCash) ?? null)
const cashMode = computed(() => {
	const selected = modes.value.find((mode) => mode.mode_of_payment === entry.selected.value)
	return selected && isCash(selected) ? selected : firstCashMode.value
})
const quickCash = computed(() => {
	if (!cashMode.value) return []
	const due = restFor(cashMode.value.mode_of_payment)
	if (due <= 0) return []
	const amounts = [due, ...QUICK_CASH_STEPS.map((step) => Math.ceil(due / step) * step)]
	return [...new Set(amounts)].map((amount, index) => ({
		amount,
		label: index === 0 ? __('Exact') : props.formatMoney(amount),
	}))
})

let shownAt = 0
watch(
	() => props.active,
	(active) => {
		if (active) shownAt = performance.now()
	},
	{ immediate: true }
)

start()

function start() {
	result.value = null
	payError.value = ''
	cashFollowsDue.value = true
	entry.clear()
	const firstMode = modes.value[0]
	if (firstMode) entry.select(firstMode.mode_of_payment, required.value)
}

function selectMode(mode) {
	const name = mode.mode_of_payment
	if (entry.selected.value === name) return
	entry.select(name, entry.amountOf(name) ? undefined : Math.max(restFor(name), 0))
}

function press(key) {
	if (result.value) return
	entry.press(key)
	const selected = modes.value.find((mode) => mode.mode_of_payment === entry.selected.value)
	if (!selected) return
	if (isCash(selected)) {
		cashFollowsDue.value = false
		return
	}
	fitCashToDue()
}

function fitCashToDue() {
	const cash = firstCashMode.value
	if (!cash) return
	const name = cash.mode_of_payment
	const due = Math.max(roundMoney(required.value - nonCashTotal.value), 0)
	if (cashFollowsDue.value || entry.amountOf(name) > due) entry.entries[name] = due ? String(due) : ''
}

function payQuickCash(amount) {
	cashFollowsDue.value = false
	entry.select(cashMode.value.mode_of_payment, amount)
}

// The Pay button opens under the finger that tapped the cart's Pay, so the second tap of a double tap lands on it.
function payFromTap() {
	if (performance.now() - shownAt < TAP_GUARD_MS) return
	pay()
}

async function pay() {
	if (blockReason.value || paying.value || payRequest.loading) return
	paying.value = true
	emit('busy', true)
	payError.value = ''
	try {
		const saved = await props.save()
		if (!saved) {
			payError.value = __('The bill could not be saved. Check the connection and try again.')
			return
		}
		result.value = await payRequest.submit({
			name: saved.name,
			modified: saved.modified,
			payments: modes.value
				.filter((mode) => entry.amountOf(mode.mode_of_payment) > 0)
				.map((mode) => ({
					mode_of_payment: mode.mode_of_payment,
					amount: entry.amountOf(mode.mode_of_payment),
				})),
		})
	} catch (error) {
		payError.value = errorText(error) || __('Payment failed. The bill is still open.')
		if (/outdated/i.test(payError.value)) emit('outdated-shift')
	} finally {
		paying.value = false
		emit('busy', false)
	}
}

function amountText(name) {
	return entry.entries[name] ? props.formatMoney(entry.amountOf(name)) : ''
}

function sumOf(modeList) {
	return modeList.reduce((sum, mode) => sum + entry.amountOf(mode.mode_of_payment), 0)
}

function restFor(name) {
	return roundMoney(required.value - (paidTotal.value - entry.amountOf(name)))
}

function isCash(mode) {
	return mode.type === 'Cash'
}

useKeypadKeys(() => props.active && !paying.value, {
	press,
	enter: () => (result.value ? emit('new-sale') : pay()),
})
</script>

<template>
	<ReceiptView v-if="result" :result="result" :format-money="formatMoney" @new-sale="emit('new-sale')" />

	<div v-else-if="phone" class="flex flex-col gap-3">
		<SummaryBox :label="__('Total')" class="py-2">
			<span class="text-2xl font-semibold tabular-nums text-ink-gray-9">{{ formatMoney(required) }}</span>
		</SummaryBox>

		<div class="flex flex-col gap-2" role="group" :aria-label="__('Payment modes')">
			<AmountRow
				v-for="mode in modes"
				:key="mode.mode_of_payment"
				:label="mode.mode_of_payment"
				:amount="amountText(mode.mode_of_payment)"
				:placeholder="formatMoney(0)"
				:selected="entry.selected.value === mode.mode_of_payment"
				@select="selectMode(mode)"
			/>
		</div>

		<div v-if="quickCash.length" class="-mx-4 flex gap-2 overflow-x-auto px-4 [scrollbar-width:none]">
			<Button
				v-for="option in quickCash"
				:key="option.amount"
				variant="subtle"
				:size="controlSize"
				class="shrink-0 tabular-nums"
				:class="HIT_AREA"
				:label="option.label"
				@click="payQuickCash(option.amount)"
			/>
		</div>

		<div class="flex items-baseline justify-between gap-3 px-1 text-base" aria-live="polite">
			<span class="text-ink-gray-6">
				{{ __('Paid') }}
				<span class="font-semibold tabular-nums text-ink-gray-9">{{ formatMoney(paidTotal) }}</span>
			</span>
			<span
				class="rounded-4 px-2 py-0.5"
				:class="
					change > 0
						? 'bg-surface-green-2 text-ink-green-7'
						: remaining > 0
							? 'bg-surface-amber-2 text-ink-amber-8'
							: 'text-ink-gray-6'
				"
			>
				{{ change > 0 ? __('Change') : __('Remaining') }}
				<span class="font-semibold tabular-nums">{{ formatMoney(change > 0 ? change : Math.max(remaining, 0)) }}</span>
			</span>
		</div>

		<Keypad @press="press" />
		<ErrorMessage v-if="payError || nonCashTotal > required" :message="payError || blockReason" />
		<Button
			v-if="payConflict"
			variant="subtle"
			:size="controlSize"
			:class="HIT_AREA"
			icon-left="lucide-refresh-cw"
			:label="__('Reload')"
			@click="emit('reload')"
		/>
		<div class="sticky bottom-0 -mx-3 -mb-3 bg-surface-base px-3 pb-3 pt-1">
			<Button
				variant="solid"
				size="lg"
				class="w-full"
				:class="KEYPAD_KEY"
				:label="__('Pay {0}', [formatMoney(required)])"
				:disabled="Boolean(blockReason)"
				:loading="paying"
				@click="payFromTap"
			/>
		</div>
	</div>

	<div v-else class="grid gap-6 md:grid-cols-[1fr_18rem]">
		<div class="flex min-w-0 flex-col gap-4">
			<SummaryBox :label="__('Total')">
				<span class="text-4xl font-semibold tabular-nums text-ink-gray-9">{{ formatMoney(required) }}</span>
			</SummaryBox>

			<div class="flex flex-col gap-2" role="group" :aria-label="__('Payment modes')">
				<AmountRow
					v-for="mode in modes"
					:key="mode.mode_of_payment"
					:label="mode.mode_of_payment"
					:amount="amountText(mode.mode_of_payment)"
					:placeholder="formatMoney(0)"
					:selected="entry.selected.value === mode.mode_of_payment"
					@select="selectMode(mode)"
				/>
			</div>

			<div v-if="quickCash.length" class="flex flex-wrap gap-2">
				<Button
					v-for="option in quickCash"
					:key="option.amount"
					variant="subtle"
					:size="controlSize"
					class="min-w-24 shrink-0 tabular-nums"
					:class="HIT_AREA"
					:label="option.label"
					@click="payQuickCash(option.amount)"
				/>
			</div>

			<dl class="mt-auto grid grid-cols-2 gap-3">
				<div class="flex flex-col gap-0.5 rounded-6 bg-surface-gray-2 px-4 py-3">
					<dt class="text-sm text-ink-gray-6">{{ __('Paid') }}</dt>
					<dd class="text-2xl font-semibold tabular-nums text-ink-gray-9">{{ formatMoney(paidTotal) }}</dd>
				</div>
				<div
					class="flex flex-col gap-0.5 rounded-6 px-4 py-3"
					:class="change > 0 ? 'bg-surface-green-2' : remaining > 0 ? 'bg-surface-amber-2' : 'bg-surface-gray-2'"
					aria-live="polite"
				>
					<dt class="text-sm text-ink-gray-6">{{ change > 0 ? __('Change') : __('Remaining') }}</dt>
					<dd
						class="text-2xl font-semibold tabular-nums"
						:class="change > 0 ? 'text-ink-green-7' : remaining > 0 ? 'text-ink-amber-8' : 'text-ink-gray-9'"
					>
						{{ formatMoney(change > 0 ? change : Math.max(remaining, 0)) }}
					</dd>
				</div>
			</dl>
		</div>

		<div class="flex flex-col gap-3">
			<Keypad @press="press" />
			<ErrorMessage v-if="payError" :message="payError" />
			<p v-else-if="blockReason" class="text-center text-base text-ink-gray-6">{{ blockReason }}</p>
			<Button
				v-if="payConflict"
				variant="subtle"
				:size="controlSize"
				:class="HIT_AREA"
				icon-left="lucide-refresh-cw"
				:label="__('Reload')"
				@click="emit('reload')"
			/>
			<Button
				variant="solid"
				size="lg"
				class="mt-auto w-full"
				:class="KEYPAD_KEY"
				:label="__('Pay {0}', [formatMoney(required)])"
				:disabled="Boolean(blockReason)"
				:loading="paying"
				autofocus
				@click="payFromTap"
			/>
		</div>
	</div>
</template>
