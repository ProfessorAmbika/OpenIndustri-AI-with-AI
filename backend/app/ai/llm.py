"""Optional language-model providers (standard library only, no extra packages).

Configure with environment variables:

  OI_AI_PROVIDER   none (default) | anthropic | ollama | openai_compatible
  OI_AI_MODEL      model name (defaults per provider, see DEFAULT_MODELS)
  OI_AI_BASE_URL   base URL for ollama / openai_compatible servers
  OI_AI_API_KEY    API key (ANTHROPIC_API_KEY is also accepted for anthropic)
  OI_AI_TIMEOUT    request timeout in seconds (default 25)

With ``none`` the platform stays 100% local and offline: every agent still
works, only the free-text narrative is omitted.
"""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Protocol

log = logging.getLogger("openindustri.ai")

DEFAULT_MODELS = {
    "anthropic": "claude-sonnet-5-5",
    "ollama": "llama3.1",
    "openai_compatible": "local-model",
}
DEFAULT_BASE_URLS = {
    "anthropic": "https://api.anthropic.com",
    "ollama": "http://127.0.0.1:11434",
    "openai_compatible": "http://127.0.0.1:1234",
}


class LLMError(RuntimeError):
    pass


class Provider(Protocol):
    name: str
    model: str

    def complete(self, system: str, user: str, max_tokens: int = 900) -> str: ...


class _HttpProvider:
    name = "base"

    def __init__(self, model: str, base_url: str, api_key: str | None, timeout: float):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def _post(self, path: str, body: dict, headers: dict[str, str]) -> dict:
        req = urllib.request.Request(
            self.base_url + path, data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"content-type": "application/json", **headers},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310 - URL comes from admin config
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise LLMError(f"{self.name} HTTP {e.code}") from e
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
            raise LLMError(f"{self.name} unreachable: {e}") from e


class AnthropicProvider(_HttpProvider):
    name = "anthropic"

    def complete(self, system: str, user: str, max_tokens: int = 900) -> str:
        if not self.api_key:
            raise LLMError("anthropic: no API key configured (set ANTHROPIC_API_KEY or OI_AI_API_KEY)")
        data = self._post("/v1/messages", {
            "model": self.model, "max_tokens": max_tokens, "temperature": 0.2, "system": system,
            "messages": [{"role": "user", "content": user}],
        }, {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"})
        parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
        if not parts:
            raise LLMError("anthropic: empty response")
        return "".join(parts)


class OllamaProvider(_HttpProvider):
    name = "ollama"

    def complete(self, system: str, user: str, max_tokens: int = 900) -> str:
        data = self._post("/api/chat", {
            "model": self.model, "stream": False, "format": "json",
            "options": {"temperature": 0.2, "num_predict": max_tokens},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }, {})
        text = (data.get("message") or {}).get("content")
        if not text:
            raise LLMError("ollama: empty response")
        return text


class OpenAICompatibleProvider(_HttpProvider):
    """Any server exposing /v1/chat/completions (LM Studio, vLLM, llama.cpp server, ...)."""

    name = "openai_compatible"

    def complete(self, system: str, user: str, max_tokens: int = 900) -> str:
        headers = {"authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        data = self._post("/v1/chat/completions", {
            "model": self.model, "temperature": 0.2, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }, headers)
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError("openai_compatible: malformed response") from e


PROVIDERS = {"anthropic": AnthropicProvider, "ollama": OllamaProvider, "openai_compatible": OpenAICompatibleProvider}


def make_provider(provider: str, model: str | None, base_url: str | None, api_key: str | None, timeout: float) -> Provider | None:
    provider = (provider or "none").strip().lower()
    if provider in ("", "none", "off", "disabled"):
        return None
    cls = PROVIDERS.get(provider)
    if cls is None:
        log.warning("Unknown OI_AI_PROVIDER %r - AI narratives disabled", provider)
        return None
    return cls(model or DEFAULT_MODELS[provider], base_url or DEFAULT_BASE_URLS[provider], api_key, timeout)
