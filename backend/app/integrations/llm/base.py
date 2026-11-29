from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(slots=True)
class LLMMessage:
    role: str
    content: str


@dataclass(slots=True)
class LLMContext:
    """Minimized non-PII student & career context passed to assistant providers."""

    education_level: str | None = None
    skills: list[str] = field(default_factory=list)
    interests: list[str] = field(default_factory=list)
    target_career_title: str | None = None
    target_career_required_skills: list[str] = field(default_factory=list)
    target_career_missing_skills: list[str] = field(default_factory=list)


@dataclass(slots=True)
class LLMCompletionResult:
    content: str
    provider_used: str
    is_fallback: bool
    tokens_used: int | None = None


class LLMProvider(ABC):
    """Abstract interface for server-side AI Career Assistant providers."""

    provider_key: str

    @abstractmethod
    def generate_reply(
        self,
        *,
        user_prompt: str,
        history: list[LLMMessage],
        context: LLMContext | None,
    ) -> LLMCompletionResult:
        """Generate a career guidance response."""
