import logging
from collections.abc import Iterator

import httpx

from app.core.config import get_settings
from app.integrations.llm.base import (
    LLMCompletionResult,
    LLMContext,
    LLMMessage,
)
from app.integrations.llm.gemini import GeminiProvider
from app.integrations.llm.openai_compat import OpenAICompatibleProvider
from app.integrations.llm.rules_fallback import RulesFallbackProvider

logger = logging.getLogger("pathpilot.ai.registry")


def _chunk_text(text: str, chunk_size: int = 24) -> Iterator[str]:
    for idx in range(0, len(text), chunk_size):
        yield text[idx : idx + chunk_size]


def stream_assistant_reply(
    *,
    ai_data_consent: bool,
    user_prompt: str,
    history: list[LLMMessage],
    context: LLMContext | None,
    http_client: httpx.Client | None = None,
) -> Iterator[dict[str, object]]:
    """Yield incremental response chunks and final completion metadata."""
    fallback = RulesFallbackProvider()
    if not ai_data_consent:
        res = fallback.generate_reply(
            user_prompt=user_prompt,
            history=history,
            context=context,
        )
        for piece in _chunk_text(res.content):
            yield {"delta": piece}
        yield {
            "final": res.content,
            "provider_used": res.provider_used,
            "is_fallback": res.is_fallback,
            "tokens_used": res.tokens_used,
        }
        return

    provider_label = resolve_active_provider_label(ai_data_consent=True)
    if provider_label == "gemini":
        try:
            parts: list[str] = []
            last_tokens: int | None = None
            for delta, tok in GeminiProvider(client=http_client).stream_reply(
                user_prompt=user_prompt,
                history=history,
                context=context,
            ):
                parts.append(delta)
                if tok is not None:
                    last_tokens = tok
                yield {"delta": delta}
            full_text = "".join(parts).strip()
            if full_text:
                yield {
                    "final": full_text,
                    "provider_used": "gemini",
                    "is_fallback": False,
                    "tokens_used": last_tokens,
                }
                return
        except Exception as exc:
            logger.warning("Gemini streaming failed; falling back to rules/full reply: %s", exc)

    res = generate_assistant_reply(
        ai_data_consent=ai_data_consent,
        user_prompt=user_prompt,
        history=history,
        context=context,
        http_client=http_client,
    )
    for piece in _chunk_text(res.content):
        yield {"delta": piece}
    yield {
        "final": res.content,
        "provider_used": res.provider_used,
        "is_fallback": res.is_fallback,
        "tokens_used": res.tokens_used,
    }


def resolve_active_provider_label(ai_data_consent: bool) -> str:
    """Describe which AI backend will execute for the given consent setting."""
    settings = get_settings()
    if not ai_data_consent:
        return "rules_demo"
    if settings.llm_provider == "gemini" and settings.gemini_api_key:
        return "gemini"
    if settings.llm_provider == "openai_compatible" and settings.openai_api_key:
        return "openai_compatible"
    if settings.gemini_api_key:
        return "gemini"
    if settings.openai_api_key:
        return "openai_compatible"
    return "rules_demo"


def generate_assistant_reply(
    *,
    ai_data_consent: bool,
    user_prompt: str,
    history: list[LLMMessage],
    context: LLMContext | None,
    http_client: httpx.Client | None = None,
) -> LLMCompletionResult:
    """Enforce consent gate, call configured LLM provider, or fall back transparently."""
    fallback = RulesFallbackProvider()
    if not ai_data_consent:
        # Strict privacy boundary: never invoke external LLMs when consent is disabled.
        return fallback.generate_reply(
            user_prompt=user_prompt,
            history=history,
            context=context,
        )

    provider_label = resolve_active_provider_label(ai_data_consent=True)
    if provider_label == "rules_demo":
        return fallback.generate_reply(
            user_prompt=user_prompt,
            history=history,
            context=context,
        )

    try:
        if provider_label == "gemini":
            return GeminiProvider(client=http_client).generate_reply(
                user_prompt=user_prompt,
                history=history,
                context=context,
            )
        return OpenAICompatibleProvider(client=http_client).generate_reply(
            user_prompt=user_prompt,
            history=history,
            context=context,
        )
    except Exception as exc:
        logger.warning("External LLM provider %s failed; falling back: %s", provider_label, exc)
        return fallback.generate_reply(
            user_prompt=user_prompt,
            history=history,
            context=context,
        )
