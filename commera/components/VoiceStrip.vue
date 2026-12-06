<script setup>
import { computed } from 'vue'
import { Button, ErrorMessage } from 'frappe-ui'
import { __ } from '@commera/admin'
import { HIT_AREA, useControlSize } from '../shared/sizes'

defineProps({
	picks: { type: Array, default: () => [] },
	transcript: { type: String, default: '' },
	problem: { type: String, default: '' },
})
const emit = defineEmits(['pick', 'skip', 'dismiss', 'dismiss-problem'])
const controlSize = useControlSize()
const chipSize = computed(() => (controlSize.value === 'lg' ? 'md' : 'sm'))
</script>

<template>
	<div v-if="problem || picks.length || transcript" class="flex flex-col gap-2">
		<div v-if="problem" class="flex items-center gap-2 rounded-6 bg-surface-gray-2 py-1 pe-1 ps-3">
			<ErrorMessage class="min-w-0 flex-1" :message="problem" />
			<Button
				variant="ghost"
				:size="controlSize"
				:class="HIT_AREA"
				icon="lucide-x"
				:aria-label="__('Dismiss')"
				@click="emit('dismiss-problem')"
			/>
		</div>
		<div
			v-if="picks.length || transcript"
			class="flex items-start gap-2 rounded-6 bg-surface-amber-2 py-1 pe-1 ps-3"
			role="status"
		>
			<div class="flex min-w-0 flex-1 flex-col gap-1 py-1">
				<div v-if="picks.length" class="flex flex-wrap items-center gap-1.5">
					<span class="text-sm font-medium text-ink-amber-8">{{ __('Not sure:') }}</span>
					<span v-for="(pick, index) in picks" :key="index" class="inline-flex max-w-full items-center">
						<Button
							variant="outline"
							:size="chipSize"
							class="min-w-0 touch-manipulation rounded-e-none"
							:class="HIT_AREA"
							icon-left="lucide-search"
							:aria-label="__('Search for {0}', [pick.suggestions?.[0]?.item_name || pick.heard])"
							@click="emit('pick', pick)"
						>
							{{ pick.heard || pick.item_name }}
						</Button>
						<Button
							variant="outline"
							:size="chipSize"
							class="-ms-px touch-manipulation rounded-s-none"
							:class="HIT_AREA"
							icon="lucide-x"
							:aria-label="__('Skip {0}', [pick.heard || pick.item_name])"
							@click="emit('skip', pick)"
						/>
					</span>
				</div>
				<p v-if="transcript" class="text-sm text-ink-amber-8 [overflow-wrap:anywhere]">
					{{ __('Heard: {0}', [transcript]) }}
				</p>
			</div>
			<Button
				v-if="picks.length"
				variant="ghost"
				:size="controlSize"
				:class="HIT_AREA"
				:label="__('Skip all')"
				@click="emit('dismiss')"
			/>
			<Button
				v-else
				variant="ghost"
				:size="controlSize"
				:class="HIT_AREA"
				icon="lucide-x"
				:aria-label="__('Dismiss')"
				@click="emit('dismiss')"
			/>
		</div>
	</div>
</template>
