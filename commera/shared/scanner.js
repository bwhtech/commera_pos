import { onBeforeUnmount, onMounted } from 'vue'

// A USB/Bluetooth scanner types like a fast keyboard and ends with Enter; human typing is slower than this gap.
const MAX_KEY_GAP = 60
const MIN_BARCODE_LENGTH = 4

export function useHardwareScanner(onScan, isEnabled) {
	let buffer = ''
	let lastKeyTime = 0

	function readKey(event) {
		if (!isEnabled() || event.ctrlKey || event.metaKey || event.altKey) return
		if (event.target.closest?.('input, textarea, select, [contenteditable]')) return
		const now = performance.now()
		if (now - lastKeyTime > MAX_KEY_GAP) buffer = ''
		lastKeyTime = now
		if (event.key === 'Enter') {
			const barcode = buffer.trim()
			buffer = ''
			if (barcode.length >= MIN_BARCODE_LENGTH) {
				event.preventDefault()
				onScan(barcode)
			}
			return
		}
		if (event.key.length === 1) buffer += event.key
	}

	onMounted(() => window.addEventListener('keydown', readKey))
	onBeforeUnmount(() => window.removeEventListener('keydown', readKey))
}
