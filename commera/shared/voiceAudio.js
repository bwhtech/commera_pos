export const UPLOAD_SAMPLE_RATE = 16000

const FRAME_SECONDS = 0.02
const EDGE_PADDING_SECONDS = 0.15
const LONG_PAUSE_SECONDS = 0.4
const KEPT_PAUSE_SECONDS = 0.25
const NOISE_PERCENTILE = 0.2
const NOISE_MULTIPLIER = 3
const MIN_SPEECH_RMS = 0.01
const PEAK_RATIO = 0.1

function frameEnergies(samples, frameLength) {
	const energies = new Float32Array(Math.ceil(samples.length / frameLength))
	for (let frame = 0; frame < energies.length; frame++) {
		const start = frame * frameLength
		const end = Math.min(start + frameLength, samples.length)
		let sum = 0
		for (let index = start; index < end; index++) sum += samples[index] * samples[index]
		energies[frame] = Math.sqrt(sum / (end - start))
	}
	return energies
}

function speechThreshold(energies) {
	const sorted = Float32Array.from(energies).sort()
	const noiseFloor = sorted[Math.floor(NOISE_PERCENTILE * (sorted.length - 1))]
	const peak = sorted[sorted.length - 1]
	// A clip that is nearly all speech has a "noise floor" made of speech; the peak cap keeps it from erasing itself.
	return Math.max(MIN_SPEECH_RMS, Math.min(noiseFloor * NOISE_MULTIPLIER, peak * PEAK_RATIO))
}

function keptFrames(isSpeech) {
	const framesFor = (seconds) => Math.round(seconds / FRAME_SECONDS)
	const first = isSpeech.indexOf(true)
	if (first === -1) return []
	const last = isSpeech.lastIndexOf(true)
	const padding = framesFor(EDGE_PADDING_SECONDS)
	const longPause = framesFor(LONG_PAUSE_SECONDS)
	const keptPause = framesFor(KEPT_PAUSE_SECONDS)
	const kept = []
	for (let frame = Math.max(0, first - padding); frame < first; frame++) kept.push(frame)
	let frame = first
	while (frame <= last) {
		if (isSpeech[frame]) {
			kept.push(frame++)
			continue
		}
		let pauseEnd = frame
		while (!isSpeech[pauseEnd]) pauseEnd++
		const pauseLength = pauseEnd - frame
		if (pauseLength > longPause) {
			const head = Math.ceil(keptPause / 2)
			for (let index = frame; index < frame + head; index++) kept.push(index)
			for (let index = pauseEnd - (keptPause - head); index < pauseEnd; index++) kept.push(index)
		} else {
			for (let index = frame; index < pauseEnd; index++) kept.push(index)
		}
		frame = pauseEnd
	}
	for (let index = last + 1; index <= Math.min(isSpeech.length - 1, last + padding); index++)
		kept.push(index)
	return kept
}

// Pauses are shrunk, never removed: the speech engine turns them into commas, and items are split on those.
export function trimSilence(samples, sampleRate) {
	const frameLength = Math.round(sampleRate * FRAME_SECONDS)
	const energies = frameEnergies(samples, frameLength)
	if (!energies.length) return new Float32Array(0)
	const threshold = speechThreshold(energies)
	const isSpeech = Array.from(energies, (energy) => energy > threshold)
	const frames = keptFrames(isSpeech)
	const trimmed = new Float32Array(frames.length * frameLength)
	let length = 0
	for (const frame of frames) {
		const chunk = samples.subarray(frame * frameLength, (frame + 1) * frameLength)
		trimmed.set(chunk, length)
		length += chunk.length
	}
	return trimmed.subarray(0, length)
}

export function encodeWav(samples, sampleRate) {
	const buffer = new ArrayBuffer(44 + samples.length * 2)
	const view = new DataView(buffer)
	const writeText = (offset, text) =>
		[...text].forEach((letter, index) => view.setUint8(offset + index, letter.charCodeAt(0)))
	writeText(0, 'RIFF')
	view.setUint32(4, 36 + samples.length * 2, true)
	writeText(8, 'WAVE')
	writeText(12, 'fmt ')
	view.setUint32(16, 16, true)
	view.setUint16(20, 1, true)
	view.setUint16(22, 1, true)
	view.setUint32(24, sampleRate, true)
	view.setUint32(28, sampleRate * 2, true)
	view.setUint16(32, 2, true)
	view.setUint16(34, 16, true)
	writeText(36, 'data')
	view.setUint32(40, samples.length * 2, true)
	samples.forEach((sample, index) => {
		const clamped = Math.max(-1, Math.min(1, sample))
		view.setInt16(44 + index * 2, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true)
	})
	return buffer
}

async function decodeToMono(recording, audioContext) {
	const decoded = await audioContext.decodeAudioData(await recording.arrayBuffer())
	const length = Math.max(1, Math.ceil(decoded.duration * UPLOAD_SAMPLE_RATE))
	const offline = new OfflineAudioContext(1, length, UPLOAD_SAMPLE_RATE)
	const source = offline.createBufferSource()
	source.buffer = decoded
	source.connect(offline.destination)
	source.start()
	const rendered = await offline.startRendering()
	return { samples: rendered.getChannelData(0), recordedSeconds: decoded.duration }
}

export async function prepareRecording(recording, audioContext) {
	const { samples, recordedSeconds } = await decodeToMono(recording, audioContext)
	const trimmed = trimSilence(samples, UPLOAD_SAMPLE_RATE)
	const sentSeconds = trimmed.length / UPLOAD_SAMPLE_RATE
	const blob = trimmed.length
		? new Blob([encodeWav(trimmed, UPLOAD_SAMPLE_RATE)], { type: 'audio/wav' })
		: null
	return { blob, recordedSeconds, sentSeconds }
}
