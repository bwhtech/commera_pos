import { ref } from 'vue'
import { __, useMethodAction } from '@commera/admin'
import { VOICE_API } from './api'
import { useBill } from './bill'
import { prepareRecording } from './voiceAudio'
import { useVoiceRecorder } from './voiceRecorder'

const TRANSCRIPT_VISIBLE = 8000

// Module scope: the first added line gives the bill its own route, which remounts the billing screen.
const reading = ref(false)
const problem = ref('')
const transcript = ref('')
const picks = ref([])
const pickedSearch = ref(null)
let transcriptTimer = null

function plainText(html) {
	return (new DOMParser().parseFromString(html || '', 'text/html').body.textContent || '').trim()
}

function serverMessage(body) {
	try {
		const messages = JSON.parse(body._server_messages || '[]').map((message) => {
			try {
				return JSON.parse(message).message
			} catch {
				return message
			}
		})
		const text = plainText(messages.filter(Boolean).join(' '))
		if (text) return text
	} catch {
		// Malformed messages fall through to the exception line.
	}
	return plainText(body.exception).replace(/^[\w.]+: /, '')
}

// frappe-ui calls cannot send a file, so this posts the form itself with the session's CSRF token.
async function sendRecording(blob, recordedSeconds, billName) {
	const form = new FormData()
	form.append('audio', blob, 'order.wav')
	form.append('recorded_seconds', recordedSeconds.toFixed(2))
	if (billName) form.append('bill', billName)
	let response
	try {
		response = await fetch(`/api/method/${VOICE_API}read_order`, {
			method: 'POST',
			body: form,
			headers: { Accept: 'application/json', 'X-Frappe-CSRF-Token': window.csrf_token ?? '' },
		})
	} catch {
		throw new Error(__('No connection. Try again.'))
	}
	const body = await response.json().catch(() => ({}))
	if (!response.ok || !body.message) {
		throw new Error(serverMessage(body) || __('The order could not be read. Try again.'))
	}
	return body.message
}

export function useVoiceOrder({ addLines }) {
	const recorder = useVoiceRecorder()
	const { bill } = useBill()
	const linkRequest = useMethodAction(`${VOICE_API}link_voice_log`, { quiet: true })
	let starting = false

	function showTranscript(text) {
		clearTimeout(transcriptTimer)
		transcript.value = text
		transcriptTimer = setTimeout(() => (transcript.value = ''), TRANSCRIPT_VISIBLE)
	}

	async function listen() {
		problem.value = ''
		let recording
		starting = true
		try {
			recording = await recorder.start()
		} catch (error) {
			problem.value = error.message
			return
		} finally {
			starting = false
		}
		reading.value = true
		try {
			const prepared = await prepareRecording(recording, recorder.getAudioContext())
			if (!prepared.blob) {
				problem.value = __("Didn't catch that, try again")
				return
			}
			const billName = bill.name || null
			const order = await sendRecording(prepared.blob, prepared.recordedSeconds, billName)
			const unmatched = await addLines(order.lines ?? [])
			const voiceLog = order.voice_log ?? null
			// A new bill only gets its name on the first save, which addLines waits for.
			if (!billName && voiceLog && bill.name) {
				linkRequest.submit({ voice_log: voiceLog, bill: bill.name }).catch((error) => console.error(error))
			}
			picks.value = [...picks.value, ...unmatched.map((pick) => ({ ...pick, voice_log: voiceLog }))]
			showTranscript(order.transcript ?? '')
			if (!order.lines?.length) problem.value = __("Didn't catch that, try again")
		} catch (error) {
			problem.value = error?.message || __('The order could not be read. Try again.')
		} finally {
			reading.value = false
		}
	}

	function toggle() {
		if (reading.value) return
		if (recorder.recording.value) return recorder.stop()
		if (!starting) listen()
	}

	function takePick(pick) {
		picks.value = picks.value.filter((candidate) => candidate !== pick)
		const search = pick.suggestions?.[0]?.item_name || pick.heard || ''
		pickedSearch.value = pick.heard ? { heard: pick.heard, voice_log: pick.voice_log, search, item_code: null } : null
		return search
	}

	function dismiss() {
		clearTimeout(transcriptTimer)
		picks.value = []
		transcript.value = ''
		problem.value = ''
	}

	return {
		recording: recorder.recording,
		level: recorder.level,
		reading,
		problem,
		transcript,
		picks,
		toggle,
		takePick,
		dismiss,
	}
}

export function usePickLearning() {
	const learnRequest = useMethodAction(`${VOICE_API}learn_alias`, { quiet: true })

	function arm(itemCode, searchText) {
		const picked = pickedSearch.value
		if (picked && itemCode && picked.search === (searchText || '').trim()) picked.item_code = itemCode
	}

	function learn(itemCode) {
		const picked = pickedSearch.value
		pickedSearch.value = null
		if (!picked?.item_code || picked.item_code !== itemCode) return
		learnRequest
			.submit({ heard: picked.heard, item_code: itemCode, voice_log: picked.voice_log })
			.catch((error) => console.error('learn_alias failed', error))
	}

	return { arm, learn }
}
