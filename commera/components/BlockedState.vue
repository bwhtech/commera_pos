<script setup>
import { Button } from 'frappe-ui'
import { EmptyState, __ } from '@commera/admin'
import { HIT_AREA, useControlSize } from '../shared/sizes'

defineProps({
	icon: { type: String, required: true },
	title: { type: String, required: true },
	actionLabel: { type: String, required: true },
	actionDisabled: { type: Boolean, default: false },
	canLeave: { type: Boolean, default: false },
})
const emit = defineEmits(['action', 'leave'])
const controlSize = useControlSize()
</script>

<template>
	<EmptyState class="m-auto" :icon="icon" :title="title">
		<Button size="lg" variant="solid" :label="actionLabel" :disabled="actionDisabled" @click="emit('action')" />
		<Button
			v-if="canLeave"
			:size="controlSize"
			:class="HIT_AREA"
			variant="ghost"
			:label="__('Back to Commera')"
			@click="emit('leave')"
		/>
	</EmptyState>
</template>
