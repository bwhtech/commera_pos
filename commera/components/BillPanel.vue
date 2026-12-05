<script setup>
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { HIT_AREA, SHEET_BODY_HEIGHT, SHEET_BODY_MAX, useControlSize } from '../shared/sizes'

defineProps({
	viewKey: { type: String, required: true },
	title: { type: String, default: '' },
	canGoBack: { type: Boolean, default: false },
	direction: { type: String, default: 'forward' },
	embedded: { type: Boolean, default: false },
	fullHeight: { type: Boolean, default: false },
})
const emit = defineEmits(['back'])
const controlSize = useControlSize()
</script>

<template>
	<section
		class="flex min-h-0 flex-col overflow-hidden bg-surface-base"
		:class="embedded ? [SHEET_BODY_MAX, fullHeight ? SHEET_BODY_HEIGHT : ''] : 'rounded-6 border border-outline-gray-1'"
	>
		<div class="grid min-h-0 flex-1 grid-cols-1 grid-rows-[minmax(0,1fr)] overflow-hidden">
			<Transition
				enter-active-class="transition-[transform,opacity] duration-[260ms] ease-[cubic-bezier(0.32,0.72,0,1)] motion-reduce:transition-none"
				leave-active-class="transition-[transform,opacity] duration-200 ease-[cubic-bezier(0.32,0.72,0,1)] motion-reduce:transition-none"
				:enter-from-class="direction === 'forward' ? 'translate-x-full' : '-translate-x-1/4 opacity-0'"
				:leave-to-class="direction === 'forward' ? '-translate-x-1/4 opacity-0' : 'translate-x-full'"
			>
				<div :key="viewKey" class="col-start-1 row-start-1 flex min-h-0 flex-col bg-surface-base" :data-view="viewKey">
					<header v-if="canGoBack" class="flex shrink-0 items-center gap-2 border-b border-outline-gray-1 p-2">
						<Button
							variant="ghost"
							:size="controlSize"
							:class="HIT_AREA"
							icon="lucide-arrow-left"
							:aria-label="__('Back')"
							@click="emit('back')"
						/>
						<h2 class="min-w-0 flex-1 text-lg font-semibold leading-tight text-ink-gray-9 [overflow-wrap:anywhere]">{{ title }}</h2>
					</header>
					<slot />
				</div>
			</Transition>
		</div>
	</section>
</template>
