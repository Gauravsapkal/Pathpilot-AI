import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.health import MetaInfo
from app.schemas.tpo import OpportunityStatus, OpportunityType, TPOApprovalStatus


class CareerDemandMetric(BaseModel):
    career: str
    students: int
    roadmaps: int


class PlatformAnalyticsOverview(BaseModel):
    total_users: int
    total_students: int
    verified_students: int
    total_admins: int
    total_tpos: int = 0
    pending_tpo_approvals: int = 0
    assessments_submitted: int
    total_careers: int
    total_skills: int
    total_resources: int
    total_projects: int
    total_interview_questions: int
    active_jobs_count: int
    saved_jobs_count: int
    applications_count: int
    ai_conversations_count: int
    ai_messages_count: int
    ai_fallback_messages_count: int
    resume_analyses_count: int
    career_demand: list[CareerDemandMetric]


class PlatformAnalyticsResponse(BaseModel):
    data: PlatformAnalyticsOverview
    meta: MetaInfo


class StudentRosterItem(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    is_verified: bool
    is_active: bool
    ai_data_consent: bool
    education_level: str | None = None
    profile_completion_pct: int = 0
    skill_count: int = 0
    created_at: datetime


class StudentRosterPage(BaseModel):
    items: list[StudentRosterItem]
    total: int
    page: int
    page_size: int


class StudentRosterResponse(BaseModel):
    data: StudentRosterPage
    meta: MetaInfo


class AdminCareerCreate(BaseModel):
    title: str = Field(min_length=2, max_length=150)
    slug: str | None = Field(default=None, max_length=120)
    category: str = Field(default="software", max_length=60)
    description: str = Field(min_length=10, max_length=4000)
    min_education_level: str = Field(default="undergraduate", max_length=40)
    experience_expectation: str = Field(default="Fresher / 0-1 years", max_length=150)


class AdminCareerUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, min_length=10, max_length=4000)
    is_active: bool | None = None


class AdminCareerItem(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    category: str
    min_education_level: str
    is_active: bool


class AdminCareerListResponse(BaseModel):
    data: list[AdminCareerItem]
    meta: MetaInfo


class AdminCareerResponse(BaseModel):
    data: AdminCareerItem
    meta: MetaInfo


class AdminSkillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="technical", max_length=80)
    aliases: list[str] = Field(default_factory=list)


