import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.integrations.jobs.deduplicator import compute_dedup_hash
from app.integrations.jobs.normalizer import sanitize_html
from app.models.auth import User
from app.models.job import CampusApplication, Job, JobApplication, JobSource, JobView, SavedJob
from app.models.system import AuditLog
from app.models.tpo import TPOProfile
from app.schemas.tpo import (
    EligibilityCriteria,
    TPOActivityItem,
    TPODashboardData,
    TPODashboardMetrics,
    TPOOpportunityCreate,
    TPOOpportunityItem,
    TPOOpportunityPerformanceItem,
    TPOOpportunityUpdate,
)
from app.services.admin_service import record_audit_log
from app.services.notification_service import dispatch_tpo_opportunity_notifications
from app.services.realtime_hub import publish_realtime_event

TPO_PROVIDER_KEY = "tpo_portal"

_TYPE_TO_EMPLOYMENT: dict[str, str] = {
    "full_time": "full_time",
    "graduate_trainee": "full_time",
    "placement_drive": "full_time",
    "internship": "internship",
    "part_time": "contract",
    "apprenticeship": "contract",
}


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def ensure_tpo_job_source(db: Session) -> JobSource:
    """Create or return internal JobSource row backing TPO-published opportunities."""
    existing = db.scalar(select(JobSource).where(JobSource.provider_key == TPO_PROVIDER_KEY))
    if existing is not None:
        return existing

    src = JobSource(
        provider_key=TPO_PROVIDER_KEY,
        display_name="College Placement Cell (TPO)",
        is_enabled=False,  # Internal portal only; never triggered as external scraper
        config={"internal": True},
        attribution_text="Posted by verified Training & Placement Officer",
        rate_limit_rpm=60,
        health_status="healthy",
    )
    db.add(src)
    try:
        db.commit()
        db.refresh(src)
        return src
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(JobSource).where(JobSource.provider_key == TPO_PROVIDER_KEY))
        assert existing is not None
        return existing


def expire_overdue_tpo_opportunities(db: Session) -> int:
    """Automatically mark published TPO opportunities past their deadline as expired."""
    now = datetime.now(UTC)
    rows = list(
        db.scalars(
            select(Job).where(
                Job.tpo_profile_id.is_not(None),
                Job.opportunity_status == "published",
                Job.expires_at.is_not(None),
            )
        ).all()
    )
    expired = 0
    for job in rows:
        if job.expires_at is not None and _ensure_utc(job.expires_at) <= now:
            job.opportunity_status = "expired"
            job.is_active = False
            expired += 1
    if expired > 0:
        db.commit()
    return expired


