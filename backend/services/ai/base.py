"""Provider-independent LLM interface. Concrete providers only implement `complete`."""
import json
import re
from abc import ABC, abstractmethod


class AIProviderError(Exception):
    """Raised for any provider failure (network, HTTP error, malformed reply)."""


class LLMProvider(ABC):
    name = "base"

    @abstractmethod
    def complete(self, *, system: str, user: str, max_tokens: int = 2000, temperature: float = 0.3) -> str:
        """Return the model's text reply."""

    def complete_json(self, **kwargs) -> dict:
        return parse_json(self.complete(**kwargs))


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_json(text: str):
    """Parse JSON from a model reply, tolerating markdown fences and leading or trailing prose."""
    cleaned = _FENCE.sub("", (text or "").strip())
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start, end = cleaned.find(open_ch), cleaned.rfind(close_ch)
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start:end + 1])
            except json.JSONDecodeError:
                continue
    raise AIProviderError("The model did not return valid JSON.")
