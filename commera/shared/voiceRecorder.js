import { onBeforeUnmount, ref } from 'vue'
import { __ } from '@commera/admin'

const TICK_MS = 50
const SILENCE_STOP_MS = 1500
const MAX_RECORDING_MS = 30000
const SPEECH_TICKS = 3
const MIN_SPEECH_RMS = 0.015
const NOISE_MULTIPLIER = 3
const NOISE_RISE = 0.01

function microphoneError(error) {
	if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
		return __('The microphone needs an HTTPS address.')
	}
	if (error?.name === 'NotAllowedError' || error?.name === 'SecurityError') {
		return __('Microphone access is blocked. Allow it in the browser and try again.')
	}
	if (error?.name === 'NotFoundError' || error?.name === 'OverconstrainedError') {
		return __('No microphone found. Connect one and try again.')
	}
	return __('The microphone could not be started. Try again.')
}

export function useVoiceRecorder() {
	const recording = ref(false)
	const level = ref(0)
	let audioContext = null
	let stream = null
	let recorder = null
	let chunks = []
	let ticker = null
	let startedAt = 0
	let finished = null

	function readLevel(analyser, samples, listener) {
		analyser.getFloatTimeDomainData(samples)
		let sum = 0
		for (const sample of samples) sum += sample * sample
		const rms = Math.sqrt(sum / samples.length)
		level.value = Math.min(1, Math.sqrt(rms) * 2.5)
		listener.noiseFloor =
			rms < listener.noiseFloor ? rms : listener.noiseFloor + (rms - listener.noiseFloor) * NOISE_RISE
		const now = performance.now()
		if (rms > Math.max(MIN_SPEECH_RMS, listener.noiseFloor * NOISE_MULTIPLIER)) {
			listener.loudTicks += 1
			listener.lastLoudAt = now
		} else {
			listener.loudTicks = 0
		}
		if (listener.loudTicks >= SPEECH_TICKS) listener.heardSpeech = true
		const silentTooLong = listener.heardSpeech && now - listener.lastLoudAt > SILENCE_STOP_MS
		if (silentTooLong || now - startedAt > MAX_RECORDING_MS) stop()
	}

	async function start() {
		try {
			stream = await navigator.mediaDevices.getUserMedia({
				audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
			})
		} catch (error) {
			throw new Error(microphoneError(error))
		}
		audioContext ??= new AudioContext()
		await audioContext.resume()
		const analyser = audioContext.createAnalyser()
		analyser.fftSize = 1024
		const input = audioContext.createMediaStreamSource(stream)
		input.connect(analyser)
		const samples = new Float32Array(analyser.fftSize)
		const listener = { noiseFloor: Infinity, loudTicks: 0, lastLoudAt: 0, heardSpeech: false }

		chunks = []
		recorder = new MediaRecorder(stream)
		recorder.addEventListener('dataavailable', (event) => event.data.size && chunks.push(event.data))
		finished = new Promise((resolve) =>
			recorder.addEventListener('stop', () => {
				input.disconnect()
				resolve(new Blob(chunks, { type: recorder.mimeType }))
			}),
		)
		recorder.start()
		startedAt = performance.now()
		recording.value = true
		ticker = setInterval(() => readLevel(analyser, samples, listener), TICK_MS)
		return finished
	}

	function stop() {
		clearInterval(ticker)
		level.value = 0
		recording.value = false
		if (recorder?.state === 'recording') recorder.stop()
		stream?.getTracks().forEach((track) => track.stop())
		stream = null
	}

	onBeforeUnmount(() => {
		stop()
		audioContext?.close()
		audioContext = null
	})

	return { recording, level, start, stop, getAudioContext: () => audioContext }
}
