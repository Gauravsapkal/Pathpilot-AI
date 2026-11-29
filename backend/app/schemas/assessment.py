import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.health import MetaInfo

QuestionType = Literal["single_choice", "multi_select", "rating_scale"]
AssessmentStatus = Literal["in_progress", "submitted"]


class AssessmentOptionOut(BaseModel):
    id: uuid.UUID
    label: str
    value: str
    display_order: int


class AssessmentQuestionOut(BaseModel):
    id: uuid.UUID
    code: str
    category: str
    prompt: str
    question_type: QuestionType
    is_required: bool
    min_rating: int | None = None
    max_rating: int | None = None
    max_selections: int | None = None
    display_order: int
    options: list[AssessmentOptionOut]


class QuestionsListResponse(BaseModel):
    data: list[AssessmentQuestionOut]
    meta: MetaInfo


class StartAssessmentRequest(BaseModel):
    force_new: bool = False


class ResponseItemInput(BaseModel):
    question_id: uuid.UUID
    selected_option_ids: list[uuid.UUID] = Field(default_factory=list)
    rating_value: int | None = None


class SaveResponsesRequest(BaseModel):
    current_step: int = Field(default=0, ge=0, le=100)
    responses: list[ResponseItemInput] = Field(min_length=1, max_length=100)


class ResponseItemOut(BaseModel):
    question_id: uuid.UUID
    selected_option_ids: list[uuid.UUID]
    rating_value: int | None = None
    updated_at: datetime


class TopDomainOut(BaseModel):
    domain: str
    label: str
    score: float


class AssessmentResultOut(BaseModel):
    id: uuid.UUID
    assessment_id: uuid.UUID
    domain_scores: dict[str, float]
    top_domains: list[TopDomainOut]
    learning_profile: dict[str, str]
    scoring_version: str
    created_at: datetime


class AssessmentDetailOut(BaseModel):
    id: uuid.UUID
    status: AssessmentStatus
    current_step: int
    started_at: datetime
    submitted_at: datetime | None = None
    answered_count: int
    total_questions: int
    responses: list[ResponseItemOut] = Field(default_factory=list)
    result: AssessmentResultOut | None = None


class AssessmentDetailResponse(BaseModel):
    data: AssessmentDetailOut
    meta: MetaInfo


class AssessmentHistoryResponse(BaseModel):
    data: list[AssessmentDetailOut]
    meta: MetaInfo
