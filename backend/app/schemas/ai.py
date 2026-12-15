import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.health import MetaInfo
from app.schemas.profile import ResumeAutofillData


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
    methodology_note: str = (
        "Calculated from PyMuPDF text extraction and canonical skill/section keyword overlap — "
        "this is a transparent skill checklist, not an employer ATS score."
    )
    created_at: datetime


class ResumeAnalysisResponse(BaseModel):
    data: ResumeAnalysisRead
    meta: MetaInfo


class ResumeAnalysisListResponse(BaseModel):
    data: list[ResumeAnalysisRead]
    meta: MetaInfo