def _clean_skill_list(raw: list[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in raw:
        val = item.strip()
        if val and val.lower() not in seen:
            seen.add(val.lower())
            cleaned.append(val[:80])
    return cleaned


def _engagement_counts(
    db: Session, job_ids: list[uuid.UUID]
) -> tuple[dict[uuid.UUID, int], dict[uuid.UUID, int], dict[uuid.UUID, int]]:
    if not job_ids:
        return {}, {}, {}
    views_map = {
        jid: int(cnt)
        for jid, cnt in db.execute(
            select(JobView.job_id, func.count(JobView.id))
            .where(JobView.job_id.in_(job_ids))
            .group_by(JobView.job_id)
        ).all()
    }
    saved_map = {
        jid: int(cnt)
        for jid, cnt in db.execute(
            select(SavedJob.job_id, func.count(SavedJob.id))
            .where(SavedJob.job_id.in_(job_ids))
            .group_by(SavedJob.job_id)
        ).all()
    }
    apps_map = {
        jid: int(cnt)
        for jid, cnt in db.execute(
            select(JobApplication.job_id, func.count(JobApplication.id))
            .where(JobApplication.job_id.in_(job_ids))
            .group_by(JobApplication.job_id)
        ).all()
    }
    for jid, cnt in db.execute(
        select(CampusApplication.job_id, func.count(CampusApplication.id))
        .where(
            CampusApplication.job_id.in_(job_ids),
            CampusApplication.status != "withdrawn",
        )
        .group_by(CampusApplication.job_id)
    ).all():
        apps_map[jid] = apps_map.get(jid, 0) + int(cnt)
    return views_map, saved_map, apps_map


def to_opportunity_item(
    job: Job,
    *,
    institution_name: str,
    views_count: int = 0,
    saved_count: int = 0,
    applications_count: int = 0,
) -> TPOOpportunityItem:
    criteria = EligibilityCriteria.model_validate(job.eligibility_criteria or {})
    return TPOOpportunityItem(
        id=job.id,
        tpo_profile_id=job.tpo_profile_id or uuid.UUID(int=0),
        institution_name=institution_name,
        title=job.title,
        company=job.company,
        company_logo_url=job.company_logo_url,
        opportunity_type=job.opportunity_type,  # type: ignore[arg-type]
        opportunity_status=job.opportunity_status,  # type: ignore[arg-type]
        description_sanitized=job.description_sanitized,
        responsibilities=job.responsibilities,
        required_skills=list(job.required_skills or []),
        preferred_skills=list(job.preferred_skills or []),
        eligibility_criteria=criteria,
        location=job.location,
        remote_type=job.remote_type,  # type: ignore[arg-type]
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        compensation_label=job.compensation_label,
        application_open_at=job.application_open_at,
        deadline_at=job.expires_at,
        published_at=job.published_at,
        apply_url=job.apply_url,
        accept_portal_applications=bool(job.accept_portal_applications),
        contact_info=job.contact_info,
        additional_instructions=job.additional_instructions,
        views_count=views_count,
        saved_count=saved_count,
        applications_count=applications_count,
        external_apply_clicks=job.external_apply_clicks,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _get_owned_opportunity(db: Session, tpo: TPOProfile, opportunity_id: uuid.UUID) -> Job:
    job = db.scalar(
        select(Job).where(Job.id == opportunity_id, Job.tpo_profile_id.is_not(None))
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found"
        )
    if job.tpo_profile_id != tpo.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to modify another TPO's opportunity",
        )
    return job


def list_tpo_opportunities(
    db: Session,
    tpo: TPOProfile,
    *,
    opportunity_status: str | None = None,
    opportunity_type: str | None = None,
    q: str | None = None,
) -> list[TPOOpportunityItem]:
    expire_overdue_tpo_opportunities(db)
    stmt = (
        select(Job)
        .where(Job.tpo_profile_id == tpo.id)
        .order_by(Job.updated_at.desc(), Job.created_at.desc())
    )
    if opportunity_status and opportunity_status.strip():
        stmt = stmt.where(Job.opportunity_status == opportunity_status.strip())
    if opportunity_type and opportunity_type.strip():
        stmt = stmt.where(Job.opportunity_type == opportunity_type.strip())

    rows = list(db.scalars(stmt).all())
    if q and q.strip():
        needle = q.strip().lower()
        rows = [
            j
            for j in rows
            if needle in j.title.lower()
            or needle in j.company.lower()
            or needle in j.location.lower()
        ]

    views_map, saved_map, apps_map = _engagement_counts(db, [j.id for j in rows])
    return [
        to_opportunity_item(
            job,
            institution_name=tpo.institution_name,
            views_count=views_map.get(job.id, 0),
            saved_count=saved_map.get(job.id, 0),
            applications_count=apps_map.get(job.id, 0),
        )
        for job in rows
    ]


def get_tpo_opportunity(
    db: Session, tpo: TPOProfile, opportunity_id: uuid.UUID
) -> TPOOpportunityItem:
    expire_overdue_tpo_opportunities(db)
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    views_map, saved_map, apps_map = _engagement_counts(db, [job.id])
    return to_opportunity_item(
        job,
        institution_name=tpo.institution_name,
        views_count=views_map.get(job.id, 0),
        saved_count=saved_map.get(job.id, 0),
        applications_count=apps_map.get(job.id, 0),
    )


def create_opportunity(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    payload: TPOOpportunityCreate,
    *,
    client_ip: str | None = None,
) -> TPOOpportunityItem:
    source = ensure_tpo_job_source(db)
    now = datetime.now(UTC)
    is_pub = payload.publish_immediately
    emp_type = _TYPE_TO_EMPLOYMENT.get(payload.opportunity_type, "full_time")
    exp_level = "internship" if payload.opportunity_type == "internship" else "fresher"

    job = Job(
        source_id=source.id,
        tpo_profile_id=tpo.id,
        external_job_id=f"tpo-{uuid.uuid4()}",
        dedup_hash=compute_dedup_hash(payload.title, payload.company, payload.location),
        title=payload.title.strip(),
        company=payload.company.strip(),
        company_logo_url=payload.company_logo_url,
        opportunity_type=payload.opportunity_type,
        opportunity_status="published" if is_pub else "draft",
        employment_type=emp_type,
        experience_level=exp_level,
        location=payload.location.strip(),
        remote_type=payload.remote_type,
        description_sanitized=sanitize_html(payload.description.strip()),
        responsibilities=sanitize_html(payload.responsibilities.strip())
        if payload.responsibilities
        else None,
        required_skills=_clean_skill_list(payload.required_skills),
        preferred_skills=_clean_skill_list(payload.preferred_skills),
        eligibility_criteria=payload.eligibility_criteria.model_dump(),
        salary_min=payload.salary_min,
        salary_max=payload.salary_max,
        salary_currency=(payload.salary_currency or "INR").upper(),
        compensation_label=payload.compensation_label.strip()
        if payload.compensation_label
        else None,
        application_open_at=payload.application_open_at,
        expires_at=payload.deadline_at,
        posted_at=now if is_pub else None,
        published_at=now if is_pub else None,
        last_verified_at=now,
        apply_url=payload.apply_url or "",
        accept_portal_applications=payload.accept_portal_applications,
        contact_info=payload.contact_info.strip() if payload.contact_info else None,
        additional_instructions=payload.additional_instructions.strip()
        if payload.additional_instructions
        else None,
        is_active=is_pub,
    )
    db.add(job)
    db.flush()

    record_audit_log(
        db,
        actor=actor,
        action="tpo_opportunity.published" if is_pub else "tpo_opportunity.created",
        resource_type="tpo_opportunity",
        resource_id=str(job.id),
        changes={
            "title": job.title,
            "company": job.company,
            "opportunity_type": job.opportunity_type,
            "opportunity_status": job.opportunity_status,
        },
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(job)

    if is_pub:
        dispatch_tpo_opportunity_notifications(db, job)
        publish_realtime_event(
            {
                "type": "jobs_synced",
                "title": f"New Campus Opportunity: {job.title}",
                "description": f"Posted by TPO ({tpo.institution_name}) · {job.company}",
                "href": "/jobs?scope=tpo",
            }
        )

    return to_opportunity_item(job, institution_name=tpo.institution_name)


def update_opportunity(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    payload: TPOOpportunityUpdate,
    *,
    client_ip: str | None = None,
) -> TPOOpportunityItem:
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    changes: dict[str, object] = {}

    if payload.title is not None:
        job.title = payload.title.strip()
        changes["title"] = job.title
    if payload.company is not None:
        job.company = payload.company.strip()
        changes["company"] = job.company
    if payload.company_logo_url is not None:
        job.company_logo_url = payload.company_logo_url
    if payload.opportunity_type is not None:
        job.opportunity_type = payload.opportunity_type
        job.employment_type = _TYPE_TO_EMPLOYMENT.get(payload.opportunity_type, "full_time")
        job.experience_level = (
            "internship" if payload.opportunity_type == "internship" else "fresher"
        )
        changes["opportunity_type"] = job.opportunity_type
    if payload.description is not None:
        job.description_sanitized = sanitize_html(payload.description.strip())
    if payload.responsibilities is not None:
        job.responsibilities = (
            sanitize_html(payload.responsibilities.strip()) if payload.responsibilities else None
        )
    if payload.required_skills is not None:
        job.required_skills = _clean_skill_list(payload.required_skills)
    if payload.preferred_skills is not None:
        job.preferred_skills = _clean_skill_list(payload.preferred_skills)
    if payload.eligibility_criteria is not None:
        job.eligibility_criteria = payload.eligibility_criteria.model_dump()
    if payload.location is not None:
        job.location = payload.location.strip()
    if payload.remote_type is not None:
        job.remote_type = payload.remote_type
    if payload.salary_min is not None:
        job.salary_min = payload.salary_min
    if payload.salary_max is not None:
        job.salary_max = payload.salary_max
    if payload.salary_currency is not None:
        job.salary_currency = payload.salary_currency.upper()
    if payload.compensation_label is not None:
        job.compensation_label = payload.compensation_label.strip() or None
    if payload.application_open_at is not None:
        job.application_open_at = payload.application_open_at
    if payload.deadline_at is not None:
        job.expires_at = payload.deadline_at
        if job.opportunity_status == "expired":
            job.opportunity_status = "draft"
            job.is_active = False
    if payload.apply_url is not None:
        job.apply_url = payload.apply_url
    if payload.accept_portal_applications is not None:
        job.accept_portal_applications = payload.accept_portal_applications
        changes["accept_portal_applications"] = job.accept_portal_applications
    if payload.contact_info is not None:
        job.contact_info = payload.contact_info.strip() or None
    if payload.additional_instructions is not None:
        job.additional_instructions = payload.additional_instructions.strip() or None

    job.dedup_hash = compute_dedup_hash(job.title, job.company, job.location)
    record_audit_log(
        db,
        actor=actor,
        action="tpo_opportunity.updated",
        resource_type="tpo_opportunity",
        resource_id=str(job.id),
        changes=changes or {"updated": True},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(job)

    views_map, saved_map, apps_map = _engagement_counts(db, [job.id])
    return to_opportunity_item(
        job,
        institution_name=tpo.institution_name,
        views_count=views_map.get(job.id, 0),
        saved_count=saved_map.get(job.id, 0),
        applications_count=apps_map.get(job.id, 0),
    )


def publish_opportunity(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    *,
    client_ip: str | None = None,
) -> TPOOpportunityItem:
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    now = datetime.now(UTC)
    if job.expires_at is None or _ensure_utc(job.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Update the application deadline to a future date before publishing",
        )

    job.opportunity_status = "published"
    job.is_active = True
    job.published_at = job.published_at or now
    job.posted_at = job.posted_at or now
    job.last_verified_at = now

    record_audit_log(
        db,
        actor=actor,
        action="tpo_opportunity.published",
        resource_type="tpo_opportunity",
        resource_id=str(job.id),
        changes={"title": job.title, "company": job.company, "opportunity_status": "published"},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(job)

    dispatch_tpo_opportunity_notifications(db, job)
    publish_realtime_event(
        {
            "type": "jobs_synced",
            "title": f"New Campus Opportunity: {job.title}",
            "description": f"Posted by TPO ({tpo.institution_name}) · {job.company}",
            "href": "/jobs?scope=tpo",
        }
    )

    views_map, saved_map, apps_map = _engagement_counts(db, [job.id])
    return to_opportunity_item(
        job,
        institution_name=tpo.institution_name,
        views_count=views_map.get(job.id, 0),
        saved_count=saved_map.get(job.id, 0),
        applications_count=apps_map.get(job.id, 0),
    )


def close_opportunity(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    *,
    client_ip: str | None = None,
) -> TPOOpportunityItem:
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    job.opportunity_status = "closed"
    job.is_active = False

    record_audit_log(
        db,
        actor=actor,
        action="tpo_opportunity.closed",
        resource_type="tpo_opportunity",
        resource_id=str(job.id),
        changes={"title": job.title, "opportunity_status": "closed"},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(job)

    views_map, saved_map, apps_map = _engagement_counts(db, [job.id])
    return to_opportunity_item(
        job,
        institution_name=tpo.institution_name,
        views_count=views_map.get(job.id, 0),
        saved_count=saved_map.get(job.id, 0),
        applications_count=apps_map.get(job.id, 0),
    )


def delete_opportunity(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    *,
    client_ip: str | None = None,
) -> None:
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    record_audit_log(
        db,
        actor=actor,
        action="tpo_opportunity.deleted",
        resource_type="tpo_opportunity",
        resource_id=str(job.id),
        changes={"title": job.title, "company": job.company},
        client_ip=client_ip,
    )
    db.delete(job)
    db.commit()


def get_tpo_dashboard(db: Session, actor: User, tpo: TPOProfile) -> TPODashboardData:
    """Compute live PostgreSQL metrics, opportunity performance, and recent activity for a TPO."""
    expire_overdue_tpo_opportunities(db)
    jobs = list(
        db.scalars(
            select(Job)
            .where(Job.tpo_profile_id == tpo.id)
            .order_by(Job.updated_at.desc(), Job.created_at.desc())
        ).all()
    )
    job_ids = [j.id for j in jobs]
    views_map, saved_map, apps_map = _engagement_counts(db, job_ids)

    published_jobs = [j for j in jobs if j.opportunity_status == "published"]
    active_internships = sum(1 for j in published_jobs if j.opportunity_type == "internship")
    active_jobs = sum(1 for j in published_jobs if j.opportunity_type != "internship")

    metrics = TPODashboardMetrics(
        total_published=len(published_jobs),
        active_jobs=active_jobs,
        active_internships=active_internships,
        draft_count=sum(1 for j in jobs if j.opportunity_status == "draft"),
        closed_count=sum(1 for j in jobs if j.opportunity_status == "closed"),
        expired_count=sum(1 for j in jobs if j.opportunity_status == "expired"),
        total_applications=sum(apps_map.values()),
        total_views=sum(views_map.values()),
        total_external_clicks=sum(j.external_apply_clicks for j in jobs),
    )

    performance = [
        TPOOpportunityPerformanceItem(
            id=j.id,
            title=j.title,
            company=j.company,
            opportunity_type=j.opportunity_type,  # type: ignore[arg-type]
            opportunity_status=j.opportunity_status,  # type: ignore[arg-type]
            views_count=views_map.get(j.id, 0),
            saved_count=saved_map.get(j.id, 0),
            applications_count=apps_map.get(j.id, 0),
            external_apply_clicks=j.external_apply_clicks,
            deadline_at=j.expires_at,
        )
        for j in jobs[:12]
    ]

    audit_rows = list(
        db.scalars(
            select(AuditLog)
            .where(
                AuditLog.actor_user_id == actor.id,
                AuditLog.resource_type == "tpo_opportunity",
            )
            .order_by(AuditLog.created_at.desc())
            .limit(12)
        ).all()
    )
    activity = [
        TPOActivityItem(
            id=entry.id,
            action=entry.action,
            resource_id=entry.resource_id,
            details=(
                f"{entry.changes.get('title', 'Opportunity')} "
                f"({entry.changes.get('opportunity_status', entry.action.split('.')[-1])})"
            ),
            created_at=entry.created_at,
        )
        for entry in audit_rows
    ]

    return TPODashboardData(
        approval_status=tpo.approval_status,  # type: ignore[arg-type]
        institution_name=tpo.institution_name,
        metrics=metrics,
        performance=performance,
        recent_activity=activity,
    )
