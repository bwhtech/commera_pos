<script setup>
import { BottomSheet, Dialog } from 'frappe-ui'
import { useCompact } from '../shared/layout'

defineProps({
	title: { type: String, required: true },
	size: { type: String, default: '4xl' },
	dismissible: { type: Boolean, default: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const compact = useCompact()
</script>

<template>
	<BottomSheet v-if="compact" v-model:open="open" :title="title" :dismissible="dismissible">
		<div class="flex flex-col">
			<div
				class="flex flex-col gap-2 px-4"
				:class="$slots.actions ? 'pb-2' : 'pb-[max(1.5rem,env(safe-area-inset-bottom))]'"
			>
				<slot :compact="true" />
			</div>
			<div
				v-if="$slots.actions"
				data-toast-above
				class="sticky bottom-0 flex flex-col gap-2 bg-surface-base px-4 pb-[max(1rem,env(safe-area-inset-bottom))] pt-2"
			>
				<slot name="actions" :compact="true" />
			</div>
		</div>
	</BottomSheet>
	<Dialog v-else v-model:open="open" :title="title" :size="size" :dismissible="dismissible">
		<div class="grid gap-6" :class="{ 'md:grid-cols-[1fr_18rem]': $slots.actions }">
			<div class="flex min-w-0 flex-col gap-4">
				<slot :compact="false" />
			</div>
			<div v-if="$slots.actions" class="flex flex-col gap-3">
				<slot name="actions" :compact="false" />
			</div>
		</div>
	</Dialog>
</template>
