"""OpenAI-compatible /audio/transcriptions and /audio/speech. Written against the public API contract; not exercised
against a live provider in this repo."""
import httpx

from .base import SpeechError, STTProvider, TTSProvider


def _headers(api_key):
    return {"Authorization": f"Bearer {api_key}"} if api_key else {}


class OpenAICompatibleSTT(STTProvider):
    def __init__(self, *, api_key, base_url, model, timeout=60, transport=None):
        self.name = f"openai_compatible:{model}"
        self.api_key, self.base_url, self.model = api_key, base_url.rstrip("/"), model
        self.timeout, self.transport = timeout, transport

    def transcribe(self, *, audio, filename, content_type, language=""):
        data = {"model": self.model, "response_format": "json"}
        if language:
            data["language"] = language
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                r = client.post(f"{self.base_url}/audio/transcriptions", headers=_headers(self.api_key), data=data,
                                files={"file": (filename, audio, content_type)})
        except httpx.HTTPError as exc:
            raise SpeechError(f"Could not reach the speech provider: {type(exc).__name__}") from exc
        if r.status_code >= 400:
            raise SpeechError(f"Speech provider returned HTTP {r.status_code}.")
        try:
            body = r.json()
            return {"text": str(body["text"]).strip(), "language": str(body.get("language") or language)}
        except (KeyError, ValueError, TypeError) as exc:
            raise SpeechError("Unexpected response from the speech provider.") from exc


class OpenAICompatibleTTS(TTSProvider):
    def __init__(self, *, api_key, base_url, model, voice, timeout=60, transport=None):
        self.name = f"openai_compatible:{model}"
        self.api_key, self.base_url, self.model, self.voice = api_key, base_url.rstrip("/"), model, voice
        self.timeout, self.transport = timeout, transport

    def synthesize(self, *, text):
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                r = client.post(f"{self.base_url}/audio/speech", headers=_headers(self.api_key),
                                json={"model": self.model, "input": text, "voice": self.voice, "response_format": "mp3"})
        except httpx.HTTPError as exc:
            raise SpeechError(f"Could not reach the speech provider: {type(exc).__name__}") from exc
        if r.status_code >= 400:
            raise SpeechError(f"Speech provider returned HTTP {r.status_code}.")
        return r.content, "audio/mpeg"
