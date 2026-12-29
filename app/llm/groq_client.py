from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any
from urllib import error, request

from app.core.config import get_settings

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


@dataclass(frozen=True)
class LLMResponse:
    content: str
    model: str
    provider: str
    used_fallback: bool
    error: str | None = None


class GroqClient:
    """Thin Groq client with safe fallback when API key or network is unavailable."""

    def __init__(self, api_key: str | None = None, model: str | None = None, timeout_s: float = 20.0) -> None:
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.groq_api_key
        self.model = model or settings.groq_model
        self.timeout_s = timeout_s

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    def generate(self, prompt: str, system_prompt: str = "You are a concise, helpful AI agent.") -> LLMResponse:
        if not self.is_configured:
            return LLMResponse(
                content=f"[fallback] {prompt.strip()}",
                model=self.model,
                provider="local-stub",
                used_fallback=True,
                error="GROQ_API_KEY not set",
            )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            GROQ_CHAT_COMPLETIONS_URL,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "agentic-ai-suite/0.1",
            },
        )

        try:
            with request.urlopen(req, timeout=self.timeout_s) as resp:
                data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices") or []
            message = (choices[0] or {}).get("message") or {}
            content = (message.get("content") or "").strip()
            if not content:
                return LLMResponse(
                    content=f"[fallback] {prompt.strip()}",
                    model=self.model,
                    provider="groq",
                    used_fallback=True,
                    error="empty response from Groq",
                )
            return LLMResponse(
                content=content,
                model=data.get("model") or self.model,
                provider="groq",
                used_fallback=False,
            )
        except error.HTTPError as exc:
            return LLMResponse(
                content=f"[fallback] {prompt.strip()}",
                model=self.model,
                provider="groq",
                used_fallback=True,
                error=f"HTTP {exc.code}",
            )
        except Exception as exc:
            return LLMResponse(
                content=f"[fallback] {prompt.strip()}",
                model=self.model,
                provider="groq",
                used_fallback=True,
                error=type(exc).__name__,
            )
