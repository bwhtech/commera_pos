<script>
const RESCAN_DELAY = 2000
const ADDED_VISIBLE = 1600

// Module scope so the lock survives the remount when a new bill gets its own route.
let lastBarcode = ''
let lastScanAt = -Infinity
</script>

<script setup>
import { onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { Button, ErrorMessage } from 'frappe-ui'
import { __ } from '@commera/admin'
import { Html5Qrcode } from 'html5-qrcode'
import { HIT_AREA, useControlSize } from '../shared/sizes'

const props = defineProps({
	scan: { type: Function, required: true },
	paused: { type: Boolean, default: false },
})
const emit = defineEmits(['close'])
const controlSize = useControlSize()
const readerId = `pos-barcode-reader-${useId()}`
const cameraError = ref('')
const addedText = ref('')
const pageVisible = ref(document.visibilityState === 'visible')
let camera = null
let cameraTask = Promise.resolve()
let scanning = false
let unmounted = false
let addedTimer = null

function shouldRun() {
	return !unmounted && !props.paused && pageVisible.value
}

// Start and stop are queued so a quick pause/resume never overlaps two camera sessions.
function syncCamera() {
	cameraTask = cameraTask.then(applyCameraState)
	return cameraTask
}

async function applyCameraState() {
	if (shouldRun() && !camera) await startCamera()
	else if (!shouldRun() && camera) await stopCamera()
}

async function startCamera() {
	const starting = new Html5Qrcode(readerId, { verbose: false })
	camera = starting
	cameraError.value = ''
	try {
		await starting.start({ facingMode: 'environment' }, { fps: 10 }, readBarcode)
	} catch {
		camera = null
		clearReader(starting)
		if (unmounted) return
		cameraError.value = window.isSecureContext
			? __('The camera could not be started. Allow camera access and try again.')
			: __('The camera needs an HTTPS address. Use the hardware scanner instead.')
	}
}

async function stopCamera() {
	const running = camera
	camera = null
	if (running.isScanning) await running.stop().catch(() => null)
	clearReader(running)
}

function clearReader(reader) {
	try {
		reader.clear()
	} catch {
		return
	}
}

async function readBarcode(text) {
	const barcode = text.trim()
	const now = performance.now()
	if (!barcode || scanning || !camera) return
	if (barcode === lastBarcode && now - lastScanAt < RESCAN_DELAY) return
	lastBarcode = barcode
	lastScanAt = now
	scanning = true
	try {
		const product = await props.scan(barcode)
		if (product && !unmounted) showAdded(product.item_name)
	} finally {
		scanning = false
	}
}

function showAdded(itemName) {
	clearTimeout(addedTimer)
	addedText.value = `${itemName} +1`
	addedTimer = setTimeout(() => (addedText.value = ''), ADDED_VISIBLE)
}

function readVisibility() {
	pageVisible.value = document.visibilityState === 'visible'
}

watch([() => props.paused, pageVisible], syncCamera)
onMounted(() => {
	document.addEventListener('visibilitychange', readVisibility)
	syncCamera()
})
onBeforeUnmount(() => {
	unmounted = true
	clearTimeout(addedTimer)
	document.removeEventListener('visibilitychange', readVisibility)
	syncCamera()
})
</script>

<template>
	<div
		v-show="!paused"
		class="relative h-[120px] shrink-0 overflow-hidden rounded-6 bg-surface-gray-2 sm:h-40"
		role="region"
		:aria-label="__('Camera scanner')"
	>
		<div
			:id="readerId"
			class="h-full [&_video]:!h-full [&_video]:!w-full [&_video]:!object-cover"
		/>
		<div v-if="cameraError" class="absolute inset-0 flex items-center bg-surface-base p-3 pe-12">
			<ErrorMessage :message="cameraError" />
		</div>
		<Button
			class="absolute end-2 top-2 rounded-full bg-surface-base/80"
			:class="HIT_AREA"
			variant="ghost"
			:size="controlSize"
			icon="lucide-x"
			:aria-label="__('Close camera')"
			@click="emit('close')"
		/>
		<div
			v-if="addedText"
			class="absolute start-2 top-2 max-w-[calc(100%-4rem)] truncate rounded-4 bg-surface-base/90 px-2 py-1 text-sm font-medium text-ink-gray-9"
			role="status"
		>
			{{ addedText }}
		</div>
	</div>
</template>
