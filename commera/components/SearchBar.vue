<script setup>
import { computed, ref } from 'vue'
import { Button, KeyboardShortcut, TextInput } from 'frappe-ui'
import { __ } from '@commera/admin'
import { useMediaQuery } from '../shared/motion'
import { HIT_AREA, useControlSize } from '../shared/sizes'

const search = defineModel({ type: String, default: '' })
const props = defineProps({
	scanning: { type: Boolean, default: false },
	scope: { type: String, default: '' },
})
const emit = defineEmits(['submit', 'camera'])
const input = ref(null)
const hasKeyboardHint = useMediaQuery('(pointer: fine)')
const controlSize = useControlSize()
const placeholder = computed(() => {
	return props.scope ? __('Search in {0}', [props.scope]) : __('Search or scan')
})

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
			class="min-w-0 flex-1"
			type="search"
			:size="controlSize"
			:debounce="250"
			:placeholder="placeholder"
			enterkeyhint="search"
			autocomplete="off"
			@keydown.enter="submit"
		>
			<template #prefix>
				<span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" />
			</template>
			<template v-if="hasKeyboardHint" #suffix>
				<KeyboardShortcut combo="F4" />
			</template>
		</TextInput>
		<Button
			:theme="scanning ? 'green' : 'gray'"
			variant="subtle"
			:size="controlSize"
			:class="HIT_AREA"
			:tooltip="scanning ? __('Stop camera scanning') : __('Scan with camera')"
			:aria-label="scanning ? __('Stop camera scanning') : __('Scan with camera')"
			:aria-pressed="scanning"
			@click="emit('camera')"
		>
			<template #icon>
				<span class="relative flex">
					<span class="lucide-scan-barcode size-4" aria-hidden="true" />
					<span
						v-if="scanning"
						class="absolute -end-1 -top-1 size-2 animate-pulse rounded-full bg-surface-green-6"
						aria-hidden="true"
					/>
				</span>
			</template>
		</Button>
		<slot />
	</div>
</template>
