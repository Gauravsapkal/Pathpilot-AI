import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.health import MetaInfo


class CareerSkillOut(BaseModel):
    slug: str
    name: str
    requirement_type: str
    target_proficiency: str
    weight: float


class RelatedCareerSummary(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    category: str


class CareerSummaryOut(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    category: str
    description: str
    min_education_level: str
    experience_expectation: str
    required_skills: list[CareerSkillOut]
    preferred_skills: list[CareerSkillOut]
    dataset_version: str


class CareerDetailOut(CareerSummaryOut):
    responsibilities: list[str]
    learning_resources: list[dict[str, str]]
    project_ideas: list[str]
    related_careers: list[RelatedCareerSummary]


class PaginatedMetaInfo(MetaInfo):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class CareersListResponse(BaseModel):
    data: list[CareerSummaryOut]
    meta: PaginatedMetaInfo


class CareerDetailResponse(BaseModel):
    data: CareerDetailOut
    meta: MetaInfo


class RecommendationItemOut(BaseModel):
    id: uuid.UUID
    career_id: uuid.UUID
    career_slug: str
    career_title: str
    career_category: str
    rank: int
    total_score: float
    skill_score: float
    interest_score: float
    education_score: float
    matched_skills: list[dict[str, Any]]
    missing_skills: list[dict[str, Any]]
    explanation: list[str]
    related_career_slugs: list[str]


class RecommendationRunOut(BaseModel):
    id: uuid.UUID
    assessment_id: uuid.UUID | None = None
    engine_type: str
    dataset_version: str
    weights_config: dict[str, float]
    created_at: datetime
    items: list[RecommendationItemOut]


class RecommendationRunResponse(BaseModel):
    data: RecommendationRunOut
    meta: MetaInfo


class RecommendationHistoryResponse(BaseModel):
    data: list[RecommendationRunOut]
    meta: MetaInfo


class RecommendationFeedbackRequest(BaseModel):
    run_id: uuid.UUID
    career_id: uuid.UUID
    rating: int = Field(ge=1, le=5)
    feedback_text: str | None = Field(default=None, max_length=1000)


class RecommendationFeedbackOut(BaseModel):
    id: uuid.UUID
    run_id: uuid.UUID
    career_id: uuid.UUID
    rating: int
    feedback_text: str | None = None
    created_at: datetime


class RecommendationFeedbackResponse(BaseModel):
    data: RecommendationFeedbackOut
    meta: MetaInfo
