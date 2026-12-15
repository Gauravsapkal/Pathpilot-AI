import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.health import MetaInfo
from app.schemas.profile import ExperienceEntry, ProjectEntry, ResumeAutofillData, SkillItemInput


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="Career Guidance Chat", min_length=1, max_length=180)
    career_id: str | None = Field(
        default=None, description="Optional target career UUID or slug"
    )


class ConversationUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    is_archived: bool | None = None


class MessageCreateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2500)


class AIMessageRead(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    provider_used: str
    is_fallback: bool
    tokens_used: int | None = None
    created_at: datetime


class AIConversationSummary(BaseModel):
    id: uuid.UUID
    title: str
    career_id: uuid.UUID | None = None
    career_title: str | None = None
    used_profile_context: bool
    is_archived: bool = False
    active_provider_mode: str
    created_at: datetime
    updated_at: datetime


class AIConversationDetail(AIConversationSummary):
    messages: list[AIMessageRead]


class ConversationCreateResponse(BaseModel):
    data: AIConversationSummary
    meta: MetaInfo


class ConversationListResponse(BaseModel):
    data: list[AIConversationSummary]
    meta: MetaInfo


class MessageListResponse(BaseModel):
    data: AIConversationDetail
    meta: MetaInfo


class SendMessageResult(BaseModel):
    conversation_id: uuid.UUID
    user_message: AIMessageRead
    assistant_message: AIMessageRead
    used_profile_context: bool
    disclaimer: str = (
        "AI responses offer guidance for planning and reflection; verify employer "
        "requirements and academic eligibility independently."
    )


class SendMessageResponse(BaseModel):
    data: SendMessageResult
    meta: MetaInfo


class ResumeSectionDiagnostic(BaseModel):
    section: str
    status: Literal["strong", "needs_work", "missing"]
    summary: str
    recommendation: str


class MissingSkillRecommendation(BaseModel):
    skill: str
    priority: Literal["core", "recommended"]
    integration_tip: str


class BulletUpgradeSuggestion(BaseModel):
    original: str
    improved: str
    reason: str


class ResumeProReport(BaseModel):
    document_verdict: str
    overall_score: int = Field(ge=0, le=100)
    role_skill_match_pct: int = Field(ge=0, le=100)
    section_completeness_pct: int = Field(ge=0, le=100)
    impact_strength_pct: int = Field(ge=0, le=100)
    ats_readability_pct: int = Field(ge=0, le=100)
    word_count: int = Field(ge=0)
    quantified_bullets_count: int = Field(ge=0)
    section_diagnostics: list[ResumeSectionDiagnostic] = Field(default_factory=list)
    missing_skill_plan: list[MissingSkillRecommendation] = Field(default_factory=list)
    bullet_upgrades: list[BulletUpgradeSuggestion] = Field(default_factory=list)
    professional_summary_draft: str = ""


class ResumeAnalysisRead(BaseModel):
    id: uuid.UUID
    file_name: str
    target_career_id: uuid.UUID | None = None
    target_career_title: str | None = None
    extracted_skills: list[str]
    extracted_education: list[str]
    extracted_projects: list[str]
    missing_keywords: list[str]
    suggestions: list[str]
    keyword_overlap_pct: int = Field(ge=0, le=100)
    pdf_retained: bool
    retention_notice: str
    autofill_preview: ResumeAutofillData | None = None
    pro_report: ResumeProReport | None = None
    methodology_note: str = (
        "Calculated from PyMuPDF text extraction and canonical skill/section keyword overlap — "
        "this is a transparent skill checklist, not an employer ATS score."
    )
    created_at: datetime


class ResumeTailorRequest(BaseModel):
    analysis_id: uuid.UUID | None = None
    target_career_id: str | None = None
    skills_to_integrate: list[str] = Field(default_factory=list, max_length=25)
    tone: Literal["ats_technical", "fresher_impact", "executive"] = "ats_technical"
    full_name: str | None = Field(default=None, max_length=150)
    email: str | None = Field(default=None, max_length=180)
    phone: str | None = Field(default=None, max_length=40)
    location: str | None = Field(default=None, max_length=150)
    linkedin_url: str | None = Field(default=None, max_length=255)
    github_url: str | None = Field(default=None, max_length=255)
    summary_override: str | None = Field(default=None, max_length=1000)
    existing_skills: list[SkillItemInput] = Field(default_factory=list, max_length=40)
    education_lines: list[str] = Field(default_factory=list, max_length=8)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=10)
    experience: list[ExperienceEntry] = Field(default_factory=list, max_length=10)
    certifications: list[str] = Field(default_factory=list, max_length=12)


class TailoredSkillCategory(BaseModel):
    category: str
    skills: list[str]


class TailoredResumeProject(BaseModel):
    title: str
    tech_stack: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)
    url: str | None = None


class TailoredResumeExperience(BaseModel):
    role: str
    organization: str
    duration: str = ""
    bullets: list[str] = Field(default_factory=list)


class TailoredResumeData(BaseModel):
    full_name: str
    headline: str
    contact_line: str
    target_role_title: str
    professional_summary: str
    skill_categories: list[TailoredSkillCategory] = Field(default_factory=list)
    upgraded_projects: list[TailoredResumeProject] = Field(default_factory=list)
    upgraded_experience: list[TailoredResumeExperience] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    integrated_skills: list[str] = Field(default_factory=list)
    generation_mode: Literal["gemini_ai", "rules_builder"] = "rules_builder"
    honesty_note: str = (
        "Review all tailored bullets carefully and only keep skills or metrics you can "
        "demonstrate accurately in interviews."
    )


class ResumeTailorResponse(BaseModel):
    data: TailoredResumeData
    meta: MetaInfo


class ResumeAnalysisResponse(BaseModel):
    data: ResumeAnalysisRead
    meta: MetaInfo


class ResumeAnalysisListResponse(BaseModel):
    data: list[ResumeAnalysisRead]
    meta: MetaInfo
