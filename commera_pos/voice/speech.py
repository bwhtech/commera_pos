import io
import json
import wave

import frappe
import requests
from frappe import _
from frappe.utils import cstr, flt

from commera_pos.context import get_pos_settings

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_MODEL = "saaras:v4"
SARVAM_MODE = "transcribe"
SARVAM_LANGUAGE = "hi-IN"
SARVAM_INR_PER_MINUTE = 0.49
REQUEST_TIMEOUT_SECONDS = 15
MAX_AUDIO_BYTES = 5 * 1024 * 1024
MAX_AUDIO_SECONDS = 30
MAX_KEYTERMS = 50
MAX_KEYTERM_LENGTH = 64
LOGGED_BODY_LENGTH = 2000


class SpeechServiceError(frappe.ValidationError):
	pass


def transcribe(audio_bytes: bytes, file_name: str, keyterms: list[str] | None = None) -> dict:
	seconds = get_audio_seconds(audio_bytes)
	api_key = get_api_key()
	try:
		response = requests.post(
			SARVAM_STT_URL,
			headers={"api-subscription-key": api_key},
			files={"file": (file_name, audio_bytes, "audio/wav")},
			data={
				"model": SARVAM_MODEL,
				"mode": SARVAM_MODE,
				"language_code": SARVAM_LANGUAGE,
				"keyterms": json.dumps((keyterms or [])[:MAX_KEYTERMS], ensure_ascii=False),
			},
			timeout=REQUEST_TIMEOUT_SECONDS,
		)
	except requests.Timeout:
		frappe.log_error(title="Sarvam speech-to-text timed out", message=f"{seconds:g} s of audio")
		throw_service_error(_("The speech service took too long to answer. Try again."))
	except requests.RequestException as error:
		frappe.log_error(title="Sarvam speech-to-text unreachable", message=cstr(error))
		throw_service_error(_("Could not reach the speech service. Check the internet and try again."))

	if response.status_code in (401, 403):
		log_response("Sarvam speech-to-text rejected the API key", response)
		throw_service_error(_("The speech service rejected the API key. Check it in Commera POS Settings."))
	if response.status_code != 200:
		log_response("Sarvam speech-to-text failed", response)
		throw_service_error(
			_("The speech service returned an error ({0}). Try again.").format(response.status_code)
		)
	try:
		data = response.json()
	except ValueError:
		log_response("Sarvam speech-to-text sent a body that is not JSON", response)
		throw_service_error(_("The speech service sent a reply that could not be read. Try again."))

	return {
		"transcript": cstr(data.get("transcript")).strip(),
		"request_id": data.get("request_id"),
		"seconds": seconds,
		"cost_inr": flt(seconds / 60 * SARVAM_INR_PER_MINUTE, 4),
	}


def get_audio_seconds(audio_bytes: bytes) -> float:
	if not audio_bytes:
		frappe.throw(_("The recording is empty."), title=_("No audio"))
	if len(audio_bytes) > MAX_AUDIO_BYTES:
		frappe.throw(
			_("The recording is larger than {0} MB. Record a shorter order.").format(
				MAX_AUDIO_BYTES // (1024 * 1024)
			),
			title=_("Recording too large"),
		)
	try:
		with wave.open(io.BytesIO(audio_bytes)) as recording:
			seconds = recording.getnframes() / recording.getframerate()
	except (wave.Error, EOFError, ZeroDivisionError):
		frappe.throw(_("The recording must be a WAV file."), title=_("Unsupported audio"))
	if seconds > MAX_AUDIO_SECONDS:
		frappe.throw(
			_("The recording is {0} seconds long. Keep an order under {1} seconds.").format(
				round(seconds), MAX_AUDIO_SECONDS
			),
			title=_("Recording too long"),
		)
	return round(seconds, 3)


def get_api_key() -> str:
	api_key = get_pos_settings().get_password("sarvam_api_key", raise_exception=False)
	if not api_key:
		frappe.throw(
			_("Add the Sarvam API key in Commera POS Settings to use voice billing."),
			title=_("Voice billing not set up"),
		)
	return api_key


def log_response(title: str, response: requests.Response):
	frappe.log_error(
		title=title, message=f"HTTP {response.status_code}\n{response.text[:LOGGED_BODY_LENGTH]}"
	)


def throw_service_error(message: str):
	frappe.throw(message, SpeechServiceError, title=_("Speech service"))
