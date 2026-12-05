<script setup>
import { ref } from 'vue'
import { Button, TextInput } from 'frappe-ui'
import { __ } from '@commera/admin'
import { useMediaQuery } from '../shared/motion'

const search = defineModel({ type: String, default: '' })
const emit = defineEmits(['submit', 'camera'])
const input = ref(null)
const hasKeyboardHint = useMediaQuery('(pointer: fine)')

function focus() {
	input.value?.inputElement?.focus()
	input.value?.inputElement?.select()
}

function submit(event) {
	emit('submit', event.target.value.trim())
}

defineExpose({ focus })
</script>

<template>
	<div class="flex items-center gap-2">
		<TextInput
			ref="input"
			v-model="search"
			class="flex-1 [&_input]:h-9 [&_input]:rounded-4 [@media(pointer:coarse)]:[&_input]:h-11"
			type="search"
			size="lg"
			:debounce="250"
			:placeholder="hasKeyboardHint ? __('Search name, code or barcode  (F4)') : __('Search name, code or barcode')"
			enterkeyhint="search"
			autocomplete="off"
			@keydown.enter="submit"
		>
			<template #prefix>
				<span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" />
			</template>
		</TextInput>
		<Button
			icon="lucide-scan-barcode"
			class="[@media(pointer:coarse)]:size-11 [@media(pointer:fine)]:size-9"
			:tooltip="__('Scan with camera')"
			:aria-label="__('Scan with camera')"
			@click="emit('camera')"
		/>
	</div>
</template>
