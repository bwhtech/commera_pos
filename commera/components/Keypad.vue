<script setup>
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { KEYPAD_KEYS } from '../shared/keypad'
import { KEYPAD_KEY } from '../shared/sizes'

defineProps({ allowDecimals: { type: Boolean, default: true } })
const emit = defineEmits(['press'])
</script>

<template>
	<div class="grid grid-cols-3 gap-2">
		<template v-for="key in KEYPAD_KEYS" :key="key">
			<Button
				v-if="key === 'backspace'"
				variant="subtle"
				size="lg"
				class="w-full"
				:class="KEYPAD_KEY"
				icon="lucide-delete"
				:aria-label="__('Delete')"
				@click="emit('press', key)"
			/>
			<Button
				v-else
				variant="subtle"
				size="lg"
				class="w-full"
				:class="KEYPAD_KEY"
				:disabled="key === '.' && !allowDecimals"
				:aria-label="key"
				@click="emit('press', key)"
			>
				<span class="text-xl font-medium tabular-nums">{{ key }}</span>
			</Button>
		</template>
	</div>
</template>
