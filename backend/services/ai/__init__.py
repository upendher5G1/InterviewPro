from django.conf import settings

from .base import AIProviderError
from .llm_service import LLMService
from .offline import OfflineService


def get_ai_service():
    """Return the configured service. Unknown or incomplete configuration raises AIProviderError at call time
    so the platform degrades visibly instead of silently pretending a provider is active."""
    provider = settings.AI_PROVIDER
    if provider == "mock":
        return OfflineService()
    if provider == "openai_compatible":
        from .openai_compatible import OpenAICompatibleProvider
        return LLMService(OpenAICompatibleProvider(
            api_key=settings.AI_API_KEY, base_url=settings.AI_BASE_URL, model=settings.AI_MODEL,
            timeout=settings.AI_TIMEOUT_SECONDS, json_mode=settings.AI_JSON_MODE))
    if provider == "anthropic":
        from .anthropic_provider import AnthropicProvider
        return LLMService(AnthropicProvider(api_key=settings.AI_API_KEY, model=settings.AI_MODEL,
                                            timeout=settings.AI_TIMEOUT_SECONDS))
    raise AIProviderError(f"Unknown AI_PROVIDER '{provider}'.")


__all__ = ["get_ai_service", "AIProviderError"]
