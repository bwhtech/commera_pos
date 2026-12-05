<script setup>
import { ref } from 'vue'
import { Button, TextInput } from 'frappe-ui'
import { __ } from '@commera/admin'
import { useMediaQuery } from '../shared/motion'
import { ICON_BUTTON } from '../shared/sizes'

const search = defineModel({ type: String, default: '' })
const emit = defineEmits(['submit', 'camera'])
const input = ref(null)
const hasKeyboardHint = useMediaQuery('(pointer: fine)')

function focus() {
	input.value?.inputElement?.focus()
	input.value?.inputElement?.select()
}

function clear() {
	const element = input.value?.inputElement
	if (element) {
		element.value = ''
		element.dispatchEvent(new Event('input', { bubbles: true }))
	}
	search.value = ''
}

function submit(event) {
	emit('submit', event.target.value.trim())
}

defineExpose({ focus, clear })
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
			:class="ICON_BUTTON"
			:tooltip="__('Scan with camera')"
			:aria-label="__('Scan with camera')"
			@click="emit('camera')"
		/>
	</div>
</template>
