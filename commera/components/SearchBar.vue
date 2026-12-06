<script setup>
import { computed, ref } from 'vue'
import { Button, KeyboardShortcut, LoadingIndicator, TextInput } from 'frappe-ui'
import { __ } from '@commera/admin'
import { useMediaQuery } from '../shared/layout'
import { HIT_AREA, useControlSize } from '../shared/sizes'
import PhotoInput from './PhotoInput.vue'

const LEVEL_BARS = ['h-2.5', 'h-3.5', 'h-2.5']

const search = defineModel({ type: String, default: '' })
const props = defineProps({
	scanning: { type: Boolean, default: false },
	listening: { type: Boolean, default: false },
	reading: { type: Boolean, default: false },
	readingPhoto: { type: String, default: '' },
	level: { type: Number, default: 0 },
	phone: { type: Boolean, default: false },
})
const emit = defineEmits(['submit', 'camera', 'voice', 'photo', 'cancel-photo'])
const input = ref(null)
const photoInput = ref(null)
const hasKeyboardHint = useMediaQuery('(pointer: fine)')
const controlSize = useControlSize()
const litBars = computed(() => Math.round(props.level * LEVEL_BARS.length))
const voiceLabel = computed(() => (props.listening ? __('Stop listening') : __('Speak order')))
const scanLabel = computed(() => (props.scanning ? __('Stop camera scanning') : __('Scan with camera')))
const toolSize = computed(() => (props.phone ? 'sm' : controlSize.value))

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

function clearAndFocus() {
	clear()
	focus()
}

function submit(event) {
	emit('submit', event.target.value.trim())
}

defineExpose({ focus, clear })
</script>

<template>
	<div class="flex items-center gap-2">
		<div
			v-if="readingPhoto"
			class="flex min-w-0 flex-1 items-center gap-2 self-stretch rounded-4 bg-surface-gray-2 pe-3 ps-1.5"
			role="status"
			aria-live="polite"
		>
			<img :src="readingPhoto" alt="" class="size-7 shrink-0 rounded-2 object-cover" />
			<LoadingIndicator class="size-4 shrink-0 text-ink-gray-5" />
			<span class="truncate text-base text-ink-gray-7">{{ __('Reading list…') }}</span>
		</div>
		<div v-else-if="listening || reading" class="min-w-0 flex-1" role="status" aria-live="polite">
			<TextInput
				class="w-full"
				:size="controlSize"
				:model-value="listening ? __('Listening…') : __('Reading order…')"
				readonly
				tabindex="-1"
			>
				<template #prefix>
					<span v-if="listening" class="flex size-4 items-center justify-center gap-0.5" aria-hidden="true">
						<span
							v-for="(height, index) in LEVEL_BARS"
							:key="index"
							class="w-1 rounded-full transition-colors"
							:class="[height, index < litBars ? 'bg-surface-red-5' : 'bg-surface-gray-4']"
						/>
					</span>
					<LoadingIndicator v-else class="size-4 text-ink-gray-5" />
				</template>
			</TextInput>
		</div>
		<TextInput
			v-else
			ref="input"
			v-model="search"
			class="min-w-0 flex-1"
			:class="phone ? '[&_input::-webkit-search-cancel-button]:hidden [&_input]:pe-[4.5rem]' : ''"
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
			<template v-if="phone" #suffix>
				<Button
					v-if="search"
					variant="ghost"
					size="sm"
					:class="HIT_AREA"
					icon="lucide-x"
					:aria-label="__('Clear search')"
					@click="clearAndFocus"
				/>
				<span v-else class="flex items-center gap-0.5">
					<Button
						v-for="tool in ['photo', 'scan']"
						:key="tool"
						:theme="tool === 'scan' && scanning ? 'green' : 'gray'"
						:variant="tool === 'scan' && scanning ? 'subtle' : 'ghost'"
						:size="toolSize"
						:class="HIT_AREA"
						:disabled="tool === 'photo' && (reading || listening)"
						:tooltip="tool === 'photo' ? __('Photo of a list') : scanLabel"
						:aria-label="tool === 'photo' ? __('Photo of a list') : scanLabel"
						:aria-pressed="tool === 'scan' ? scanning : undefined"
						@click="tool === 'photo' ? photoInput?.open() : emit('camera')"
					>
						<template #icon>
							<span class="relative flex">
								<span :class="tool === 'photo' ? 'lucide-camera' : 'lucide-scan-barcode'" class="size-4" aria-hidden="true" />
								<span
									v-if="tool === 'scan' && scanning"
									class="absolute -end-1 -top-1 size-2 animate-pulse rounded-full bg-surface-green-6"
									aria-hidden="true"
								/>
							</span>
						</template>
					</Button>
				</span>
			</template>
			<template v-else-if="hasKeyboardHint" #suffix>
				<KeyboardShortcut combo="F4" />
			</template>
		</TextInput>
		<PhotoInput ref="photoInput" @pick="emit('photo', $event)" />
		<Button
			v-if="readingPhoto"
			variant="subtle"
			:size="controlSize"
			:class="HIT_AREA"
			icon="lucide-x"
			:tooltip="__('Stop reading the list')"
			:aria-label="__('Stop reading the list')"
			@click="emit('cancel-photo')"
		/>
		<Button
			v-else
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
		<template v-if="!phone && !readingPhoto">
			<Button
				v-for="tool in ['photo', 'scan']"
				:key="tool"
				:theme="tool === 'scan' && scanning ? 'green' : 'gray'"
				:variant="'subtle'"
				:size="toolSize"
				:class="HIT_AREA"
				:disabled="tool === 'photo' && (reading || listening)"
				:tooltip="tool === 'photo' ? __('Photo of a list') : scanLabel"
				:aria-label="tool === 'photo' ? __('Photo of a list') : scanLabel"
				:aria-pressed="tool === 'scan' ? scanning : undefined"
				@click="tool === 'photo' ? photoInput?.open() : emit('camera')"
			>
				<template #icon>
					<span class="relative flex">
						<span :class="tool === 'photo' ? 'lucide-camera' : 'lucide-scan-barcode'" class="size-4" aria-hidden="true" />
						<span
							v-if="tool === 'scan' && scanning"
							class="absolute -end-1 -top-1 size-2 animate-pulse rounded-full bg-surface-green-6"
							aria-hidden="true"
						/>
					</span>
				</template>
			</Button>
		</template>
		<slot />
	</div>
</template>
