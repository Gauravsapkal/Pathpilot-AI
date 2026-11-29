import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.health import MetaInfo

ProjectStatus = Literal["saved", "in_progress", "completed"]
DifficultyLevel = Literal["beginner", "intermediate", "advanced"]
QuestionCategory = Literal["technical", "hr", "behavioral"]


class RecommendedProjectOut(BaseModel):
    id: uuid.UUID
    slug: str
    career_id: uuid.UUID
    career_slug: str
    career_title: str
    title: str
    problem_statement: str
    description: str
    technologies: list[str]
    difficulty: DifficultyLevel
    estimated_hours: int
    milestones: list[str]
    resources: list[dict[str, str]]
    relevance_score: int = Field(ge=0, le=100)
    matched_skills: list[str]
    gap_skills_covered: list[str]
    recommendation_reason: str
    is_started: bool = False
    student_project_id: uuid.UUID | None = None


class RecommendedProjectsResponse(BaseModel):
    data: list[RecommendedProjectOut]
    meta: MetaInfo


class StudentProjectCreateRequest(BaseModel):
    project_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=2, max_length=200)
    status: ProjectStatus = "in_progress"
    github_url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)
    is_portfolio_visible: bool = False


class StudentProjectUpdateRequest(BaseModel):
    status: ProjectStatus | None = None
    github_url: str | None = Field(default=None, max_length=500)
    completed_milestones: list[str] | None = None
    notes: str | None = Field(default=None, max_length=2000)
    is_portfolio_visible: bool | None = None


class StudentProjectOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID | None = None
    title: str
    status: ProjectStatus
    github_url: str | None = None
    evidence_storage_key: str | None = None
    catalog_milestones: list[str]
    completed_milestones: list[str]
    completion_pct: int = Field(ge=0, le=100)
    notes: str | None = None
    is_portfolio_visible: bool
    career_title: str | None = None
    technologies: list[str]
    created_at: datetime
    updated_at: datetime


class StudentProjectResponse(BaseModel):
    data: StudentProjectOut
    meta: MetaInfo


class StudentProjectListResponse(BaseModel):
    data: list[StudentProjectOut]
    meta: MetaInfo


class InterviewQuestionOut(BaseModel):
    id: uuid.UUID
    career_id: uuid.UUID | None = None
    career_title: str | None = None
    category: QuestionCategory
    difficulty: DifficultyLevel
    question_text: str
    guidance_points: list[str]


class InterviewQuestionListResponse(BaseModel):
    data: list[InterviewQuestionOut]
    meta: MetaInfo


class InterviewAnswerSubmit(BaseModel):
    question_id: uuid.UUID
    answer_text: str = Field(min_length=5, max_length=4000)
    self_rating: int = Field(ge=1, le=5)


class InterviewSessionCreateRequest(BaseModel):
    career_id: str | None = Field(default=None, description="Optional career UUID or slug")
    category: Literal["mixed", "technical", "hr", "behavioral"] = "mixed"
    answers: list[InterviewAnswerSubmit] = Field(min_length=1, max_length=10)


class InterviewAnswerOut(BaseModel):
    id: uuid.UUID
    question_id: uuid.UUID
    question_text: str
    category: QuestionCategory
    answer_text: str
    self_rating: int
    feedback: str
    guidance_points: list[str]


class InterviewSessionOut(BaseModel):
    id: uuid.UUID
    career_id: uuid.UUID | None = None
    career_title: str | None = None
    category: str
    total_questions: int
    average_self_rating: float | None = None
    status: str
    created_at: datetime
    completed_at: datetime | None = None
    answers: list[InterviewAnswerOut]


class InterviewSessionResponse(BaseModel):
    data: InterviewSessionOut
    meta: MetaInfo


class InterviewSessionListResponse(BaseModel):
    data: list[InterviewSessionOut]
    meta: MetaInfo
