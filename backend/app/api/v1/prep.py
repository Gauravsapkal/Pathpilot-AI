import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.db.session import get_db
from app.models.auth import User
from app.schemas.health import MetaInfo
from app.schemas.prep import (
    InterviewQuestionListResponse,
    InterviewSessionCreateRequest,
    InterviewSessionListResponse,
    InterviewSessionResponse,
    RecommendedProjectsResponse,
    StudentProjectCreateRequest,
    StudentProjectListResponse,
    StudentProjectResponse,
    StudentProjectUpdateRequest,
)
from app.services import prep_service

router = APIRouter(tags=["projects-and-interview-prep"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get(
    "/projects/recommended",
    response_model=RecommendedProjectsResponse,
    status_code=status.HTTP_200_OK,
)
def get_recommended_projects(
    request: Request,
    career_id: str | None = Query(default=None),
    difficulty: Literal["beginner", "intermediate", "advanced"] | None = Query(default=None),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> RecommendedProjectsResponse:
    """Recommend curated portfolio projects matched to career goals and skill gaps."""
    items = prep_service.get_recommended_projects(
        db, current_user, career_identifier=career_id, difficulty=difficulty
    )
    return RecommendedProjectsResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/projects/student",
    response_model=StudentProjectListResponse,
    status_code=status.HTTP_200_OK,
)
def list_student_projects(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProjectListResponse:
    """List saved, in-progress, and completed portfolio projects for the student."""
    items = prep_service.list_student_projects(db, current_user)
    return StudentProjectListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/projects/student",
    response_model=StudentProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_student_project(
    payload: StudentProjectCreateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProjectResponse:
    """Save or start a project inside the student's portfolio tracker."""
    item = prep_service.create_student_project(db, current_user, payload)
    return StudentProjectResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/projects/student/{student_project_id}",
    response_model=StudentProjectResponse,
    status_code=status.HTTP_200_OK,
)
def update_student_project(
    student_project_id: uuid.UUID,
    payload: StudentProjectUpdateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProjectResponse:
    """Update milestones, GitHub link, status, or visibility of an owned project."""
    item = prep_service.update_student_project(db, current_user, student_project_id, payload)
    return StudentProjectResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/projects/student/{student_project_id}/evidence",
    response_model=StudentProjectResponse,
    status_code=status.HTTP_200_OK,
)
async def upload_project_evidence(
    student_project_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProjectResponse:
    """Upload validated project evidence (PDF, PNG, JPEG, WEBP <= 5 MB)."""
    content = await file.read()
    item = prep_service.upload_project_evidence(
        db,
        current_user,
        student_project_id,
        file_bytes=content,
        filename=file.filename or "evidence",
    )
    return StudentProjectResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.delete("/projects/student/{student_project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student_project(
    student_project_id: uuid.UUID,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> None:
    """Remove an owned project from the portfolio tracker."""
    prep_service.delete_student_project(db, current_user, student_project_id)


@router.get(
    "/interview/questions",
    response_model=InterviewQuestionListResponse,
    status_code=status.HTTP_200_OK,
)
def list_interview_questions(
    request: Request,
    career_id: str | None = Query(default=None),
    category: Literal["technical", "hr", "behavioral"] | None = Query(default=None),
    difficulty: Literal["beginner", "intermediate", "advanced"] | None = Query(default=None),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> InterviewQuestionListResponse:
    """Fetch curated technical, HR, and behavioral interview questions."""
    del current_user
    items = prep_service.list_interview_questions(
        db, career_identifier=career_id, category=category, difficulty=difficulty
    )
    return InterviewQuestionListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/interview/sessions",
    response_model=InterviewSessionListResponse,
    status_code=status.HTTP_200_OK,
)
def list_interview_sessions(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> InterviewSessionListResponse:
    """List the student's completed practice interview sessions."""
    items = prep_service.list_interview_sessions(db, current_user)
    return InterviewSessionListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/interview/sessions",
    response_model=InterviewSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_interview_session(
    payload: InterviewSessionCreateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> InterviewSessionResponse:
    """Submit a practice interview session and compute rubric feedback."""
    item = prep_service.create_interview_session(db, current_user, payload)
    return InterviewSessionResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))
