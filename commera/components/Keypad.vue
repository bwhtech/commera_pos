<script setup>
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { KEYPAD_KEYS } from '../shared/keypad'
import { KEY } from '../shared/sizes'

defineProps({ allowDecimals: { type: Boolean, default: true } })
const emit = defineEmits(['press'])
</script>

<template>
	<div class="grid grid-cols-3 gap-2">
		<Button
			v-for="key in KEYPAD_KEYS"
			:key="key"
			class="w-full"
			:class="KEY"
			:disabled="key === '.' && !allowDecimals"
			:icon="key === 'backspace' ? 'lucide-delete' : undefined"
			:label="key === 'backspace' ? undefined : key"
			:aria-label="key === 'backspace' ? __('Delete') : key"
			@click="emit('press', key)"
		/>
	</div>
</template>
