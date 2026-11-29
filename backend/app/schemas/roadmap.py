import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.health import MetaInfo

SkillGapStatus = Literal["matched", "developing", "missing"]
LearningPriority = Literal["high", "medium", "low", "maintained"]
TaskType = Literal["study", "practice", "project", "prep"]


class SkillGapItemOut(BaseModel):
    skill_slug: str
    skill_name: str
    requirement_type: str
    student_proficiency: str | None = None
    recommended_proficiency: str
    status: SkillGapStatus
    priority: LearningPriority


class CareerSkillGapSummaryOut(BaseModel):
    career_id: uuid.UUID
    career_slug: str
    career_title: str
    readiness_pct: float
    matched_count: int
    developing_count: int
    missing_count: int
    existing_skills: list[SkillGapItemOut]
    matched_skills: list[SkillGapItemOut]
    developing_skills: list[SkillGapItemOut]
    missing_skills: list[SkillGapItemOut]
    all_items: list[SkillGapItemOut]


class SkillGapAnalysisPayload(BaseModel):
    careers: list[CareerSkillGapSummaryOut]
    shared_missing_skills: list[str]
    student_skill_count: int


class SkillGapResponse(BaseModel):
    data: SkillGapAnalysisPayload
    meta: MetaInfo


class GenerateRoadmapRequest(BaseModel):
    career_id: str = Field(min_length=1, max_length=120)
    weekly_hours: int = Field(default=10, ge=1, le=60)


class RoadmapTaskOut(BaseModel):
    id: uuid.UUID
    order_index: int
    title: str
    task_type: TaskType
    resource_urls: list[dict[str, str]]
    is_completed: bool
    completed_at: datetime | None = None


class RoadmapMilestoneOut(BaseModel):
    id: uuid.UUID
    order_index: int
    title: str
    description: str
    skills_covered: list[str]
    estimated_hours: int
    estimated_duration_label: str
    status: str
    tasks: list[RoadmapTaskOut]


class RoadmapOut(BaseModel):
    id: uuid.UUID
    career_id: uuid.UUID
    career_slug: str
    career_title: str
    title: str
    weekly_hours: int
    completion_pct: int
    status: str
    created_at: datetime
    updated_at: datetime
    milestones: list[RoadmapMilestoneOut]


class RoadmapResponse(BaseModel):
    data: RoadmapOut
    meta: MetaInfo


class RoadmapListResponse(BaseModel):
    data: list[RoadmapOut]
    meta: MetaInfo


class TaskToggleRequest(BaseModel):
    is_completed: bool


class SkillProgressEntryOut(BaseModel):
    skill_name: str
    previous_proficiency: str | None = None
    new_proficiency: str
    recorded_at: datetime


class ProgressSummaryOut(BaseModel):
    profile_completion_pct: int
    skill_count: int
    assessment_count: int
    latest_assessment_top_domain: str | None = None
    active_roadmap_count: int
    average_roadmap_completion_pct: int
    completed_tasks_count: int
    total_tasks_count: int
    completed_projects_count: int
    skill_progress_history: list[SkillProgressEntryOut]


class ProgressSummaryResponse(BaseModel):
    data: ProgressSummaryOut
    meta: MetaInfo
