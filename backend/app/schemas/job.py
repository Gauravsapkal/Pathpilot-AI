import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.health import MetaInfo

ApplicationStatus = Literal[
    "saved", "applied", "interviewing", "offer", "rejected", "withdrawn"
]
CampusApplicationStatus = Literal[
    "applied",
    "shortlisted",
    "round_1",
    "round_2",
    "hr",
    "offered",
    "rejected",
    "withdrawn",
]
AlertFrequency = Literal["instant", "daily", "weekly"]


class PublicPlacementRound(BaseModel):
    id: uuid.UUID
    round_number: int
    round_type: str
    title: str
    description: str | None = None
    scheduled_at: datetime | None = None
    venue: str | None = None
    meeting_link: str | None = None
    instructions: str | None = None
    is_completed: bool


class JobSourceStatus(BaseModel):
    provider_key: str
    display_name: str
    is_enabled: bool
    health_status: str
    last_sync_at: datetime | None = None
    attribution_text: str


class JobMatchBreakdown(BaseModel):
    match_score: int = Field(ge=0, le=100)
    matched_skills: list[str]
    missing_skills: list[str]
    match_reasons: list[str]
    methodology_note: str = (
        "Calculated transparently from your saved profile skills, work-mode preferences, "
        "and education level."
    )


class JobSummary(BaseModel):
    id: uuid.UUID
    source_provider: str
    source_name: str
    attribution_text: str
    title: str
    company: str
    location: str
    country: str | None = None
    remote_type: str
    employment_type: str
    experience_level: str
    required_skills: list[str]
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    compensation_label: str | None = None
    posted_at: datetime | None = None
    deadline_at: datetime | None = None
    last_verified_at: datetime
    apply_url: str
    accept_portal_applications: bool = False
    is_tpo_posted: bool = False
    posted_by_institution: str | None = None
    opportunity_type: str | None = None
    eligibility_criteria: dict[str, Any] = Field(default_factory=dict)
    is_eligible: bool | None = None
    eligibility_reasons: list[str] = Field(default_factory=list)
    match_score: int = Field(ge=0, le=100)
    matched_skills: list[str]
    is_saved: bool = False
    application_status: ApplicationStatus | None = None
    campus_application_status: CampusApplicationStatus | None = None
    campus_application_id: uuid.UUID | None = None
    external_clicked_at: datetime | None = None


class JobDetail(JobSummary):
    description_sanitized: str
    responsibilities: str | None = None
    preferred_skills: list[str] = Field(default_factory=list)
    company_logo_url: str | None = None
    contact_info: str | None = None
    additional_instructions: str | None = None
    expires_at: datetime | None = None
    match_breakdown: JobMatchBreakdown
    placement_rounds: list[PublicPlacementRound] = Field(default_factory=list)


class JobSearchPage(BaseModel):
    items: list[JobSummary]
    total: int
    page: int
    page_size: int
    total_pages: int
    sources: list[JobSourceStatus]


class JobSearchResponse(BaseModel):
    data: JobSearchPage
    meta: MetaInfo


class JobDetailResponse(BaseModel):
    data: JobDetail
    meta: MetaInfo


class SavedJobListResponse(BaseModel):
    data: list[JobSummary]
    meta: MetaInfo


class SaveToggleData(BaseModel):
    job_id: uuid.UUID
    is_saved: bool


class SaveToggleResponse(BaseModel):
    data: SaveToggleData
    meta: MetaInfo


class ExternalApplyClickData(BaseModel):
    job_id: uuid.UUID
    clicked_at: datetime
    external_apply_clicks: int
    apply_url: str


class ExternalApplyClickResponse(BaseModel):
    data: ExternalApplyClickData
    meta: MetaInfo


class ApplicationCreateRequest(BaseModel):
    job_id: uuid.UUID
    status: ApplicationStatus = "applied"
    applied_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class ApplicationUpdateRequest(BaseModel):
    status: ApplicationStatus | None = None
    applied_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class JobApplicationRead(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    company: str
    location: str
    remote_type: str
    apply_url: str
    source_name: str
    attribution_text: str
    status: ApplicationStatus
    applied_at: datetime | None = None
    notes: str | None = None
    tracker_notice: str = (
        "Self-reported application tracker. External applications are completed on the "
        "employer or source site."
    )
    created_at: datetime
    updated_at: datetime


class JobApplicationResponse(BaseModel):
    data: JobApplicationRead
    meta: MetaInfo


class JobApplicationListResponse(BaseModel):
    data: list[JobApplicationRead]
    meta: MetaInfo


class JobAlertCreateRequest(BaseModel):
    keywords: str = Field(min_length=2, max_length=200)
    location: str | None = Field(default=None, max_length=120)
    remote_type: Literal["remote", "hybrid", "onsite"] | None = None
    frequency: AlertFrequency = "daily"


class JobAlertUpdateRequest(BaseModel):
    is_active: bool | None = None
    frequency: AlertFrequency | None = None


class JobAlertRead(BaseModel):
    id: uuid.UUID
    keywords: str
    location: str | None = None
    remote_type: str | None = None
    frequency: AlertFrequency
    is_active: bool
    created_at: datetime
    updated_at: datetime


class JobAlertResponse(BaseModel):
    data: JobAlertRead
    meta: MetaInfo


class JobAlertListResponse(BaseModel):
    data: list[JobAlertRead]
    meta: MetaInfo


class CampusApplyRequest(BaseModel):
    cover_note: str | None = Field(default=None, max_length=1000)
    resume_analysis_id: uuid.UUID | None = None
    contact_phone: str | None = Field(default=None, max_length=32)


class CampusApplicationRead(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    company: str
    location: str
    institution_name: str
    opportunity_type: str
    status: CampusApplicationStatus
    cover_note: str | None = None
    resume_analysis_id: uuid.UUID | None = None
    profile_snapshot: dict[str, Any] = Field(default_factory=dict)
    tpo_notes: str | None = None
    applied_at: datetime
    updated_at: datetime


class CampusApplicationResponse(BaseModel):
    data: CampusApplicationRead
    meta: MetaInfo


class CampusApplicationListResponse(BaseModel):
    data: list[CampusApplicationRead]
    meta: MetaInfo
