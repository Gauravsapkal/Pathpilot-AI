import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.auth import EducationLevel
from app.schemas.health import MetaInfo

ProficiencyLevel = Literal["beginner", "intermediate", "advanced"]


class SkillItemInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    proficiency: ProficiencyLevel = "beginner"
    years_experience: float | None = Field(default=None, ge=0, le=30)
    is_portfolio_visible: bool | None = None


class SkillItemOutput(BaseModel):
    skill_id: uuid.UUID
    slug: str
    name: str
    proficiency: ProficiencyLevel
    years_experience: float | None = None
    is_verified: bool = False
    verified_at: datetime | None = None
    is_portfolio_visible: bool = True


class ProjectEntry(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(default="", max_length=600)
    url: str | None = Field(default=None, max_length=300)


class ExperienceEntry(BaseModel):
    role: str = Field(min_length=1, max_length=120)
    organization: str = Field(min_length=1, max_length=150)
    duration: str = Field(default="", max_length=80)


class CareerPreferences(BaseModel):
    target_roles: list[str] = Field(default_factory=list, max_length=10)
    work_modes: list[Literal["remote", "hybrid", "onsite"]] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list, max_length=10)
    weekly_study_hours: int = Field(default=8, ge=1, le=60)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    percentage: float | None = Field(default=None, ge=0.0, le=100.0)
    active_backlogs: int | None = Field(default=None, ge=0, le=30)
    contact_phone: str | None = Field(default=None, max_length=32)


class StudentProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    education_level: EducationLevel
    institution: str | None = Field(default=None, max_length=200)
    branch: str | None = Field(default=None, max_length=120)
    graduation_year: int | None = Field(default=None, ge=2000, le=2040)
    location: str | None = Field(default=None, max_length=150)
    skills: list[SkillItemInput] = Field(default_factory=list, max_length=50)
    interests: list[str] = Field(default_factory=list, max_length=25)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=20)
    experience: list[ExperienceEntry] = Field(default_factory=list, max_length=20)
    career_preferences: CareerPreferences = Field(default_factory=CareerPreferences)


class StudentProfilePayload(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    education_level: EducationLevel
    institution: str | None = None
    branch: str | None = None
    graduation_year: int | None = None
    location: str | None = None
    skills: list[SkillItemOutput]
    interests: list[str]
    projects: list[ProjectEntry]
    experience: list[ExperienceEntry]
    career_preferences: CareerPreferences
    completion_pct: int
    portfolio_slug: str | None = None
    updated_at: datetime


class StudentProfileResponse(BaseModel):
    data: StudentProfilePayload
    meta: MetaInfo


class ResumeAutofillData(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    detected_email: str | None = Field(default=None, max_length=180)
    phone: str | None = Field(default=None, max_length=40)
    education_level: EducationLevel | None = None
    institution: str | None = Field(default=None, max_length=200)
    branch: str | None = Field(default=None, max_length=120)
    graduation_year: int | None = Field(default=None, ge=2000, le=2040)
    location: str | None = Field(default=None, max_length=150)
    skills: list[SkillItemInput] = Field(default_factory=list, max_length=40)
    interests: list[str] = Field(default_factory=list, max_length=20)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=15)
    experience: list[ExperienceEntry] = Field(default_factory=list, max_length=15)
    target_roles: list[str] = Field(default_factory=list, max_length=10)
    missing_fields: list[str] = Field(default_factory=list, max_length=12)
    parser_mode: Literal["rules_local", "gemini_ai"] = "rules_local"
    source_file_name: str | None = Field(default=None, max_length=255)
    source_file_type: Literal["pdf", "docx"] | None = None


class ResumeAutofillPreviewData(BaseModel):
    extracted: ResumeAutofillData
    will_update_fields: list[str] = Field(default_factory=list)
    existing_non_empty_fields: list[str] = Field(default_factory=list)


class ResumeAutofillPreviewResponse(BaseModel):
    data: ResumeAutofillPreviewData
    meta: MetaInfo


class ResumeAutofillApplyRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    education_level: EducationLevel | None = None
    institution: str | None = Field(default=None, max_length=200)
    branch: str | None = Field(default=None, max_length=120)
    graduation_year: int | None = Field(default=None, ge=2000, le=2040)
    location: str | None = Field(default=None, max_length=150)
    contact_phone: str | None = Field(default=None, max_length=32)
    skills: list[SkillItemInput] = Field(default_factory=list, max_length=40)
    interests: list[str] = Field(default_factory=list, max_length=20)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=15)
    experience: list[ExperienceEntry] = Field(default_factory=list, max_length=15)
    target_roles: list[str] = Field(default_factory=list, max_length=10)
    apply_basic_info: bool = True
    apply_education: bool = True
    apply_skills: bool = True
    apply_projects: bool = True
    apply_experience: bool = True
    merge_mode: Literal["merge", "replace"] = "merge"
    source_file_name: str | None = Field(default=None, max_length=255)


class PortfolioSlugUpdateRequest(BaseModel):
    portfolio_slug: str | None = Field(default=None, max_length=80)


class SkillPortfolioVisibilityRequest(BaseModel):
    is_portfolio_visible: bool


class PublicPortfolioSkill(BaseModel):
    slug: str
    name: str
    proficiency: ProficiencyLevel
    is_verified: bool = False
    verified_at: datetime | None = None


class PublicPortfolioProject(BaseModel):
    id: str
    title: str
    description: str
    technologies: list[str] = Field(default_factory=list)
    status: str = "completed"
    github_url: str | None = None
    completed_milestones: list[str] = Field(default_factory=list)
    source: Literal["tracker", "profile"] = "tracker"


class PublicPortfolioPayload(BaseModel):
    portfolio_slug: str
    full_name: str
    education_level: EducationLevel
    institution: str | None = None
    branch: str | None = None
    graduation_year: int | None = None
    location: str | None = None
    interests: list[str] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    skills: list[PublicPortfolioSkill] = Field(default_factory=list)
    projects: list[PublicPortfolioProject] = Field(default_factory=list)
    verified_skills_count: int = 0
    updated_at: datetime


class PublicPortfolioResponse(BaseModel):
    data: PublicPortfolioPayload
    meta: MetaInfo
