from app.integrations.llm.base import (
    LLMCompletionResult,
    LLMContext,
    LLMMessage,
    LLMProvider,
)


class RulesFallbackProvider(LLMProvider):
    """Deterministic rules-based guidance used when LLM keys are unset or consent is off."""

    provider_key = "rules_demo"

    def generate_reply(
        self,
        *,
        user_prompt: str,
        history: list[LLMMessage],
        context: LLMContext | None,
    ) -> LLMCompletionResult:
        del history
        prompt_lower = user_prompt.lower()
        career = context.target_career_title if context else None
        missing = context.target_career_missing_skills if context else []
        skills = context.skills if context else []

        sections: list[str] = [
            "**[Rules-Based Demo Mode]** PathPilot AI generated this structured guidance locally "
            "without calling an external LLM."
        ]

        if any(tok in prompt_lower for tok in ("resume", "cv", "bullet", "ats", "project")):
            sections.append(
                "**Resume & Portfolio Guidance:**\n"
                "- Open bullet points with measurable impact (`Action + Tech + Outcome`, e.g., "
                "*Built a FastAPI + PostgreSQL API cutting query latency by 35%*).\n"
                "- Place your strongest 2 projects above extracurriculars and link live repos.\n"
                "- Run your PDF in **Resume Analyser** to check canonical skill keyword coverage."
            )
        elif any(tok in prompt_lower for tok in ("interview", "hr", "question", "prepare")):
            sections.append(
                "**Interview Preparation Plan:**\n"
                "- Practice 15–20 core technical fundamentals plus 3 STAR behavioral stories "
                "(Situation, Task, Action, Result).\n"
                "- Be ready to walk through tradeoffs in your top project schema or API design."
            )
        elif any(tok in prompt_lower for tok in ("roadmap", "learn", "skill", "gap", "study")):
            sections.append(
                "**Skill & Roadmap Strategy:**\n"
                "- Focus on 1–2 missing required skills at a time, pairing documentation study "
                "with a hands-on mini-project each week."
            )
        else:
            sections.append(
                "**Career Action Checklist:**\n"
                "- Complete your Student Profile and Career Assessment for ranked career matches.\n"
                "- Use **Skill Gaps** and **Learning Roadmap** to structure weekly milestones, "
                "then track applications under **Job Discovery**."
            )

        if career:
            career_line = f"**Target Career Context ({career}):**"
            if missing:
                career_line += (
                    f" Prioritize closing gaps in **{', '.join(missing[:4])}** first."
                )
            elif skills:
                career_line += (
                    f" Your existing skills ({', '.join(skills[:4])}) already cover core "
                    "foundations—focus on portfolio proof and mock interviews."
                )
            else:
                career_line += (
                    " Review the required skills on the Careers page and start Milestone 1 "
                    "in your Learning Roadmap."
                )
            sections.append(career_line)
        elif context is None:
            sections.append(
                "*Note:* Personalized profile context is currently omitted because AI Data Consent "
                "is disabled in Settings. You can opt in anytime under **Settings → Privacy & AI "
                "Consent**."
            )

        return LLMCompletionResult(
            content="\n\n".join(sections),
            provider_used=self.provider_key,
            is_fallback=True,
            tokens_used=None,
        )
