import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.models.auth import User
from app.schemas.admin import (
    AdminCareerCreate,
    AdminCareerListResponse,
    AdminCareerResponse,
    AdminCareerUpdate,
    AdminJobSourceListResponse,
    AdminJobSourceResponse,
    AdminJobSourceUpdate,
    AdminJobSyncLogListResponse,
    AdminJobSyncLogResponse,
    AdminProjectCreate,
    AdminProjectListResponse,
    AdminProjectResponse,
    AdminProjectUpdate,
    AdminQuestionCreate,
    AdminQuestionListResponse,
    AdminQuestionResponse,
    AdminQuestionUpdate,
    AdminResourceCreate,
    AdminResourceListResponse,
    AdminResourceResponse,
    AdminResourceUpdate,
    AdminSkillCreate,
    AdminSkillListResponse,
    AdminSkillResponse,
    AdminTPOApprovalUpdate,
    AdminTPOInviteRequest,
    AdminTPOListResponse,
    AdminTPOOpportunityListResponse,
    AdminTPOOpportunityModerate,
    AdminTPOOpportunityResponse,
    AdminTPOResponse,
    AuditLogListResponse,
    PlatformAnalyticsResponse,
    StudentRosterResponse,
)
from app.schemas.auth import AdminUserRoleUpdate, UserResponse
from app.schemas.health import MetaInfo
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["administration-and-analytics"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get(
    "/analytics/overview",
    response_model=PlatformAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def get_analytics_overview(
    request: Request,
    db: Session = Depends(get_db),
) -> PlatformAnalyticsResponse:
    """Return live PostgreSQL-derived platform analytics across all modules."""
    overview = admin_service.get_platform_analytics(db)
    return PlatformAnalyticsResponse(data=overview, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/students",
    response_model=StudentRosterResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_students(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1, le=200),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> StudentRosterResponse:
    """Paginated student roster with minimized PII."""
    roster = admin_service.list_students(db, q=q, page=page, page_size=page_size)
    return StudentRosterResponse(data=roster, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/users/{user_id}/role",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def update_user_role_audited(
    user_id: uuid.UUID,
    payload: AdminUserRoleUpdate,
    request: Request,
    actor: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Assign student/admin role or active flag (super_admin only, logged to audit_logs)."""
    from app.api.v1.users import update_user_role

    return update_user_role(user_id=user_id, payload=payload, request=request, actor=actor, db=db)


@router.get(
    "/careers",
    response_model=AdminCareerListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_careers(request: Request, db: Session = Depends(get_db)) -> AdminCareerListResponse:
    return AdminCareerListResponse(
        data=admin_service.list_admin_careers(db),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/careers",
    response_model=AdminCareerResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_career(
    payload: AdminCareerCreate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminCareerResponse:
    item = admin_service.create_admin_career(db, actor, payload, client_ip=_client_ip(request))
    return AdminCareerResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/careers/{career_id}",
    response_model=AdminCareerResponse,
    status_code=status.HTTP_200_OK,
)
def update_career(
    career_id: uuid.UUID,
    payload: AdminCareerUpdate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminCareerResponse:
    item = admin_service.update_admin_career(
        db, actor, career_id, payload, client_ip=_client_ip(request)
    )
    return AdminCareerResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/skills",
    response_model=AdminSkillListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_skills(request: Request, db: Session = Depends(get_db)) -> AdminSkillListResponse:
    return AdminSkillListResponse(
        data=admin_service.list_admin_skills(db),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/skills",
    response_model=AdminSkillResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_skill(
    payload: AdminSkillCreate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminSkillResponse:
    item = admin_service.create_admin_skill(db, actor, payload, client_ip=_client_ip(request))
    return AdminSkillResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/resources",
    response_model=AdminResourceListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_resources(
    request: Request, db: Session = Depends(get_db)
) -> AdminResourceListResponse:
    return AdminResourceListResponse(
        data=admin_service.list_admin_resources(db),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/resources",
    response_model=AdminResourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_resource(
    payload: AdminResourceCreate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminResourceResponse:
    item = admin_service.create_admin_resource(db, actor, payload, client_ip=_client_ip(request))
    return AdminResourceResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/resources/{resource_id}",
    response_model=AdminResourceResponse,
    status_code=status.HTTP_200_OK,
)
def update_resource(
    resource_id: uuid.UUID,
    payload: AdminResourceUpdate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminResourceResponse:
    item = admin_service.update_admin_resource(
        db, actor, resource_id, payload, client_ip=_client_ip(request)
    )
    return AdminResourceResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/projects",
    response_model=AdminProjectListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_projects(request: Request, db: Session = Depends(get_db)) -> AdminProjectListResponse:
    return AdminProjectListResponse(
        data=admin_service.list_admin_projects(db),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/projects",
    response_model=AdminProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    payload: AdminProjectCreate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminProjectResponse:
    item = admin_service.create_admin_project(db, actor, payload, client_ip=_client_ip(request))
    return AdminProjectResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/projects/{project_id}",
    response_model=AdminProjectResponse,
    status_code=status.HTTP_200_OK,
)
def update_project(
    project_id: uuid.UUID,
    payload: AdminProjectUpdate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminProjectResponse:
    item = admin_service.update_admin_project(
        db, actor, project_id, payload, client_ip=_client_ip(request)
    )
    return AdminProjectResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/questions",
    response_model=AdminQuestionListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_questions(
    request: Request, db: Session = Depends(get_db)
) -> AdminQuestionListResponse:
    return AdminQuestionListResponse(
        data=admin_service.list_admin_questions(db),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/questions",
    response_model=AdminQuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    payload: AdminQuestionCreate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminQuestionResponse:
    item = admin_service.create_admin_question(db, actor, payload, client_ip=_client_ip(request))
    return AdminQuestionResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/questions/{question_id}",
    response_model=AdminQuestionResponse,
    status_code=status.HTTP_200_OK,
)
def update_question(
    question_id: uuid.UUID,
    payload: AdminQuestionUpdate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminQuestionResponse:
    item = admin_service.update_admin_question(
        db, actor, question_id, payload, client_ip=_client_ip(request)
    )
    return AdminQuestionResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/job-sources",
    response_model=AdminJobSourceListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_job_sources(
    request: Request, db: Session = Depends(get_db)
) -> AdminJobSourceListResponse:
    return AdminJobSourceListResponse(
        data=admin_service.list_admin_job_sources(db),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.patch(
    "/job-sources/{provider_key}",
    response_model=AdminJobSourceResponse,
    status_code=status.HTTP_200_OK,
)
def update_job_source(
    provider_key: str,
    payload: AdminJobSourceUpdate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminJobSourceResponse:
    item = admin_service.update_admin_job_source(
        db, actor, provider_key, payload, client_ip=_client_ip(request)
    )
    return AdminJobSourceResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/job-sources/{provider_key}/sync",
    response_model=AdminJobSyncLogResponse,
    status_code=status.HTTP_200_OK,
)
def trigger_job_sync(
    provider_key: str,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminJobSyncLogResponse:
    """Trigger an audited manual sync run for a configured job source."""
    log = admin_service.trigger_admin_job_sync(
        db, actor, provider_key, client_ip=_client_ip(request)
    )
    return AdminJobSyncLogResponse(data=log, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/job-sync-logs",
    response_model=AdminJobSyncLogListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_job_sync_logs(
    request: Request, db: Session = Depends(get_db)
) -> AdminJobSyncLogListResponse:
    return AdminJobSyncLogListResponse(
        data=admin_service.list_admin_job_sync_logs(db),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get(
    "/audit-logs",
    response_model=AuditLogListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_audit_logs(
    request: Request,
    action: str | None = Query(default=None, max_length=80),
    resource_type: str | None = Query(default=None, max_length=60),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    """Read-only stream of immutable administrative audit logs."""
    logs = admin_service.list_audit_logs(
        db, action=action, resource_type=resource_type, limit=limit
    )
    return AuditLogListResponse(data=logs, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/tpos",
    response_model=AdminTPOListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_tpos(
    request: Request,
    approval_status: str | None = Query(default=None, max_length=20),
    db: Session = Depends(get_db),
) -> AdminTPOListResponse:
    """List TPO accounts and their approval status."""
    items = admin_service.list_admin_tpos(db, approval_status=approval_status)
    return AdminTPOListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/tpos/invite",
    response_model=AdminTPOResponse,
    status_code=status.HTTP_201_CREATED,
)
def invite_tpo(
    payload: AdminTPOInviteRequest,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminTPOResponse:
    """Invite and pre-approve an institutional TPO account."""
    item = admin_service.invite_admin_tpo(db, actor, payload, client_ip=_client_ip(request))
    return AdminTPOResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/tpos/{tpo_id}/approval",
    response_model=AdminTPOResponse,
    status_code=status.HTTP_200_OK,
)
def update_tpo_approval(
    tpo_id: uuid.UUID,
    payload: AdminTPOApprovalUpdate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminTPOResponse:
    """Approve, reject, or suspend a TPO account (audited)."""
    item = admin_service.update_tpo_approval(
        db, actor, tpo_id, payload, client_ip=_client_ip(request)
    )
    return AdminTPOResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/tpo-opportunities",
    response_model=AdminTPOOpportunityListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_tpo_opportunities_admin(
    request: Request,
    opportunity_status: str | None = Query(default=None, max_length=20),
    db: Session = Depends(get_db),
) -> AdminTPOOpportunityListResponse:
    """List all institutional TPO opportunities for admin moderation."""
    items = admin_service.list_admin_tpo_opportunities(db, opportunity_status=opportunity_status)
    return AdminTPOOpportunityListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/tpo-opportunities/{opportunity_id}/moderate",
    response_model=AdminTPOOpportunityResponse,
    status_code=status.HTTP_200_OK,
)
def moderate_tpo_opportunity(
    opportunity_id: uuid.UUID,
    payload: AdminTPOOpportunityModerate,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdminTPOOpportunityResponse:
    """Moderate (close/republish) any institutional TPO opportunity (audited)."""
    item = admin_service.moderate_admin_tpo_opportunity(
        db, actor, opportunity_id, payload, client_ip=_client_ip(request)
    )
    return AdminTPOOpportunityResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.delete(
    "/tpo-opportunities/{opportunity_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_tpo_opportunity_admin(
    opportunity_id: uuid.UUID,
    request: Request,
    actor: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> None:
    """Delete an inappropriate TPO opportunity (audited)."""
    admin_service.delete_admin_tpo_opportunity(
        db, actor, opportunity_id, client_ip=_client_ip(request)
    )
