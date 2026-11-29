"""Server-side LLM provider abstraction with consent gate and rules-based fallback."""

from app.integrations.llm.base import LLMCompletionResult, LLMContext, LLMMessage, LLMProvider
from app.integrations.llm.registry import generate_assistant_reply, resolve_active_provider_label

__all__ = [
    "LLMCompletionResult",
    "LLMContext",
    "LLMMessage",
    "LLMProvider",
    "generate_assistant_reply",
    "resolve_active_provider_label",
]
