"""Adapter for Anthropic's Messages API. Requires AI_API_KEY and an explicit AI_MODEL.

NOTE: written against the public API contract; it has not been exercised against a live provider in this repo."""
import httpx

from .base import AIProviderError, LLMProvider


class AnthropicProvider(LLMProvider):
    def __init__(self, *, api_key, model, base_url="https://api.anthropic.com", timeout=60, transport=None):
        if not api_key:
            raise AIProviderError("AI_API_KEY is not set.")
        if not model:
            raise AIProviderError("AI_MODEL is not set.")
        self.name = f"anthropic:{model}"
        self.api_key, self.model, self.base_url = api_key, model, base_url.rstrip("/")
        self.timeout, self.transport = timeout, transport

    def complete(self, *, system, user, max_tokens=2000, temperature=0.3):
        payload = {"model": self.model, "max_tokens": max_tokens, "temperature": temperature, "system": system,
                   "messages": [{"role": "user", "content": user}]}
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                response = client.post(f"{self.base_url}/v1/messages", headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Could not reach the AI provider: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            raise AIProviderError(f"AI provider returned HTTP {response.status_code}.")
        try:
            blocks = response.json()["content"]
            return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        except (KeyError, ValueError, TypeError, AttributeError) as exc:
            raise AIProviderError("Unexpected response shape from the AI provider.") from exc
