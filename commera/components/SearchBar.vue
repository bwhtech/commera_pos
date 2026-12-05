<script setup>
import { computed, ref } from 'vue'
import { Button, KeyboardShortcut, Spinner, TextInput } from 'frappe-ui'
import { __ } from '@commera/admin'
import { useMediaQuery } from '../shared/layout'
import { HIT_AREA, useControlSize } from '../shared/sizes'

const LEVEL_BARS = ['h-1.5', 'h-2.5', 'h-3.5', 'h-2.5', 'h-1.5']

const search = defineModel({ type: String, default: '' })
const props = defineProps({
	scanning: { type: Boolean, default: false },
	listening: { type: Boolean, default: false },
	reading: { type: Boolean, default: false },
	level: { type: Number, default: 0 },
})
const emit = defineEmits(['submit', 'camera', 'voice'])
const input = ref(null)
const hasKeyboardHint = useMediaQuery('(pointer: fine)')
const controlSize = useControlSize()
const litBars = computed(() => Math.round(props.level * LEVEL_BARS.length))
const voiceLabel = computed(() => (props.listening ? __('Stop listening') : __('Speak order')))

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
		<div
			v-if="listening || reading"
			class="flex min-w-0 flex-1 items-center gap-2 bg-surface-gray-2 text-ink-gray-7"
			:class="controlSize === 'lg' ? 'h-10 rounded-5 px-3 text-lg' : 'h-8 rounded-4 px-2.5 text-base'"
			role="status"
			aria-live="polite"
		>
			<template v-if="listening">
				<span class="flex h-4 shrink-0 items-center gap-0.5" aria-hidden="true">
					<span
						v-for="(height, index) in LEVEL_BARS"
						:key="index"
						class="w-1 rounded-full transition-colors"
						:class="[height, index < litBars ? 'bg-surface-red-5' : 'bg-surface-gray-4']"
					/>
				</span>
				<span class="truncate">{{ __('Listening…') }}</span>
			</template>
			<template v-else>
				<Spinner class="size-4 shrink-0" />
				<span class="truncate">{{ __('Reading order…') }}</span>
			</template>
		</div>
		<TextInput
			v-else
			ref="input"
			v-model="search"
			class="min-w-0 flex-1"
			type="search"
			:size="controlSize"
			:debounce="250"
			:placeholder="__('Search or scan')"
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
			:theme="listening ? 'red' : 'gray'"
			:variant="listening ? 'solid' : 'subtle'"
			:size="controlSize"
			:class="HIT_AREA"
			:disabled="reading"
			:tooltip="voiceLabel"
			:aria-label="voiceLabel"
			:aria-pressed="listening"
			@click="emit('voice')"
		>
			<template #icon>
				<span :class="listening ? 'lucide-square' : 'lucide-mic'" class="size-4" aria-hidden="true" />
			</template>
		</Button>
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
