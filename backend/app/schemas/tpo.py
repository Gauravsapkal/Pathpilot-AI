import ipaddress
import re
import uuid
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.integrations.jobs.normalizer import validate_apply_url
from app.schemas.health import MetaInfo


def _validate_public_http_url(value: str, label: str) -> str:
    validated = validate_apply_url(value)
    if not validated:
        raise ValueError(f"{label} must be a valid public http:// or https:// URL")
    host = (urlsplit(validated).hostname or "").strip().lower()
    if not host or host in {"localhost", "0.0.0.0"} or host.endswith(".local"):
        raise ValueError(f"{label} must use a public domain host, not a local address")
    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host:
            raise ValueError(f"{label} must include a valid public domain name") from None
    else:
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
        ):
            raise ValueError(f"{label} must not target a private or loopback IP address")
    return validated

TPOApprovalStatus = Literal["pending", "approved", "rejected", "suspended"]
OpportunityType = Literal[
    "full_time",
    "internship",
    "part_time",
    "apprenticeship",
    "graduate_trainee",
    "placement_drive",
]
OpportunityStatus = Literal["draft", "published", "closed", "expired"]
WorkMode = Literal["remote", "hybrid", "onsite"]


def _validate_contact(value: str) -> str:
    cleaned = value.strip()
    if not re.fullmatch(r"[+\d()\-\s]{7,30}", cleaned):
        raise ValueError("Enter a valid institutional contact number")
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) < 7 or len(digits) > 15:
        raise ValueError("Contact number must contain 7 to 15 digits")
    return cleaned


def _validate_password(value: str) -> str:
    if not any(ch.isupper() for ch in value):
        raise ValueError("Password must contain at least one uppercase letter")
    if not any(ch.isdigit() for ch in value):
        raise ValueError("Password must contain at least one digit")
    return value


class TPORegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    official_email: EmailStr
    institution_name: str = Field(min_length=2, max_length=220)
    department: str = Field(min_length=2, max_length=150)
    designation: str = Field(min_length=2, max_length=120)
    contact_number: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("contact_number")
    @classmethod
    def validate_contact_number(cls, value: str) -> str:
        return _validate_contact(value)

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        return _validate_password(value)


class TPOProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    institution_name: str = Field(min_length=2, max_length=220)
    department: str = Field(min_length=2, max_length=150)
    designation: str = Field(min_length=2, max_length=120)
    contact_number: str = Field(min_length=7, max_length=30)

    @field_validator("contact_number")
    @classmethod
    def validate_contact_number(cls, value: str) -> str:
        return _validate_contact(value)


class TPOProfilePayload(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    official_email: EmailStr
    institution_name: str
    department: str
    designation: str
    contact_number: str
    approval_status: TPOApprovalStatus
    approved_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class TPOProfileResponse(BaseModel):
    data: TPOProfilePayload
    meta: MetaInfo


class EligibilityCriteria(BaseModel):
    required_degree: str | None = Field(default=None, max_length=120)
    eligible_branches: list[str] = Field(default_factory=list, max_length=20)
    min_cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    min_percentage: float | None = Field(default=None, ge=0.0, le=100.0)
    graduation_years: list[int] = Field(default_factory=list, max_length=10)
    max_backlogs: int | None = Field(default=None, ge=0, le=20)
    experience_requirement: str | None = Field(default=None, max_length=120)


class TPOOpportunityCreate(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    company: str = Field(min_length=2, max_length=180)
    company_logo_url: str | None = Field(default=None, max_length=500)
    opportunity_type: OpportunityType = "full_time"
    description: str = Field(min_length=15, max_length=12000)
    responsibilities: str | None = Field(default=None, max_length=8000)
    required_skills: list[str] = Field(default_factory=list, max_length=30)
    preferred_skills: list[str] = Field(default_factory=list, max_length=30)
    eligibility_criteria: EligibilityCriteria = Field(default_factory=EligibilityCriteria)
    location: str = Field(min_length=2, max_length=180)
    remote_type: WorkMode = "onsite"
    salary_min: float | None = Field(default=None, ge=0)
    salary_max: float | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default="INR", max_length=10)
    compensation_label: str | None = Field(default=None, max_length=120)
    application_open_at: datetime | None = None
    deadline_at: datetime
    apply_url: str | None = Field(default=None, max_length=1000)
    accept_portal_applications: bool = False
    contact_info: str | None = Field(default=None, max_length=1000)
    additional_instructions: str | None = Field(default=None, max_length=4000)
    publish_immediately: bool = False

    @field_validator("apply_url")
    @classmethod
    def check_apply_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return _validate_public_http_url(value, "Apply URL")

    @field_validator("company_logo_url")
    @classmethod
    def check_logo_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return _validate_public_http_url(value, "Company logo URL")

    @model_validator(mode="after")
    def validate_ranges(self) -> "TPOOpportunityCreate":
        if not self.accept_portal_applications and not (self.apply_url and self.apply_url.strip()):
            raise ValueError(
                "External Apply URL is required unless in-portal campus applications are enabled"
            )
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_min > self.salary_max
        ):
            raise ValueError("Minimum salary/stipend cannot exceed maximum salary/stipend")
        deadline = (
            self.deadline_at
            if self.deadline_at.tzinfo is not None
            else self.deadline_at.replace(tzinfo=UTC)
        )
        if deadline <= datetime.now(UTC):
            raise ValueError("Application deadline must be in the future")
        if self.application_open_at is not None:
            open_at = (
                self.application_open_at
                if self.application_open_at.tzinfo is not None
                else self.application_open_at.replace(tzinfo=UTC)
            )
            if open_at > deadline:
                raise ValueError("Application opening date must be before the deadline")
        return self


class TPOOpportunityUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=240)
    company: str | None = Field(default=None, min_length=2, max_length=180)
    company_logo_url: str | None = Field(default=None, max_length=500)
    opportunity_type: OpportunityType | None = None
    description: str | None = Field(default=None, min_length=15, max_length=12000)
    responsibilities: str | None = Field(default=None, max_length=8000)
    required_skills: list[str] | None = Field(default=None, max_length=30)
    preferred_skills: list[str] | None = Field(default=None, max_length=30)
    eligibility_criteria: EligibilityCriteria | None = None
    location: str | None = Field(default=None, min_length=2, max_length=180)
    remote_type: WorkMode | None = None
    salary_min: float | None = Field(default=None, ge=0)
    salary_max: float | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default=None, max_length=10)
    compensation_label: str | None = Field(default=None, max_length=120)
    application_open_at: datetime | None = None
    deadline_at: datetime | None = None
    apply_url: str | None = Field(default=None, max_length=1000)
    accept_portal_applications: bool | None = None
    contact_info: str | None = Field(default=None, max_length=1000)
    additional_instructions: str | None = Field(default=None, max_length=4000)

    @field_validator("apply_url")
    @classmethod
    def check_apply_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return _validate_public_http_url(value, "Apply URL")

    @field_validator("company_logo_url")
    @classmethod
    def check_logo_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return _validate_public_http_url(value, "Company logo URL")

    @model_validator(mode="after")
    def validate_ranges(self) -> "TPOOpportunityUpdate":
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_min > self.salary_max
        ):
            raise ValueError("Minimum salary/stipend cannot exceed maximum salary/stipend")
        if self.deadline_at is not None:
            deadline = (
                self.deadline_at
                if self.deadline_at.tzinfo is not None
                else self.deadline_at.replace(tzinfo=UTC)
            )
            if deadline <= datetime.now(UTC):
                raise ValueError("Application deadline must be in the future")
        return self


class TPOOpportunityItem(BaseModel):
    id: uuid.UUID
    tpo_profile_id: uuid.UUID
    institution_name: str
    title: str
    company: str
    company_logo_url: str | None = None
    opportunity_type: OpportunityType
    opportunity_status: OpportunityStatus
    description_sanitized: str
    responsibilities: str | None = None
    required_skills: list[str]
    preferred_skills: list[str]
    eligibility_criteria: EligibilityCriteria
    location: str
    remote_type: WorkMode
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    compensation_label: str | None = None
    application_open_at: datetime | None = None
    deadline_at: datetime | None = None
    published_at: datetime | None = None
    apply_url: str
    accept_portal_applications: bool = False
    contact_info: str | None = None
    additional_instructions: str | None = None
    views_count: int = 0
    saved_count: int = 0
    applications_count: int = 0
    external_apply_clicks: int = 0
    created_at: datetime
    updated_at: datetime


class TPOOpportunityListResponse(BaseModel):
    data: list[TPOOpportunityItem]
    meta: MetaInfo


class TPOOpportunityResponse(BaseModel):
    data: TPOOpportunityItem
    meta: MetaInfo


