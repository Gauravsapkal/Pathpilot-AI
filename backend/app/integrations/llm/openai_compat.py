from typing import Any

import httpx

from app.core.config import get_settings
from app.integrations.llm.base import (
    LLMCompletionResult,
    LLMContext,
    LLMMessage,
    LLMProvider,
)
from app.integrations.llm.gemini import _SYSTEM_PREAMBLE, _format_context_block


class OpenAICompatibleProvider(LLMProvider):
    """Server-side OpenAI-compatible chat completions adapter."""

    provider_key = "openai_compatible"

    def __init__(self, *, client: httpx.Client | None = None) -> None:
        self._client = client

    def generate_reply(
        self,
        *,
        user_prompt: str,
        history: list[LLMMessage],
        context: LLMContext | None,
    ) -> LLMCompletionResult:
        settings = get_settings()
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")

        messages: list[dict[str, str]] = [
            {
                "role": "system",
                "content": f"{_SYSTEM_PREAMBLE}\n\n{_format_context_block(context)}",
            }
        ]
        for msg in history[-6:]:
            role = "assistant" if msg.role == "assistant" else "user"
            messages.append({"role": role, "content": msg.content[:1500]})
        messages.append({"role": "user", "content": user_prompt[:2000]})

        base_url = settings.openai_base_url.rstrip("/")
        url = f"{base_url}/chat/completions"

        owns_client = self._client is None
        http = self._client or httpx.Client(timeout=20.0)
        try:
            response = http.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.openai_model,
                    "messages": messages,
                    "temperature": 0.4,
                    "max_tokens": 700,
                },
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()
            choices = data.get("choices") or []
            if not choices:
                raise RuntimeError("OpenAI-compatible endpoint returned empty choices")
            text = str(choices[0].get("message", {}).get("content", "")).strip()
            if not text:
                raise RuntimeError("OpenAI-compatible endpoint returned empty content")
            usage = data.get("usage") or {}
            total_tokens = usage.get("total_tokens")
            return LLMCompletionResult(
                content=text,
                provider_used=self.provider_key,
                is_fallback=False,
                tokens_used=int(total_tokens) if isinstance(total_tokens, int) else None,
            )
        finally:
            if owns_client:
                http.close()
