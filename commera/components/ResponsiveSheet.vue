<script setup>
import { BottomSheet, Dialog } from 'frappe-ui'
import { usePhone } from '../shared/layout'

defineProps({
	title: { type: String, required: true },
	size: { type: String, default: '4xl' },
	dismissible: { type: Boolean, default: true },
})
const open = defineModel('open', { type: Boolean, default: false })
const phone = usePhone()
</script>

<template>
	<BottomSheet v-if="phone" v-model:open="open" :title="title" :dismissible="dismissible">
		<div class="flex flex-col">
			<div class="flex flex-col gap-2 px-4 pb-2">
				<slot :phone="true" />
			</div>
			<div
				v-if="$slots.actions"
				class="sticky bottom-0 flex flex-col gap-2 bg-surface-base px-4 pb-[max(1rem,env(safe-area-inset-bottom))] pt-2"
			>
				<slot name="actions" :phone="true" />
			</div>
		</div>
	</BottomSheet>
	<Dialog v-else v-model:open="open" :title="title" :size="size" :dismissible="dismissible">
		<div class="grid gap-6" :class="{ 'md:grid-cols-[1fr_18rem]': $slots.actions }">
			<div class="flex min-w-0 flex-col gap-4">
				<slot :phone="false" />
			</div>
			<div v-if="$slots.actions" class="flex flex-col gap-3">
				<slot name="actions" :phone="false" />
			</div>
		</div>
	</Dialog>
</template>
