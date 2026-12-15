import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.db.session import get_db
from app.models.auth import User
from app.schemas.health import MetaInfo
from app.schemas.job import (
    ApplicationCreateRequest,
    ApplicationUpdateRequest,
    CampusApplicationListResponse,
    CampusApplicationResponse,
    CampusApplyRequest,
    ExternalApplyClickData,
    ExternalApplyClickResponse,
    JobAlertCreateRequest,
    JobAlertListResponse,
    JobAlertResponse,
    JobAlertUpdateRequest,
    JobApplicationListResponse,
    JobApplicationResponse,
    JobDetailResponse,
    JobSearchResponse,
    SavedJobListResponse,
    SaveToggleData,
    SaveToggleResponse,
)
from app.services import campus_placement_service, job_service

router = APIRouter(tags=["jobs-and-applications"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get("/jobs", response_model=JobSearchResponse, status_code=status.HTTP_200_OK)
def list_jobs(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    location: str | None = Query(default=None, max_length=120),
    remote_type: Literal["remote", "hybrid", "onsite"] | None = Query(default=None),
    employment_type: Literal["internship", "full_time", "contract"] | None = Query(default=None),
    experience_level: Literal["internship", "fresher", "entry", "mid", "senior"] | None = Query(
        default=None
    ),
    skills: str | None = Query(default=None, max_length=250),
    salary_min: float | None = Query(default=None, ge=0),
    source_scope: Literal["all", "tpo", "external"] = Query(default="all"),
    opportunity_type: Literal[
        "full_time",
        "internship",
        "part_time",
        "apprenticeship",
        "graduate_trainee",
        "placement_drive",
    ]
    | None = Query(default=None),
    eligible_only: bool = Query(default=False),
    sort: Literal["recent", "newest", "match", "salary", "deadline"] = Query(default="recent"),
    page: int = Query(default=1, ge=1, le=200),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> JobSearchResponse:
    """Search and filter PostgreSQL-cached real jobs and TPO campus opportunities."""
    skill_list = [s.strip() for s in skills.split(",") if s.strip()] if skills else None
    result = job_service.search_jobs(
        db,
        current_user,
        q=q,
        location=location,
        remote_type=remote_type,
        employment_type=employment_type,
        experience_level=experience_level,
        skills=skill_list,
        salary_min=salary_min,
        source_scope=source_scope,
        opportunity_type=opportunity_type,
        eligible_only=eligible_only,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return JobSearchResponse(data=result, meta=MetaInfo(request_id=_req_id(request)))


@router.get("/jobs/saved", response_model=SavedJobListResponse, status_code=status.HTTP_200_OK)
def get_saved_jobs(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> SavedJobListResponse:
    """List jobs bookmarked by the authenticated student."""
    saved = job_service.list_saved_jobs(db, current_user)
    return SavedJobListResponse(data=saved, meta=MetaInfo(request_id=_req_id(request)))


@router.get("/jobs/{job_id}", response_model=JobDetailResponse, status_code=status.HTTP_200_OK)
def get_job_detail(
    job_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> JobDetailResponse:
    """Retrieve sanitized job description, attribution, and explainable match breakdown."""
    detail = job_service.get_job_detail(db, current_user, job_id)
    return JobDetailResponse(data=detail, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/jobs/{job_id}/save", response_model=SaveToggleResponse, status_code=status.HTTP_200_OK
)
def save_job(
    job_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> SaveToggleResponse:
    """Save/bookmark a job listing."""
    is_saved = job_service.save_job(db, current_user, job_id)
    return SaveToggleResponse(
        data=SaveToggleData(job_id=job_id, is_saved=is_saved),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.delete(
    "/jobs/{job_id}/save", response_model=SaveToggleResponse, status_code=status.HTTP_200_OK
)
def unsave_job(
    job_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> SaveToggleResponse:
    """Remove a saved job bookmark."""
    is_saved = job_service.unsave_job(db, current_user, job_id)
    return SaveToggleResponse(
        data=SaveToggleData(job_id=job_id, is_saved=is_saved),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/jobs/{job_id}/external-click",
    response_model=ExternalApplyClickResponse,
    status_code=status.HTTP_200_OK,
)
def record_external_click(
    job_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ExternalApplyClickResponse:
    """Track external apply link clicks separately without faking a submitted application."""
    click_data: ExternalApplyClickData = job_service.record_external_apply_click(
        db, current_user, job_id
    )
    return ExternalApplyClickResponse(data=click_data, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/jobs/{job_id}/campus-apply",
    response_model=CampusApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_campus_application(
    job_id: uuid.UUID,
    payload: CampusApplyRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> CampusApplicationResponse:
    """Submit a direct in-portal campus placement application with profile snapshot."""
    item = campus_placement_service.submit_campus_application(db, current_user, job_id, payload)
    return CampusApplicationResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/jobs/{job_id}/my-application",
    status_code=status.HTTP_200_OK,
)
def get_my_campus_application(
    job_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Fetch the authenticated student's formal campus application for a job, if any."""
    item = campus_placement_service.get_my_campus_application(db, current_user, job_id)
    return {"data": item, "meta": MetaInfo(request_id=_req_id(request))}


@router.delete(
    "/jobs/{job_id}/my-application",
    response_model=CampusApplicationResponse,
    status_code=status.HTTP_200_OK,
)
def withdraw_my_campus_application(
    job_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> CampusApplicationResponse:
    """Withdraw an active in-portal campus application before the opportunity deadline."""
    item = campus_placement_service.withdraw_campus_application(db, current_user, job_id)
    return CampusApplicationResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/campus-applications/me",
    response_model=CampusApplicationListResponse,
    status_code=status.HTTP_200_OK,
)
def list_my_campus_applications(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> CampusApplicationListResponse:
    """List all formal campus placement applications submitted by the student."""
    items = campus_placement_service.list_my_campus_applications(db, current_user)
    return CampusApplicationListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.post("/applications", response_model=JobApplicationResponse, status_code=status.HTTP_200_OK)
def upsert_application(
    payload: ApplicationCreateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> JobApplicationResponse:
    """Create or update a self-reported application status entry."""
    item = job_service.upsert_application(db, current_user, payload)
    return JobApplicationResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/applications/me", response_model=JobApplicationListResponse, status_code=status.HTTP_200_OK
)
def list_my_applications(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> JobApplicationListResponse:
    """List the student's tracked applications."""
    items = job_service.list_my_applications(db, current_user)
    return JobApplicationListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/applications/{application_id}",
    response_model=JobApplicationResponse,
    status_code=status.HTTP_200_OK,
)
def update_application(
    application_id: uuid.UUID,
    payload: ApplicationUpdateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> JobApplicationResponse:
    """Update status, date, or notes for an owned tracked application."""
    item = job_service.update_application(db, current_user, application_id, payload)
    return JobApplicationResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get("/job-alerts", response_model=JobAlertListResponse, status_code=status.HTTP_200_OK)
def list_job_alerts(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> JobAlertListResponse:
    """List saved job alert preferences."""
    items = job_service.list_job_alerts(db, current_user)
    return JobAlertListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/job-alerts", response_model=JobAlertResponse, status_code=status.HTTP_201_CREATED
)
def create_job_alert(
    payload: JobAlertCreateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> JobAlertResponse:
    """Create a saved job search alert."""
    item = job_service.create_job_alert(db, current_user, payload)
    return JobAlertResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/job-alerts/{alert_id}", response_model=JobAlertResponse, status_code=status.HTTP_200_OK
)
def update_job_alert(
    alert_id: uuid.UUID,
    payload: JobAlertUpdateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> JobAlertResponse:
    """Toggle or update an owned job alert."""
    item = job_service.update_job_alert(db, current_user, alert_id, payload)
    return JobAlertResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.delete("/job-alerts/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job_alert(
    alert_id: uuid.UUID,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete an owned job alert."""
    job_service.delete_job_alert(db, current_user, alert_id)
