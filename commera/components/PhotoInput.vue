<script setup>
import { ref } from 'vue'

const emit = defineEmits(['pick'])
const input = ref(null)

function pick(event) {
	const [file] = event.target.files
	event.target.value = ''
	if (file) emit('pick', file)
}

defineExpose({ open: () => input.value?.click() })
</script>

<template>
	<!-- no capture attribute: phones then offer both the camera and the gallery (WhatsApp lists) -->
	<input ref="input" type="file" accept="image/*" class="hidden" tabindex="-1" aria-hidden="true" @change="pick" />
</template>
