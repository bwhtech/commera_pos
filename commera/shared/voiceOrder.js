import { ref } from 'vue'
import { __, useMethodAction, usePlugin } from '@commera/admin'
import { VOICE_API } from './api'
import { useBill } from './bill'
import { shrinkPhoto } from './listPhoto'
import { prepareRecording } from './voiceAudio'
import { useVoiceRecorder } from './voiceRecorder'

const TRANSCRIPT_VISIBLE = 8000

// Module scope: the first added line gives the bill its own route, which remounts the billing screen.
const reading = ref(false)
const problem = ref('')
const transcript = ref('')
const picks = ref([])
const pickedSearch = ref(null)
const readingPhoto = ref('')
const listPhoto = ref(null)
const photoPanelOpen = ref(false)
let transcriptTimer = null
let photoRequest = null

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
async function sendOrderFile(method, form, signal) {
	let response
	try {
		response = await fetch(`/api/method/${VOICE_API}${method}`, {
			method: 'POST',
			body: form,
			signal,
			headers: { Accept: 'application/json', 'X-Frappe-CSRF-Token': window.csrf_token ?? '' },
		})
	} catch (error) {
		if (error.name === 'AbortError') throw error
		throw new Error(__('No connection. Try again.'))
	}
	const body = await response.json().catch(() => ({}))
	if (!response.ok || !body.message) {
		throw new Error(serverMessage(body) || __('The order could not be read. Try again.'))
	}
	return body.message
}

function setListPhoto(photo) {
	if (listPhoto.value) URL.revokeObjectURL(listPhoto.value.url)
	listPhoto.value = photo
	photoPanelOpen.value = false
}

export function useListPhoto() {
	return { listPhoto, photoPanelOpen, picks, dismissListPhoto: () => setListPhoto(null) }
}

export function useVoiceOrder({ addLines }) {
	const recorder = useVoiceRecorder()
	const { bill } = useBill()
	const linkRequest = useMethodAction(`${VOICE_API}link_voice_log`, { quiet: true })
	const notSoldRequest = useMethodAction(`${VOICE_API}mark_not_sold`)
	const { toast } = usePlugin()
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
			const form = new FormData()
			form.append('audio', prepared.blob, 'order.wav')
			form.append('recorded_seconds', prepared.recordedSeconds.toFixed(2))
			if (billName) form.append('bill', billName)
			const order = await sendOrderFile('read_order', form)
			await applyOrder(order, billName, 'voice')
			showTranscript(order.transcript ?? '')
			if (!order.lines?.length) problem.value = __("Didn't catch that, try again")
		} catch (error) {
			problem.value = error?.message || __('The order could not be read. Try again.')
		} finally {
			reading.value = false
		}
	}

	async function applyOrder(order, billName, source) {
		const unmatched = await addLines(order.lines ?? [], source)
		const voiceLog = order.voice_log ?? null
		// A new bill only gets its name on the first save, which addLines waits for.
		if (!billName && voiceLog && bill.name) {
			linkRequest.submit({ voice_log: voiceLog, bill: bill.name }).catch((error) => console.error(error))
		}
		picks.value = [...picks.value, ...unmatched.map((pick) => ({ ...pick, voice_log: voiceLog }))]
	}

	async function readPhoto(file) {
		if (reading.value || recorder.recording.value || !file) return
		problem.value = ''
		let photo
		let quality
		try {
			;({ blob: photo, ...quality } = await shrinkPhoto(file))
		} catch {
			problem.value = __('That photo could not be opened. Take it again.')
			return
		}
		const url = URL.createObjectURL(photo)
		readingPhoto.value = url
		reading.value = true
		photoRequest = new AbortController()
		try {
			const billName = bill.name || null
			const form = new FormData()
			form.append('photo', photo, 'list.jpg')
			if (billName) form.append('bill', billName)
			const order = await sendOrderFile('read_list_photo', form, photoRequest.signal)
			await applyOrder(order, billName, 'photo')
			if (order.lines?.length) {
				setListPhoto({
					url,
					bill: bill.name,
					lineCount: order.lines.length,
					notSold: order.not_sold?.length ?? 0,
					warning: quality.blurry
						? __('Blurry photo: retake if lines look wrong')
						: quality.dark
							? __('Dark photo: retake if lines look wrong')
							: '',
				})
				return
			}
			problem.value = __('No items found in the photo. Take it again, closer and in good light.')
		} catch (error) {
			if (error.name !== 'AbortError') problem.value = error?.message || __('The photo could not be read. Try again.')
		} finally {
			if (listPhoto.value?.url !== url) URL.revokeObjectURL(url)
			reading.value = false
			readingPhoto.value = ''
			photoRequest = null
		}
	}

	function cancelPhoto() {
		photoRequest?.abort()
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

	function skipPick(pick) {
		picks.value = picks.value.filter((candidate) => candidate !== pick)
		if (!pick.heard) return
		toast.success(__('Skipped {0}', [pick.heard]), {
			action: { label: __("We don't sell this"), onClick: () => markNotSold(pick.heard) },
		})
	}

	async function markNotSold(heard) {
		try {
			await notSoldRequest.submit({ phrase: heard })
			toast.success(__('{0} will be skipped next time', [heard]))
		} catch {
			// The request already toasts the server's message.
		}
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
		readingPhoto,
		problem,
		transcript,
		picks,
		toggle,
		readPhoto,
		cancelPhoto,
		takePick,
		skipPick,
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
