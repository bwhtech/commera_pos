<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog } from 'frappe-ui'
import { __, useMethodAction } from '@commera/admin'
import { errorText } from '../shared/format'
import { isConflict } from '../shared/bill'
import { roundMoney, useAmountEntry, useKeypadKeys } from '../shared/keypad'
import AmountRow from './AmountRow.vue'
import Keypad from './Keypad.vue'
import ReceiptView from './ReceiptView.vue'
import SummaryBox from './SummaryBox.vue'
import { PAY, TAP_HEIGHT } from '../shared/sizes'

const props = defineProps({
	total: { type: Number, required: true },
	paymentModes: { type: Array, default: () => [] },
	formatMoney: { type: Function, required: true },
	save: { type: Function, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['paid', 'new-sale', 'outdated-shift', 'reload'])

const QUICK_CASH_STEPS = [50, 100, 500]
const payRequest = useMethodAction('commera_pos.api.bill.pay_bill', { quiet: true })
const entry = useAmountEntry()
const result = ref(null)
const paying = ref(false)
const payError = ref('')
const payConflict = computed(() => isConflict(payError.value))

const modes = computed(() =>
	[...props.paymentModes].sort((first, second) => second.is_default - first.is_default)
)
const required = computed(() => roundMoney(props.total))
const paidTotal = computed(() => roundMoney(sumOf(modes.value)))
const nonCashTotal = computed(() => roundMoney(sumOf(modes.value.filter((mode) => !isCash(mode)))))
const remaining = computed(() => roundMoney(required.value - paidTotal.value))
const change = computed(() => roundMoney(-remaining.value))
const blockReason = computed(() => {
	if (nonCashTotal.value > required.value) return __('Only cash can be more than the bill')
	if (remaining.value > 0) return __('{0} still to pay', [props.formatMoney(remaining.value)])
	return ''
})
const cashMode = computed(() => {
	const selected = modes.value.find((mode) => mode.mode_of_payment === entry.selected.value)
	return selected && isCash(selected) ? selected : modes.value.find(isCash)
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

watch(open, (isOpen) => {
	if (isOpen) return start()
	if (result.value) emit('new-sale')
})

function start() {
	result.value = null
	payError.value = ''
	entry.clear()
	const firstMode = modes.value[0]
	if (firstMode) entry.select(firstMode.mode_of_payment, required.value)
}

function selectMode(mode) {
	const name = mode.mode_of_payment
	if (entry.selected.value === name) return
	entry.select(name, entry.amountOf(name) ? undefined : Math.max(restFor(name), 0))
}

function payQuickCash(amount) {
	entry.select(cashMode.value.mode_of_payment, amount)
}

async function pay() {
	if (blockReason.value || paying.value) return
	paying.value = true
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
		emit('paid', result.value)
	} catch (error) {
		payError.value = errorText(error) || __('Payment failed. The bill is still open.')
		if (/outdated/i.test(payError.value)) emit('outdated-shift')
	} finally {
		paying.value = false
	}
}

function startNewSale() {
	open.value = false
}

function reload() {
	open.value = false
	emit('reload')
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

useKeypadKeys(() => open.value && !paying.value, {
	press: (key) => !result.value && entry.press(key),
	enter: () => (result.value ? startNewSale() : pay()),
})
</script>

<template>
	<Dialog
		v-model:open="open"
		:title="result ? __('Paid') : __('Payment')"
		size="4xl"
		:dismissible="!paying"
	>
		<ReceiptView v-if="result" :result="result" :format-money="formatMoney" @new-sale="startNewSale" />

		<div v-else class="grid gap-6 max-md:flex max-md:h-[calc(100dvh-11rem)] max-md:flex-col max-md:gap-3 md:grid-cols-[1fr_18rem]">
			<div class="flex min-w-0 flex-col gap-4 max-md:min-h-0 max-md:flex-1 max-md:gap-3">
				<div class="flex flex-col gap-4 max-md:-mx-1 max-md:min-h-0 max-md:flex-1 max-md:gap-3 max-md:overflow-y-auto max-md:overscroll-contain max-md:px-1">
					<SummaryBox :label="__('Total')">
						<span class="text-4xl font-semibold tabular-nums text-ink-gray-9 max-md:text-3xl">{{ formatMoney(required) }}</span>
					</SummaryBox>

					<div class="flex flex-col gap-2" role="group" :aria-label="__('Payment modes')">
						<AmountRow
							v-for="mode in modes"
							:key="mode.mode_of_payment"
							:label="mode.mode_of_payment"
							:amount="entry.entries[mode.mode_of_payment] ?? ''"
							:selected="entry.selected.value === mode.mode_of_payment"
							@select="selectMode(mode)"
						/>
					</div>

					<div v-if="quickCash.length" class="flex flex-wrap gap-2 max-md:-mx-1 max-md:flex-nowrap max-md:overflow-x-auto max-md:px-1">
						<Button
							v-for="option in quickCash"
							:key="option.amount"
							class="min-w-24 shrink-0 tabular-nums"
							:class="TAP_HEIGHT"
							:label="option.label"
							@click="payQuickCash(option.amount)"
						/>
					</div>
				</div>

				<dl class="mt-auto grid shrink-0 grid-cols-2 gap-3 max-md:grid-cols-1 max-md:gap-2">
					<div class="flex flex-col gap-0.5 rounded-6 border border-outline-gray-2 px-4 py-3 max-md:flex-row max-md:items-baseline max-md:justify-between max-md:py-2">
						<dt class="text-sm text-ink-gray-5">{{ __('Paid') }}</dt>
						<dd class="text-2xl font-semibold tabular-nums text-ink-gray-9 max-md:text-xl">{{ formatMoney(paidTotal) }}</dd>
					</div>
					<div
						class="flex flex-col gap-0.5 rounded-6 px-4 py-3 max-md:flex-row max-md:items-baseline max-md:justify-between max-md:py-2"
						:class="change > 0 ? 'bg-surface-green-2' : remaining > 0 ? 'bg-surface-amber-2' : 'bg-surface-gray-2'"
						aria-live="polite"
					>
						<dt class="text-sm text-ink-gray-6">{{ change > 0 ? __('Change') : __('Remaining') }}</dt>
						<dd
							class="text-2xl font-semibold tabular-nums max-md:text-xl"
							:class="change > 0 ? 'text-ink-green-7' : remaining > 0 ? 'text-ink-amber-8' : 'text-ink-gray-9'"
						>
							{{ formatMoney(change > 0 ? change : Math.max(remaining, 0)) }}
						</dd>
					</div>
				</dl>
			</div>

			<div class="flex shrink-0 flex-col gap-3">
				<Keypad @press="entry.press" />
				<p
					v-if="payError || blockReason"
					class="text-center text-base"
					:class="payError ? 'text-ink-red-6' : 'text-ink-gray-6'"
					role="alert"
				>
					{{ payError || blockReason }}
				</p>
				<Button v-if="payConflict" class="w-full" :class="TAP_HEIGHT" icon-left="lucide-refresh-cw" :label="__('Reload')" @click="reload" />
				<Button
					size="lg"
					variant="solid"
					class="mt-auto w-full text-lg"
					:class="PAY"
					:label="__('Pay {0}', [formatMoney(required)])"
					:disabled="Boolean(blockReason)"
					:loading="paying"
					@click="pay"
				/>
			</div>
		</div>
	</Dialog>
</template>
