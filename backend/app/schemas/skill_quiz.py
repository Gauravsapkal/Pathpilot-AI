import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.health import MetaInfo


class SkillQuizOverviewItem(BaseModel):
    skill_slug: str
    skill_name: str
    quiz_id: uuid.UUID
    title: str
    question_count: int
    time_limit_seconds: int
    pass_threshold_pct: int
    is_verified: bool = False
    best_score_pct: int | None = None


class SkillQuizOverviewListResponse(BaseModel):
    data: list[SkillQuizOverviewItem]
    meta: MetaInfo


class SkillQuizQuestionPublic(BaseModel):
    id: uuid.UUID
    question_text: str
    options: list[str]
    difficulty: str
    order_index: int


class SkillQuizDetail(BaseModel):
    quiz_id: uuid.UUID
    skill_slug: str
    skill_name: str
    title: str
    time_limit_seconds: int
    pass_threshold_pct: int
    is_verified: bool = False
    questions: list[SkillQuizQuestionPublic]


class SkillQuizResponse(BaseModel):
    data: SkillQuizDetail
    meta: MetaInfo


class SkillQuizSubmitRequest(BaseModel):
    answers: dict[str, int] = Field(default_factory=dict)
    started_at: datetime | None = None


class SkillQuizQuestionFeedback(BaseModel):
    question_id: uuid.UUID
    question_text: str
    selected_index: int | None = None
    correct_index: int
    is_correct: bool
    explanation: str


class SkillQuizResultPayload(BaseModel):
    attempt_id: uuid.UUID
    skill_slug: str
    skill_name: str
    score_pct: int
    correct_count: int
    total_questions: int
    pass_threshold_pct: int
    passed: bool
    skill_verified: bool
    feedback: list[SkillQuizQuestionFeedback]
    completed_at: datetime


class SkillQuizResultResponse(BaseModel):
    data: SkillQuizResultPayload
    meta: MetaInfo


class SkillQuizAttemptSummary(BaseModel):
    id: uuid.UUID
    score_pct: int
    correct_count: int
    total_questions: int
    passed: bool
    completed_at: datetime


class SkillQuizAttemptListResponse(BaseModel):
    data: list[SkillQuizAttemptSummary]
    meta: MetaInfo