class TPODashboardMetrics(BaseModel):
    total_published: int
    active_jobs: int
    active_internships: int
    draft_count: int
    closed_count: int
    expired_count: int
    total_applications: int
    total_views: int
    total_external_clicks: int


class TPOOpportunityPerformanceItem(BaseModel):
    id: uuid.UUID
    title: str
    company: str
    opportunity_type: OpportunityType
    opportunity_status: OpportunityStatus
    views_count: int
    saved_count: int
    applications_count: int
    external_apply_clicks: int
    deadline_at: datetime | None = None


class TPOActivityItem(BaseModel):
    id: uuid.UUID
    action: str
    resource_id: str
    details: str
    created_at: datetime


class TPODashboardData(BaseModel):
    approval_status: TPOApprovalStatus
    institution_name: str
    metrics: TPODashboardMetrics
    performance: list[TPOOpportunityPerformanceItem]
    recent_activity: list[TPOActivityItem]


class TPODashboardResponse(BaseModel):
    data: TPODashboardData
    meta: MetaInfo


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

PlacementRoundType = Literal[
    "ppt",
    "online_assessment",
    "technical",
    "group_discussion",
    "hr",
    "custom",
]


class PlacementRoundCreate(BaseModel):
    round_number: int = Field(default=1, ge=1, le=20)
    round_type: PlacementRoundType = "ppt"
    title: str = Field(min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    scheduled_at: datetime | None = None
    venue: str | None = Field(default=None, max_length=240)
    meeting_link: str | None = Field(default=None, max_length=500)
    instructions: str | None = Field(default=None, max_length=2000)

    @field_validator("meeting_link")
    @classmethod
    def check_meeting_link(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return _validate_public_http_url(value, "Meeting link")


class PlacementRoundUpdate(BaseModel):
    round_number: int | None = Field(default=None, ge=1, le=20)
    round_type: PlacementRoundType | None = None
    title: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    scheduled_at: datetime | None = None
    venue: str | None = Field(default=None, max_length=240)
    meeting_link: str | None = Field(default=None, max_length=500)
    instructions: str | None = Field(default=None, max_length=2000)
    is_completed: bool | None = None

    @field_validator("meeting_link")
    @classmethod
    def check_meeting_link(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return _validate_public_http_url(value, "Meeting link")


class PlacementRoundItem(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    round_number: int
    round_type: PlacementRoundType
    title: str
    description: str | None = None
    scheduled_at: datetime | None = None
    venue: str | None = None
    meeting_link: str | None = None
    instructions: str | None = None
    is_completed: bool
    created_at: datetime
    updated_at: datetime


class PlacementRoundResponse(BaseModel):
    data: PlacementRoundItem
    meta: MetaInfo


class PlacementRoundListResponse(BaseModel):
    data: list[PlacementRoundItem]
    meta: MetaInfo


class TPOApplicantItem(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    email: EmailStr
    contact_phone: str | None = None
    institution: str | None = None
    branch: str | None = None
    graduation_year: int | None = None
    education_level: str | None = None
    cgpa: float | None = None
    active_backlogs: int | None = None
    portfolio_slug: str | None = None
    skills: list[str] = Field(default_factory=list)
    verified_skills_count: int = 0
    cover_note: str | None = None
    resume_analysis_id: uuid.UUID | None = None
    status: CampusApplicationStatus
    tpo_notes: str | None = None
    applied_at: datetime
    updated_at: datetime


class TPOApplicantListResponse(BaseModel):
    data: list[TPOApplicantItem]
    meta: MetaInfo


class TPOApplicantStatusUpdate(BaseModel):
    status: Literal[
        "applied", "shortlisted", "round_1", "round_2", "hr", "offered", "rejected"
    ]
    tpo_notes: str | None = Field(default=None, max_length=1000)


class TPOApplicantBulkStatusRequest(BaseModel):
    application_ids: list[uuid.UUID] = Field(min_length=1, max_length=200)
    status: Literal[
        "applied", "shortlisted", "round_1", "round_2", "hr", "offered", "rejected"
    ]
    tpo_notes: str | None = Field(default=None, max_length=1000)


class TPOAnnouncementRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=5, max_length=2000)
    audience: Literal["all_applicants", "shortlisted_only", "eligible_students"] = (
        "all_applicants"
    )
    send_email: bool = False


class TPOAnnouncementResult(BaseModel):
    recipients_notified: int
    emails_dispatched: int


class TPOAnnouncementResponse(BaseModel):
    data: TPOAnnouncementResult
    meta: MetaInfo
