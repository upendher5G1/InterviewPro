"""Speech-to-text / text-to-speech behind interfaces. The default is "browser": the candidate's browser does the
speech recognition and synthesis (Web Speech API) and the server only receives text. A server provider is optional."""
from django.conf import settings

from .base import SpeechError, STTProvider, TTSProvider


def get_stt_provider(transport=None):
    if settings.STT_PROVIDER == "browser":
        return None
    if settings.STT_PROVIDER == "openai_compatible":
        from .openai_compatible import OpenAICompatibleSTT
        return OpenAICompatibleSTT(api_key=settings.SPEECH_API_KEY, base_url=settings.SPEECH_BASE_URL,
                                   model=settings.STT_MODEL, transport=transport)
    raise SpeechError(f"Unknown STT_PROVIDER '{settings.STT_PROVIDER}'.")


def get_tts_provider(transport=None):
    if settings.TTS_PROVIDER == "browser":
        return None
    if settings.TTS_PROVIDER == "openai_compatible":
        from .openai_compatible import OpenAICompatibleTTS
        return OpenAICompatibleTTS(api_key=settings.SPEECH_API_KEY, base_url=settings.SPEECH_BASE_URL,
                                   model=settings.TTS_MODEL, voice=settings.TTS_VOICE, transport=transport)
    raise SpeechError(f"Unknown TTS_PROVIDER '{settings.TTS_PROVIDER}'.")


__all__ = ["get_stt_provider", "get_tts_provider", "SpeechError", "STTProvider", "TTSProvider"]
