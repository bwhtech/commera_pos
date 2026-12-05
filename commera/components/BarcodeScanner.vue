<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, useId } from 'vue'
import { Dialog, ErrorMessage } from 'frappe-ui'
import { __ } from '@commera/admin'
import { Html5Qrcode } from 'html5-qrcode'

const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['scan'])
const readerId = `pos-barcode-reader-${useId()}`
const cameraError = ref('')
let scanner = null
let handled = false
let unmounted = false

async function startScanner() {
	const starting = new Html5Qrcode(readerId)
	scanner = starting
	try {
		await starting.start({ facingMode: 'environment' }, { fps: 10, qrbox: { width: 260, height: 140 } }, readBarcode)
		if (unmounted || handled) await stopCamera(starting)
	} catch {
		if (unmounted) return
		cameraError.value = window.isSecureContext
			? __('The camera could not be started. Allow camera access and try again.')
			: __('The camera needs an HTTPS address. Use the hardware scanner instead.')
	}
}

async function readBarcode(barcode) {
	if (handled) return
	handled = true
	await stopScanner()
	open.value = false
	emit('scan', barcode)
}

async function stopScanner() {
	if (scanner) await stopCamera(scanner)
}

async function stopCamera(camera) {
	if (scanner === camera) scanner = null
	try {
		if (camera.isScanning) await camera.stop()
		camera.clear()
	} catch {
		return
	}
}

// The dialog body mounts in a portal after this component, so the reader element appears a frame later.
onMounted(async () => {
	await nextTick()
	await new Promise((resolve) => requestAnimationFrame(resolve))
	if (!unmounted) await startScanner()
})
onBeforeUnmount(() => {
	unmounted = true
	stopScanner()
})
</script>

<template>
	<Dialog v-model:open="open" :title="__('Scan barcode')" size="md">
		<div class="flex flex-col gap-3">
			<div :id="readerId" class="min-h-48 overflow-hidden rounded-5 bg-surface-gray-2" />
			<ErrorMessage v-if="cameraError" :message="cameraError" />
		</div>
	</Dialog>
</template>
