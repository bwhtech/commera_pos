import { onBeforeUnmount, reactive, ref } from 'vue'

const TONES = { success: { frequency: 1320, duration: 0.08 }, error: { frequency: 220, duration: 0.25 } }
let audioContext = null

// Module scope: a new bill remounts the billing screen, and scanning must stay on across it.
export const cameraScanning = ref(false)

export function beep(kind = 'success') {
	try {
		audioContext ??= new AudioContext()
		const tone = TONES[kind]
		const oscillator = audioContext.createOscillator()
		const gain = audioContext.createGain()
		oscillator.frequency.value = tone.frequency
		gain.gain.setValueAtTime(0.15, audioContext.currentTime)
		gain.gain.exponentialRampToValueAtTime(0.001, audioContext.currentTime + tone.duration)
		oscillator.connect(gain).connect(audioContext.destination)
		oscillator.start()
		oscillator.stop(audioContext.currentTime + tone.duration)
	} catch {
		// Sound is a nicety; a browser without WebAudio still sells.
	}
}

export function useFlash(duration = 700) {
	const flashedKey = ref(null)
	let timer = null
	function flash(key) {
		clearTimeout(timer)
		flashedKey.value = key
		timer = setTimeout(() => (flashedKey.value = null), duration)
	}
	onBeforeUnmount(() => clearTimeout(timer))
	return { flashedKey, flash }
}

const UNIT_KEY_PREFIX = 'commera_pos:unit:'
const rememberedUnits = reactive(readRememberedUnits())

function readRememberedUnits() {
	try {
		return Object.fromEntries(
			Object.keys(localStorage)
				.filter((key) => key.startsWith(UNIT_KEY_PREFIX))
				.map((key) => [key.slice(UNIT_KEY_PREFIX.length), localStorage.getItem(key)])
		)
	} catch {
		return {}
	}
}

export function getRememberedUnit(itemCode) {
	return rememberedUnits[itemCode] ?? null
}

export function rememberUnit(itemCode, uom) {
	rememberedUnits[itemCode] = uom
	try {
		localStorage.setItem(UNIT_KEY_PREFIX + itemCode, uom)
	} catch {
		// Private mode or blocked storage: the unit is remembered until the page reloads.
	}
}
