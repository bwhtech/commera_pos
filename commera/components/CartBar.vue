<script setup>
import { ref } from 'vue'
import { Badge, Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { itemCount } from '../shared/format'
import { bump } from '../shared/motion'
import { KEYPAD_KEY } from '../shared/sizes'
import RowButton from './RowButton.vue'

defineProps({
	lineCount: { type: Number, default: 0 },
	customerLabel: { type: String, default: '' },
	saveProblem: { type: String, default: '' },
	heldCount: { type: Number, default: 0 },
	payLabel: { type: String, default: '' },
	loading: { type: Boolean, default: false },
	checkCount: { type: Number, default: 0 },
})
const emit = defineEmits(['open', 'held-bills', 'pay'])

const countText = ref(null)

defineExpose({ bump: () => bump(countText.value) })
</script>

<template>
	<div
		data-toast-above
		class="flex shrink-0 items-center gap-2 border-t border-outline-gray-1 bg-surface-base px-3 py-2 sm:rounded-6 sm:border sm:p-2"
	>
		<RowButton variant="ghost" class="flex-1 px-2" :aria-label="__('Open cart')" @click="emit('open')">
			<span class="flex min-w-0 flex-1 items-center gap-3">
				<span class="flex min-w-0 flex-col">
					<span ref="countText" class="origin-left truncate text-ink-gray-9">{{ itemCount(lineCount) }}</span>
					<span v-if="saveProblem" class="flex min-w-0 items-center gap-1 text-sm font-normal text-ink-red-4">
						<span class="lucide-cloud-off size-3.5 shrink-0" aria-hidden="true" />
						<span class="truncate">{{ saveProblem }}</span>
					</span>
					<span v-else-if="checkCount" class="flex min-w-0 items-center gap-1 text-sm font-normal text-ink-amber-7">
						<span class="lucide-triangle-alert size-3.5 shrink-0" aria-hidden="true" />
						<span class="truncate">{{ __('{0} to check', [checkCount]) }}</span>
					</span>
					<span v-else class="truncate text-sm font-normal text-ink-gray-5">{{ customerLabel }}</span>
				</span>
				<span class="lucide-chevron-up ms-auto size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
			</span>
		</RowButton>
		<Button
			v-if="!lineCount"
			variant="subtle"
			size="lg"
			:class="KEYPAD_KEY"
			icon-left="lucide-layers"
			:disabled="!heldCount || loading"
			@click="emit('held-bills')"
		>
			{{ __('Held bills') }}
			<template v-if="heldCount" #suffix>
				<Badge theme="gray" variant="subtle" :label="String(heldCount)" />
			</template>
		</Button>
		<Button
			v-else
			variant="solid"
			size="lg"
			:class="KEYPAD_KEY"
			:label="payLabel"
			:disabled="loading"
			@click="emit('pay')"
		/>
	</div>
</template>