class AdminSkillItem(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    category: str
    aliases: list[str]
    is_active: bool


class AdminSkillListResponse(BaseModel):
    data: list[AdminSkillItem]
    meta: MetaInfo


class AdminSkillResponse(BaseModel):
    data: AdminSkillItem
    meta: MetaInfo


class AdminResourceCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    url: str = Field(min_length=8, max_length=500)
    provider: str = Field(min_length=2, max_length=120)
    resource_type: Literal["docs", "course", "video", "guide", "practice"] = "docs"
    difficulty: Literal["beginner", "intermediate", "advanced"] = "beginner"
    is_free: bool = True


class AdminResourceUpdate(BaseModel):
    is_active: bool | None = None
    title: str | None = Field(default=None, min_length=2, max_length=200)


class AdminResourceItem(BaseModel):
    id: uuid.UUID
    title: str
    url: str
    provider: str
    resource_type: str
    difficulty: str
    is_free: bool
    is_active: bool


class AdminResourceListResponse(BaseModel):
    data: list[AdminResourceItem]
    meta: MetaInfo


class AdminResourceResponse(BaseModel):
    data: AdminResourceItem
    meta: MetaInfo


class AdminProjectCreate(BaseModel):
    career_slug: str = Field(min_length=2, max_length=120)
    title: str = Field(min_length=2, max_length=200)
    problem_statement: str = Field(min_length=10, max_length=2000)
    description: str = Field(min_length=10, max_length=3000)
    technologies: list[str] = Field(default_factory=list)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "beginner"
    estimated_hours: int = Field(default=12, ge=1, le=200)
    milestones: list[str] = Field(default_factory=list)


class AdminProjectUpdate(BaseModel):
    is_active: bool | None = None
    title: str | None = Field(default=None, min_length=2, max_length=200)


class AdminProjectItem(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    difficulty: str
    estimated_hours: int
    is_active: bool


class AdminProjectListResponse(BaseModel):
    data: list[AdminProjectItem]
    meta: MetaInfo


class AdminProjectResponse(BaseModel):
    data: AdminProjectItem
    meta: MetaInfo


class AdminQuestionCreate(BaseModel):
    career_slug: str | None = None
    category: Literal["technical", "hr", "behavioral"] = "technical"
    difficulty: Literal["beginner", "intermediate", "advanced"] = "beginner"
    question_text: str = Field(min_length=10, max_length=2000)
    guidance_points: list[str] = Field(default_factory=list)


class AdminQuestionUpdate(BaseModel):
    is_active: bool | None = None


class AdminQuestionItem(BaseModel):
    id: uuid.UUID
    category: str
    difficulty: str
    question_text: str
    is_active: bool


class AdminQuestionListResponse(BaseModel):
    data: list[AdminQuestionItem]
    meta: MetaInfo


class AdminQuestionResponse(BaseModel):
    data: AdminQuestionItem
    meta: MetaInfo


class AdminJobSourceUpdate(BaseModel):
    is_enabled: bool | None = None
    config: dict[str, Any] | None = None
    rate_limit_rpm: int | None = Field(default=None, ge=1, le=600)


class AdminJobSourceItem(BaseModel):
    id: uuid.UUID
    provider_key: str
    display_name: str
    is_enabled: bool
    config: dict[str, Any]
    attribution_text: str
    rate_limit_rpm: int
    health_status: str
    last_sync_at: datetime | None = None


class AdminJobSourceListResponse(BaseModel):
    data: list[AdminJobSourceItem]
    meta: MetaInfo


class AdminJobSourceResponse(BaseModel):
    data: AdminJobSourceItem
    meta: MetaInfo


class AdminJobSyncLogItem(BaseModel):
    id: uuid.UUID
    provider_key: str
    status: str
    fetched_count: int
    inserted_count: int
    updated_count: int
    expired_count: int
    error_summary: str | None = None
    started_at: datetime
    finished_at: datetime | None = None


class AdminJobSyncLogListResponse(BaseModel):
    data: list[AdminJobSyncLogItem]
    meta: MetaInfo


class AdminJobSyncLogResponse(BaseModel):
    data: AdminJobSyncLogItem
    meta: MetaInfo


class AuditLogItem(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    actor_email: str
    action: str
    resource_type: str
    resource_id: str
    changes: dict[str, Any]
    ip_hash: str | None = None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    data: list[AuditLogItem]
    meta: MetaInfo


class AdminTPOItem(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    official_email: str
    institution_name: str
    department: str
    designation: str
    contact_number: str
    approval_status: TPOApprovalStatus
    is_verified: bool
    is_active: bool
    approved_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime


class AdminTPOListResponse(BaseModel):
    data: list[AdminTPOItem]
    meta: MetaInfo


class AdminTPOResponse(BaseModel):
    data: AdminTPOItem
    meta: MetaInfo


class AdminTPOApprovalUpdate(BaseModel):
    approval_status: Literal["approved", "rejected", "suspended"]
    rejection_reason: str | None = Field(default=None, max_length=500)


class AdminTPOInviteRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    official_email: EmailStr
    institution_name: str = Field(min_length=2, max_length=220)
    department: str = Field(min_length=2, max_length=150)
    designation: str = Field(min_length=2, max_length=120)
    contact_number: str = Field(min_length=7, max_length=30)
    temporary_password: str = Field(min_length=10, max_length=128)

    @field_validator("temporary_password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        if not any(ch.isupper() for ch in value):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(ch.isdigit() for ch in value):
            raise ValueError("Password must contain at least one digit")
        return value


class AdminTPOOpportunityItem(BaseModel):
    id: uuid.UUID
    tpo_profile_id: uuid.UUID
    institution_name: str
    officer_email: str
    title: str
    company: str
    opportunity_type: OpportunityType
    opportunity_status: OpportunityStatus
    location: str
    deadline_at: datetime | None = None
    created_at: datetime


class AdminTPOOpportunityListResponse(BaseModel):
    data: list[AdminTPOOpportunityItem]
    meta: MetaInfo


class AdminTPOOpportunityResponse(BaseModel):
    data: AdminTPOOpportunityItem
    meta: MetaInfo


class AdminTPOOpportunityModerate(BaseModel):
    opportunity_status: Literal["published", "closed"]
    reason: str | None = Field(default=None, max_length=400)
