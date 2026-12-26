"""Adapter for any OpenAI-compatible Chat Completions API: OpenAI, Groq, OpenRouter, Together, Google Gemini's
OpenAI-compatible endpoint, Ollama, LM Studio, vLLM. Configure with AI_BASE_URL, AI_API_KEY and AI_MODEL.

NOTE: written against the public API contract; it has not been exercised against a live provider in this repo."""
import httpx

from .base import AIProviderError, LLMProvider


class OpenAICompatibleProvider(LLMProvider):
    def __init__(self, *, api_key, base_url, model, timeout=60, json_mode=True, transport=None):
        if not model:
            raise AIProviderError("AI_MODEL is not set.")
        self.name = f"openai_compatible:{model}"
        self.api_key, self.base_url, self.model = api_key, base_url.rstrip("/"), model
        self.timeout, self.json_mode, self.transport = timeout, json_mode, transport

    def complete(self, *, system, user, max_tokens=2000, temperature=0.3):
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if self.json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                response = client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Could not reach the AI provider: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            raise AIProviderError(f"AI provider returned HTTP {response.status_code}.")
        try:
            return response.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise AIProviderError("Unexpected response shape from the AI provider.") from exc
