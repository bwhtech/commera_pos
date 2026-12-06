<script setup>
import { computed, ref, watch } from 'vue'
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { useBill } from '../shared/bill'
import { formatQty } from '../shared/format'
import { useSwipeReveal } from '../shared/gestures'
import { usePhone } from '../shared/layout'
import { HIT_AREA, useControlSize } from '../shared/sizes'

const props = defineProps({
	line: { type: Object, required: true },
	formatMoney: { type: Function, required: true },
	flashed: { type: Boolean, default: false },
	checkReason: { type: String, default: '' },
})
const emit = defineEmits(['open', 'step', 'menu', 'remove'])

const { voiceLines, voiceArrivals, takeVoiceArrival } = useBill()
const phone = usePhone()
const controlSize = useControlSize()
const content = ref(null)
const swipe = useSwipeReveal(content, { onCommit: () => emit('remove', props.line) })

const item = ref(null)
const sweep = ref(null)
const EASE_OUT = 'cubic-bezier(0.23, 1, 0.32, 1)'

// Plays once when a voice order lands: the lines arrive 60 ms apart with one soft sweep, never again.
watch(
	() => voiceArrivals[props.line.key],
	(arrivalOrder) => {
		if (arrivalOrder == null || !item.value) return
		takeVoiceArrival(props.line.key)
		if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
		const delay = arrivalOrder * 60
		item.value.animate(
			[
				{ opacity: 0, transform: 'translateY(6px)' },
				{ opacity: 1, transform: 'none' },
			],
			{ duration: 320, delay, easing: EASE_OUT, fill: 'backwards' },
		)
		sweep.value?.animate([{ transform: 'translateX(-100%)' }, { transform: 'translateX(100%)' }], {
			duration: 900,
			delay: delay + 200,
			easing: EASE_OUT,
		})
	},
	{ immediate: true, flush: 'post' },
)

const isOverride = computed(() => props.line.override_rate != null)
const removesOnMinus = computed(() => props.line.qty <= 1)
</script>

<template>
	<li
		ref="item"
		class="relative shrink-0 touch-pan-y overflow-hidden rounded-6"
		data-cart-line
		@contextmenu="emit('menu', line)"
	>
		<div class="absolute inset-y-0 end-0 flex w-[5.5rem] p-1">
			<Button
				theme="red"
				variant="solid"
				size="lg"
				class="h-full w-full"
				icon="lucide-trash-2"
				:aria-label="__('Remove')"
				:tabindex="swipe.isOpen.value ? 0 : -1"
				:aria-hidden="!swipe.isOpen.value"
				@click="emit('remove', line)"
			/>
		</div>
		<div
			ref="content"
			class="relative flex flex-col gap-0.5 rounded-6 px-3 py-1.5 transition-colors duration-300"
			:class="flashed ? 'bg-surface-gray-3' : checkReason ? 'bg-surface-amber-1' : 'bg-surface-gray-1'"
			v-bind="swipe.handlers"
		>
			<span
				ref="sweep"
				class="pointer-events-none absolute inset-0 -translate-x-full rounded-6 bg-[linear-gradient(100deg,transparent_30%,var(--surface-violet-3)_50%,transparent_70%)] opacity-70"
				aria-hidden="true"
			/>
			<button
				type="button"
				class="flex min-w-0 items-start gap-3 rounded-4 pt-0.5 text-left touch-manipulation select-none [-webkit-tap-highlight-color:transparent] active:bg-surface-gray-2"
				@click="emit('open', line)"
			>
				<span class="flex min-w-0 flex-1 flex-col gap-0.5">
					<span class="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5">
						<span
							v-if="checkReason && phone"
							class="lucide-triangle-alert size-4 shrink-0 text-ink-amber-7"
							:aria-label="checkReason"
							role="img"
						/>
						<span class="min-w-0 text-base font-medium leading-snug text-ink-gray-9 [overflow-wrap:anywhere]">
							{{ line.item_name }}
						</span>
					</span>
				</span>
				<span class="shrink-0 whitespace-nowrap text-base font-semibold tabular-nums text-ink-gray-9">
					{{ formatMoney(line.qty * line.rate) }}
				</span>
			</button>

			<div v-if="checkReason && !phone" class="flex items-start gap-2">
				<span class="flex min-w-0 flex-1 items-start gap-1 pt-1 text-sm text-ink-amber-7">
					<span class="lucide-triangle-alert mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
					<span class="min-w-0 [overflow-wrap:anywhere]">{{ checkReason }}</span>
				</span>
				<Button
					theme="red"
					variant="ghost"
					size="sm"
					:class="HIT_AREA"
					:label="__('Remove')"
					@click="emit('remove', line)"
				/>
			</div>
			<div class="flex items-center gap-2">
				<button
					type="button"
					class="flex min-h-8 min-w-0 flex-1 items-center gap-1 rounded-4 text-left text-sm tabular-nums text-ink-gray-5 touch-manipulation select-none [-webkit-tap-highlight-color:transparent] active:bg-surface-gray-2 [@media(pointer:coarse)]:min-h-11"
					:aria-label="__('Change quantity or unit')"
					@click="emit('open', line)"
				>
					<span class="min-w-0 [overflow-wrap:anywhere]">
						<span class="whitespace-nowrap">{{ formatMoney(line.rate) }}</span> / {{ line.uom }}
					</span>
					<span v-if="isOverride" class="shrink-0 text-ink-amber-7" :title="__('Price changed')">
						<span class="lucide-pencil size-3" aria-hidden="true" />
					</span>
					<span v-if="voiceLines[line.key] === 'ai'" class="flex shrink-0 items-center gap-1 text-ink-violet-6">
						<span class="text-ink-gray-4" aria-hidden="true">·</span>
						<span class="lucide-sparkle size-3" aria-hidden="true" />
						{{ __('AI pick') }}
					</span>
					<span v-else-if="voiceLines[line.key] === 'photo'" class="flex shrink-0 items-center gap-1">
						<span class="text-ink-gray-4" aria-hidden="true">·</span>
						<span class="lucide-camera size-3" aria-hidden="true" />
						{{ __('Photo') }}
					</span>
					<span v-else-if="voiceLines[line.key]" class="flex shrink-0 items-center gap-1">
						<span class="text-ink-gray-4" aria-hidden="true">·</span>
						<span class="lucide-mic size-3" aria-hidden="true" />
						{{ __('Voice') }}
					</span>
				</button>

				<div class="flex shrink-0 items-center rounded-4 bg-surface-gray-2">
					<Button
						variant="ghost"
						:size="controlSize"
						:class="HIT_AREA"
						:icon="removesOnMinus ? 'lucide-trash-2' : 'lucide-minus'"
						:aria-label="removesOnMinus ? __('Remove') : __('Decrease')"
						@click="emit('step', line, -1)"
					/>
					<button
						type="button"
						class="min-h-8 min-w-12 self-stretch px-1 text-center text-base font-semibold tabular-nums text-ink-gray-9 touch-manipulation [@media(pointer:coarse)]:min-h-11"
						:aria-label="__('Change quantity')"
						@click="emit('open', line)"
					>
						{{ formatQty(line.qty) }}
					</button>
					<Button
						variant="ghost"
						:size="controlSize"
						:class="HIT_AREA"
						icon="lucide-plus"
						:aria-label="__('Increase')"
						@click="emit('step', line, 1)"
					/>
				</div>
			</div>
		</div>
	</li>
</template>
