class SpeechError(Exception):
    pass


class STTProvider:
    name = "stt"

    def transcribe(self, *, audio: bytes, filename: str, content_type: str, language: str = "") -> dict:
        """Returns {"text": str, "language": str}."""
        raise NotImplementedError


class TTSProvider:
    name = "tts"

    def synthesize(self, *, text: str) -> tuple[bytes, str]:
        """Returns (audio bytes, content type)."""
        raise NotImplementedError
