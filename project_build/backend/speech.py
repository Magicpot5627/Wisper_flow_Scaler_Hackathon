"""Speech-to-text and text-to-speech: Sarvam first, Google as fallback, or a no-network stub."""
import base64
import logging

import httpx

from db import GOOGLE_API_KEY, SARVAM_API_KEY, STUB_AI

log = logging.getLogger("speech")
TIMEOUT = 8.0
SARVAM_SPEAKER = "priya"  # bulbul:v3 speaker; all v3 speakers accept all five app languages


def transcribe(audio: bytes, mime: str, language: str) -> str | None:
    if STUB_AI:
        # ponytail: in stub mode the "audio" is typed text from the frontend's stub-mode text box
        return audio.decode("utf-8", "ignore").strip() or None
    if not audio:
        return None
    for name, fn in (("sarvam", _sarvam_stt), ("google", _google_stt)):
        try:
            text = fn(audio, mime, language)
            if text and text.strip():
                return text.strip()
        except Exception:
            log.exception("%s speech-to-text failed", name)
    return None


def _sarvam_stt(audio: bytes, mime: str, language: str) -> str | None:
    r = httpx.post("https://api.sarvam.ai/speech-to-text",
                   headers={"api-subscription-key": SARVAM_API_KEY},
                   files={"file": ("speech.webm", audio, mime.split(";")[0])},
                   data={"model": "saaras:v4", "mode": "codemix", "language_code": language},
                   timeout=TIMEOUT)
    r.raise_for_status()
    return r.json().get("transcript")


def _google_stt(audio: bytes, mime: str, language: str) -> str | None:
    if not GOOGLE_API_KEY or "webm" not in mime:  # v1 can't read Safari's mp4 recordings
        return None
    r = httpx.post("https://speech.googleapis.com/v1/speech:recognize", params={"key": GOOGLE_API_KEY},
                   json={"config": {"encoding": "WEBM_OPUS", "sampleRateHertz": 48000, "languageCode": language},
                         "audio": {"content": base64.b64encode(audio).decode()}},
                   timeout=TIMEOUT)
    r.raise_for_status()
    return " ".join(res["alternatives"][0]["transcript"] for res in r.json().get("results", []))


def speak(text: str, language: str, rate: float = 0.85) -> tuple[str | None, str | None]:
    if STUB_AI or not text:
        return None, None
    text = text[:2500]
    for name, fn in (("sarvam", _sarvam_tts), ("google", _google_tts)):
        try:
            audio, mime = fn(text, language, rate)
            if audio:
                return audio, mime
        except Exception:
            log.exception("%s text-to-speech failed", name)
    return None, None


def _sarvam_tts(text: str, language: str, rate: float):
    r = httpx.post("https://api.sarvam.ai/text-to-speech",
                   headers={"api-subscription-key": SARVAM_API_KEY},
                   json={"text": text, "language_code": language, "model": "bulbul:v3",
                         "speaker": SARVAM_SPEAKER, "pace": max(0.5, min(2.0, rate))},
                   timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()["audios"][0], "audio/wav"


def _google_tts(text: str, language: str, rate: float):
    if not GOOGLE_API_KEY:
        return None, None
    r = httpx.post("https://texttospeech.googleapis.com/v1/text:synthesize", params={"key": GOOGLE_API_KEY},
                   json={"input": {"text": text}, "voice": {"languageCode": language},
                         "audioConfig": {"audioEncoding": "MP3", "speakingRate": rate}},
                   timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()["audioContent"], "audio/mpeg"
