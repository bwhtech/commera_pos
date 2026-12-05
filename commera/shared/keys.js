import { onBeforeUnmount, onMounted } from 'vue'

// A USB/Bluetooth scanner types like a fast keyboard and ends with Enter; human typing is slower than this gap.
const MAX_KEY_GAP = 60
const MIN_BARCODE_LENGTH = 4
const LATE_ENTER_WINDOW = 300

const readers = new Set()
let pendingKeys = []
let lastKeyTime = -Infinity
let burstDroppedAt = -Infinity
let flushTimer = null

export function useKeyReader(reader) {
	onMounted(() => {
		if (!readers.size) window.addEventListener('keydown', readKey)
		readers.add(reader)
	})
	onBeforeUnmount(() => {
		readers.delete(reader)
		if (!readers.size) window.removeEventListener('keydown', readKey)
	})
}

function readKey(event) {
	if (event.ctrlKey || event.metaKey || event.altKey) return
	if (event.target.closest?.('input, textarea, select, [contenteditable]')) return
	const active = activeReaders()
	if (!active.length) return
	if (event.key.length === 1 && !event.repeat) return queueKey(event, active)
	if (event.key === 'Enter') return readEnter(event, active)
	flush()
	deliver(event, event.key, active)
}

function queueKey(event, active) {
	const now = performance.now()
	if (now - lastKeyTime > MAX_KEY_GAP) flush()
	lastKeyTime = now
	pendingKeys.push(event.key)
	if (active.some((reader) => reader.keys?.test(event.key))) event.preventDefault()
	clearTimeout(flushTimer)
	flushTimer = setTimeout(flush, MAX_KEY_GAP)
}

function readEnter(event, active) {
	const now = performance.now()
	if (pendingKeys.length >= MIN_BARCODE_LENGTH && now - lastKeyTime <= MAX_KEY_GAP) {
		const barcode = pendingKeys.join('').trim()
		clearPending()
		event.preventDefault()
		active.find((reader) => reader.onScan)?.onScan(barcode)
		return
	}
	if (now - burstDroppedAt < LATE_ENTER_WINDOW) return event.preventDefault()
	flush()
	if (event.target.closest?.('button, a, [role="button"]')) return
	deliver(event, 'Enter', active)
}

function flush() {
	const keys = pendingKeys
	clearPending()
	if (!keys.length) return
	if (keys.length >= MIN_BARCODE_LENGTH) {
		burstDroppedAt = performance.now()
		return
	}
	const active = activeReaders()
	for (const key of keys) {
		for (const reader of active) if (reader.keys?.test(key)) reader.onKey(key)
	}
}

function deliver(event, key, active) {
	let handled = false
	for (const reader of active) if (reader.onKey?.(key)) handled = true
	if (handled) event.preventDefault()
}

function clearPending() {
	clearTimeout(flushTimer)
	pendingKeys = []
}

function activeReaders() {
	return [...readers].filter((reader) => reader.isActive())
}
