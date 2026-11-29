import logging

import httpx

from app.core.config import get_settings
from app.integrations.llm.base import LLMCompletionResult, LLMContext, LLMMessage
from app.integrations.llm.gemini import GeminiProvider
from app.integrations.llm.openai_compat import OpenAICompatibleProvider
from app.integrations.llm.rules_fallback import RulesFallbackProvider

logger = logging.getLogger("pathpilot.ai.registry")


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
