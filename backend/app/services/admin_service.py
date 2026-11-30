import re
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_ip, hash_password
from app.integrations.jobs.normalizer import validate_apply_url
from app.models.ai import AIConversation, AIMessage, ResumeAnalysis
from app.models.assessment import Assessment
from app.models.auth import User
from app.models.career import Career, RecommendationItem
from app.models.job import Job, JobApplication, JobSource, JobSyncLog, SavedJob
from app.models.prep import InterviewQuestion, ProjectCatalog
from app.models.profile import Skill, StudentProfile
from app.models.roadmap import LearningResource, Roadmap
from app.models.system import AuditLog
from app.models.tpo import TPOProfile
from app.schemas.admin import (
    AdminCareerCreate,
    AdminCareerItem,
    AdminCareerUpdate,
    AdminJobSourceItem,
    AdminJobSourceUpdate,
    AdminJobSyncLogItem,
    AdminProjectCreate,
    AdminProjectItem,
    AdminProjectUpdate,
    AdminQuestionCreate,
    AdminQuestionItem,
    AdminQuestionUpdate,
    AdminResourceCreate,
    AdminResourceItem,
    AdminResourceUpdate,
    AdminSkillCreate,
    AdminSkillItem,
    AdminTPOApprovalUpdate,
    AdminTPOInviteRequest,
    AdminTPOItem,
    AdminTPOOpportunityItem,
    AdminTPOOpportunityModerate,
    AuditLogItem,
    CareerDemandMetric,
    PlatformAnalyticsOverview,
    StudentRosterItem,
    StudentRosterPage,
)
from app.services.career_seed import ensure_default_careers
from app.services.job_sync_service import ensure_default_job_sources, sync_job_source
from app.services.prep_seed import ensure_default_prep_banks


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")


def record_audit_log(
    db: Session,
    *,
    actor: User,
    action: str,
    resource_type: str,
    resource_id: str,
    changes: dict[str, Any],
    client_ip: str | None = None,
) -> AuditLog:
    """Append an immutable administrative audit trail record."""
    entry = AuditLog(
        actor_user_id=actor.id,
        actor_email=actor.email,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        changes=changes,
        ip_hash=hash_ip(client_ip),
    )
    db.add(entry)
    return entry


def get_platform_analytics(db: Session) -> PlatformAnalyticsOverview:
    """Compute real database-backed analytics across all platform modules."""
    ensure_default_careers(db)
    ensure_default_prep_banks(db)
    ensure_default_job_sources(db)

    total_users = db.scalar(select(func.count(User.id))) or 0
    total_students = db.scalar(select(func.count(User.id)).where(User.role == "student")) or 0
    verified_students = (
        db.scalar(
            select(func.count(User.id)).where(User.role == "student", User.is_verified.is_(True))
        )
        or 0
    )
    total_admins = (
        db.scalar(select(func.count(User.id)).where(User.role.in_(["admin", "super_admin"]))) or 0
    )
    total_tpos = db.scalar(select(func.count(TPOProfile.id))) or 0
    pending_tpo_approvals = (
        db.scalar(
            select(func.count(TPOProfile.id)).where(TPOProfile.approval_status == "pending")
        )
        or 0
    )
    assessments_submitted = (
        db.scalar(select(func.count(Assessment.id)).where(Assessment.status == "submitted")) or 0
    )

    total_careers = db.scalar(select(func.count(Career.id))) or 0
    total_skills = db.scalar(select(func.count(Skill.id))) or 0
    total_resources = db.scalar(select(func.count(LearningResource.id))) or 0
    total_projects = db.scalar(select(func.count(ProjectCatalog.id))) or 0
    total_questions = db.scalar(select(func.count(InterviewQuestion.id))) or 0

    active_jobs = db.scalar(select(func.count(Job.id)).where(Job.is_active.is_(True))) or 0
    saved_jobs = db.scalar(select(func.count(SavedJob.id))) or 0
    applications = db.scalar(select(func.count(JobApplication.id))) or 0

    ai_convs = db.scalar(select(func.count(AIConversation.id))) or 0
    ai_msgs = db.scalar(select(func.count(AIMessage.id)).where(AIMessage.role == "assistant")) or 0
    ai_fallbacks = (
        db.scalar(
            select(func.count(AIMessage.id)).where(
                AIMessage.role == "assistant", AIMessage.is_fallback.is_(True)
            )
        )
        or 0
    )
    resume_analyses = db.scalar(select(func.count(ResumeAnalysis.id))) or 0

    careers = list(db.scalars(select(Career).order_by(Career.title.asc())).all())
    rec_counts = dict(
        db.execute(
            select(RecommendationItem.career_id, func.count(RecommendationItem.id))
            .where(RecommendationItem.rank <= 3)
            .group_by(RecommendationItem.career_id)
        ).all()
    )
    roadmap_counts = dict(
        db.execute(
            select(Roadmap.career_id, func.count(Roadmap.id)).group_by(Roadmap.career_id)
        ).all()
    )

    demand = [
        CareerDemandMetric(
            career=c.title,
            students=int(rec_counts.get(c.id, 0)),
            roadmaps=int(roadmap_counts.get(c.id, 0)),
        )
        for c in careers
    ]
    demand.sort(key=lambda item: (item.students + item.roadmaps, item.career), reverse=True)

    return PlatformAnalyticsOverview(
        total_users=int(total_users),
        total_students=int(total_students),
        verified_students=int(verified_students),
        total_admins=int(total_admins),
        total_tpos=int(total_tpos),
        pending_tpo_approvals=int(pending_tpo_approvals),
        assessments_submitted=int(assessments_submitted),
        total_careers=int(total_careers),
        total_skills=int(total_skills),
        total_resources=int(total_resources),
        total_projects=int(total_projects),
        total_interview_questions=int(total_questions),
        active_jobs_count=int(active_jobs),
        saved_jobs_count=int(saved_jobs),
        applications_count=int(applications),
        ai_conversations_count=int(ai_convs),
        ai_messages_count=int(ai_msgs),
        ai_fallback_messages_count=int(ai_fallbacks),
        resume_analyses_count=int(resume_analyses),
        career_demand=demand[:8],
    )


def list_students(
    db: Session, *, q: str | None = None, page: int = 1, page_size: int = 25
) -> StudentRosterPage:
    """Return paginated student accounts with minimized PII."""
    stmt = (
        select(User)
        .options(joinedload(User.profile).joinedload(StudentProfile.skills))
        .where(User.role == "student")
        .order_by(User.created_at.desc())
    )
    all_students = list(db.scalars(stmt).unique().all())
    if q and q.strip():
        needle = q.strip().lower()
        all_students = [s for s in all_students if needle in s.email.lower()]

    total = len(all_students)
    start = (page - 1) * page_size
    sliced = all_students[start : start + page_size]

    items = [
        StudentRosterItem(
            id=u.id,
            email=u.email,
            role=u.role,
            is_verified=u.is_verified,
            is_active=u.is_active,
            ai_data_consent=u.ai_data_consent,
            education_level=u.profile.education_level if u.profile else None,
            profile_completion_pct=u.profile.completion_pct if u.profile else 0,
            skill_count=len(u.profile.skills) if u.profile else 0,
            created_at=u.created_at,
        )
        for u in sliced
    ]
    return StudentRosterPage(items=items, total=total, page=page, page_size=page_size)


def list_admin_careers(db: Session) -> list[AdminCareerItem]:
    ensure_default_careers(db)
    rows = list(db.scalars(select(Career).order_by(Career.title.asc())).all())
    return [AdminCareerItem.model_validate(r, from_attributes=True) for r in rows]


def create_admin_career(
    db: Session, actor: User, payload: AdminCareerCreate, *, client_ip: str | None = None
) -> AdminCareerItem:
    slug = _slugify(payload.slug or payload.title)
    if db.scalar(select(Career).where(Career.slug == slug)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Career with slug '{slug}' already exists",
        )
    career = Career(
        slug=slug,
        title=payload.title.strip(),
        category=payload.category.strip(),
        description=payload.description.strip(),
        min_education_level=payload.min_education_level,
        experience_expectation=payload.experience_expectation,
        responsibilities=[],
        interest_vector={"technical_building": 0.7, "problem_solving": 0.7},
        related_career_slugs=[],
        dataset_version="admin-custom",
        is_active=True,
    )
    db.add(career)
    db.flush()
    record_audit_log(
        db,
        actor=actor,
        action="career.created",
        resource_type="career",
        resource_id=str(career.id),
        changes={"slug": career.slug, "title": career.title},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(career)
    return AdminCareerItem.model_validate(career, from_attributes=True)


def update_admin_career(
    db: Session,
    actor: User,
    career_id: uuid.UUID,
    payload: AdminCareerUpdate,
    *,
    client_ip: str | None = None,
) -> AdminCareerItem:
    career = db.get(Career, career_id)
    if career is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Career not found")
    changes: dict[str, Any] = {}
    if payload.title is not None:
        career.title = payload.title.strip()
        changes["title"] = career.title
    if payload.description is not None:
        career.description = payload.description.strip()
        changes["description_updated"] = True
    if payload.is_active is not None:
        career.is_active = payload.is_active
        changes["is_active"] = career.is_active
    record_audit_log(
        db,
        actor=actor,
        action="career.updated",
        resource_type="career",
        resource_id=str(career.id),
        changes=changes,
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(career)
    return AdminCareerItem.model_validate(career, from_attributes=True)


def list_admin_skills(db: Session) -> list[AdminSkillItem]:
    ensure_default_careers(db)
    rows = list(db.scalars(select(Skill).order_by(Skill.name.asc())).all())
    return [AdminSkillItem.model_validate(r, from_attributes=True) for r in rows]


def create_admin_skill(
    db: Session, actor: User, payload: AdminSkillCreate, *, client_ip: str | None = None
) -> AdminSkillItem:
    slug = _slugify(payload.name)
    if db.scalar(select(Skill).where(Skill.slug == slug)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Skill '{payload.name}' already exists",
        )
    skill = Skill(
        slug=slug,
        name=payload.name.strip(),
        category=payload.category.strip(),
        aliases=[a.strip() for a in payload.aliases if a.strip()],
        is_active=True,
    )
    db.add(skill)
    db.flush()
    record_audit_log(
        db,
        actor=actor,
        action="skill.created",
        resource_type="skill",
        resource_id=str(skill.id),
        changes={"slug": skill.slug, "name": skill.name},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(skill)
    return AdminSkillItem.model_validate(skill, from_attributes=True)


def list_admin_resources(db: Session) -> list[AdminResourceItem]:
    rows = list(
        db.scalars(select(LearningResource).order_by(LearningResource.title.asc())).all()
    )
    return [AdminResourceItem.model_validate(r, from_attributes=True) for r in rows]


def create_admin_resource(
    db: Session, actor: User, payload: AdminResourceCreate, *, client_ip: str | None = None
) -> AdminResourceItem:
    clean_url = validate_apply_url(payload.url)
    if clean_url is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Resource URL must use http:// or https://",
        )
    res = LearningResource(
        title=payload.title.strip(),
        url=clean_url,
        provider=payload.provider.strip(),
        resource_type=payload.resource_type,
        difficulty=payload.difficulty,
        is_free=payload.is_free,
        is_active=True,
    )
    db.add(res)
    db.flush()
    record_audit_log(
        db,
        actor=actor,
        action="resource.created",
        resource_type="learning_resource",
        resource_id=str(res.id),
        changes={"title": res.title, "provider": res.provider},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(res)
    return AdminResourceItem.model_validate(res, from_attributes=True)


def update_admin_resource(
    db: Session,
    actor: User,
    resource_id: uuid.UUID,
    payload: AdminResourceUpdate,
    *,
    client_ip: str | None = None,
) -> AdminResourceItem:
    res = db.get(LearningResource, resource_id)
    if res is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Learning resource not found"
        )
    changes: dict[str, Any] = {}
    if payload.title is not None:
        res.title = payload.title.strip()
        changes["title"] = res.title
    if payload.is_active is not None:
        res.is_active = payload.is_active
        changes["is_active"] = res.is_active
    record_audit_log(
        db,
        actor=actor,
        action="resource.updated",
        resource_type="learning_resource",
        resource_id=str(res.id),
        changes=changes,
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(res)
    return AdminResourceItem.model_validate(res, from_attributes=True)


def list_admin_projects(db: Session) -> list[AdminProjectItem]:
    ensure_default_prep_banks(db)
    rows = list(db.scalars(select(ProjectCatalog).order_by(ProjectCatalog.title.asc())).all())
    return [AdminProjectItem.model_validate(r, from_attributes=True) for r in rows]


def create_admin_project(
    db: Session, actor: User, payload: AdminProjectCreate, *, client_ip: str | None = None
) -> AdminProjectItem:
    ensure_default_careers(db)
    career = db.scalar(select(Career).where(Career.slug == payload.career_slug.strip().lower()))
    if career is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Career slug not found")
    slug = _slugify(payload.title)
    if db.scalar(select(ProjectCatalog).where(ProjectCatalog.slug == slug)) is not None:
        slug = f"{slug}-{uuid.uuid4().hex[:6]}"
    proj = ProjectCatalog(
        career_id=career.id,
        slug=slug,
        title=payload.title.strip(),
        problem_statement=payload.problem_statement.strip(),
        description=payload.description.strip(),
        technologies=[t.strip() for t in payload.technologies if t.strip()],
        difficulty=payload.difficulty,
        estimated_hours=payload.estimated_hours,
        milestones=[m.strip() for m in payload.milestones if m.strip()],
        resources=[],
        is_active=True,
    )
    db.add(proj)
    db.flush()
    record_audit_log(
        db,
        actor=actor,
        action="project.created",
        resource_type="project_catalog",
        resource_id=str(proj.id),
        changes={"slug": proj.slug, "career": career.slug},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(proj)
    return AdminProjectItem.model_validate(proj, from_attributes=True)


def update_admin_project(
    db: Session,
    actor: User,
    project_id: uuid.UUID,
    payload: AdminProjectUpdate,
    *,
    client_ip: str | None = None,
) -> AdminProjectItem:
    proj = db.get(ProjectCatalog, project_id)
    if proj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    changes: dict[str, Any] = {}
    if payload.title is not None:
        proj.title = payload.title.strip()
        changes["title"] = proj.title
    if payload.is_active is not None:
        proj.is_active = payload.is_active
        changes["is_active"] = proj.is_active
    record_audit_log(
        db,
        actor=actor,
        action="project.updated",
        resource_type="project_catalog",
        resource_id=str(proj.id),
        changes=changes,
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(proj)
    return AdminProjectItem.model_validate(proj, from_attributes=True)


def list_admin_questions(db: Session) -> list[AdminQuestionItem]:
    ensure_default_prep_banks(db)
    rows = list(
        db.scalars(select(InterviewQuestion).order_by(InterviewQuestion.created_at.desc())).all()
    )
    return [AdminQuestionItem.model_validate(r, from_attributes=True) for r in rows]


def create_admin_question(
    db: Session, actor: User, payload: AdminQuestionCreate, *, client_ip: str | None = None
) -> AdminQuestionItem:
    career_id: uuid.UUID | None = None
    if payload.career_slug:
        career = db.scalar(
            select(Career).where(Career.slug == payload.career_slug.strip().lower())
        )
        if career is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Career slug not found"
            )
        career_id = career.id
    q = InterviewQuestion(
        career_id=career_id,
        category=payload.category,
        difficulty=payload.difficulty,
        question_text=payload.question_text.strip(),
        guidance_points=[g.strip() for g in payload.guidance_points if g.strip()],
        is_active=True,
    )
    db.add(q)
    db.flush()
    record_audit_log(
        db,
        actor=actor,
        action="question.created",
        resource_type="interview_question",
        resource_id=str(q.id),
        changes={"category": q.category, "difficulty": q.difficulty},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(q)
    return AdminQuestionItem.model_validate(q, from_attributes=True)


def update_admin_question(
    db: Session,
    actor: User,
    question_id: uuid.UUID,
    payload: AdminQuestionUpdate,
    *,
    client_ip: str | None = None,
) -> AdminQuestionItem:
    q = db.get(InterviewQuestion, question_id)
    if q is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")
    changes: dict[str, Any] = {}
    if payload.is_active is not None:
        q.is_active = payload.is_active
        changes["is_active"] = q.is_active
    record_audit_log(
        db,
        actor=actor,
        action="question.updated",
        resource_type="interview_question",
        resource_id=str(q.id),
        changes=changes,
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(q)
    return AdminQuestionItem.model_validate(q, from_attributes=True)


def list_admin_job_sources(db: Session) -> list[AdminJobSourceItem]:
    sources = ensure_default_job_sources(db)
    return [AdminJobSourceItem.model_validate(s, from_attributes=True) for s in sources]


def update_admin_job_source(
    db: Session,
    actor: User,
    provider_key: str,
    payload: AdminJobSourceUpdate,
    *,
    client_ip: str | None = None,
) -> AdminJobSourceItem:
    ensure_default_job_sources(db)
    src = db.scalar(select(JobSource).where(JobSource.provider_key == provider_key))
    if src is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Job provider not found"
        )
    changes: dict[str, Any] = {}
    if payload.is_enabled is not None:
        src.is_enabled = payload.is_enabled
        src.health_status = "healthy" if payload.is_enabled else "disabled"
        changes["is_enabled"] = src.is_enabled
    if payload.config is not None:
        src.config = payload.config
        changes["config_keys"] = list(payload.config.keys())
    if payload.rate_limit_rpm is not None:
        src.rate_limit_rpm = payload.rate_limit_rpm
        changes["rate_limit_rpm"] = src.rate_limit_rpm
    record_audit_log(
        db,
        actor=actor,
        action="job_source.updated",
        resource_type="job_source",
        resource_id=provider_key,
        changes=changes,
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(src)
    return AdminJobSourceItem.model_validate(src, from_attributes=True)


def trigger_admin_job_sync(
    db: Session,
    actor: User,
    provider_key: str,
    *,
    client_ip: str | None = None,
) -> AdminJobSyncLogItem:
    ensure_default_job_sources(db)
    src = db.scalar(select(JobSource).where(JobSource.provider_key == provider_key))
    if src is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Job provider not found"
        )
    log = sync_job_source(db, provider_key, force=True)
    record_audit_log(
        db,
        actor=actor,
        action="job_source.synced",
        resource_type="job_source",
        resource_id=provider_key,
        changes={
            "status": log.status,
            "fetched": log.fetched_count,
            "inserted": log.inserted_count,
            "updated": log.updated_count,
        },
        client_ip=client_ip,
    )
    db.commit()
    return AdminJobSyncLogItem(
        id=log.id,
        provider_key=provider_key,
        status=log.status,
        fetched_count=log.fetched_count,
        inserted_count=log.inserted_count,
        updated_count=log.updated_count,
        expired_count=log.expired_count,
        error_summary=log.error_summary,
        started_at=log.started_at,
        finished_at=log.finished_at,
    )


def list_admin_job_sync_logs(db: Session) -> list[AdminJobSyncLogItem]:
    ensure_default_job_sources(db)
    logs = list(
        db.scalars(
            select(JobSyncLog)
            .options(joinedload(JobSyncLog.source))
            .order_by(JobSyncLog.started_at.desc())
            .limit(40)
        ).all()
    )
    return [
        AdminJobSyncLogItem(
            id=log.id,
            provider_key=log.source.provider_key if log.source else "unknown",
            status=log.status,
            fetched_count=log.fetched_count,
            inserted_count=log.inserted_count,
            updated_count=log.updated_count,
            expired_count=log.expired_count,
            error_summary=log.error_summary,
            started_at=log.started_at,
            finished_at=log.finished_at,
        )
        for log in logs
    ]


def list_audit_logs(
    db: Session,
    *,
    action: str | None = None,
    resource_type: str | None = None,
    limit: int = 50,
) -> list[AuditLogItem]:
    """Read-only stream of immutable administrative audit logs."""
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if action and action.strip():
        stmt = stmt.where(AuditLog.action == action.strip())
    if resource_type and resource_type.strip():
        stmt = stmt.where(AuditLog.resource_type == resource_type.strip())
    rows = list(db.scalars(stmt).all())
    return [AuditLogItem.model_validate(r, from_attributes=True) for r in rows]


def _to_admin_tpo_item(profile: TPOProfile) -> AdminTPOItem:
    return AdminTPOItem(
        id=profile.id,
        user_id=profile.user_id,
        full_name=profile.full_name,
        official_email=profile.official_email,
        institution_name=profile.institution_name,
        department=profile.department,
        designation=profile.designation,
        contact_number=profile.contact_number,
        approval_status=profile.approval_status,  # type: ignore[arg-type]
        is_verified=bool(profile.user.is_verified) if profile.user else False,
        is_active=bool(profile.user.is_active) if profile.user else False,
        approved_at=profile.approved_at,
        rejection_reason=profile.rejection_reason,
        created_at=profile.created_at,
    )


def list_admin_tpos(db: Session, *, approval_status: str | None = None) -> list[AdminTPOItem]:
    """List institutional TPO accounts filtered optionally by approval status."""
    stmt = (
        select(TPOProfile)
        .options(joinedload(TPOProfile.user))
        .order_by(TPOProfile.created_at.desc())
    )
    if approval_status and approval_status.strip():
        stmt = stmt.where(TPOProfile.approval_status == approval_status.strip())
    rows = list(db.scalars(stmt).all())
    return [_to_admin_tpo_item(row) for row in rows]


def invite_admin_tpo(
    db: Session,
    actor: User,
    payload: AdminTPOInviteRequest,
    *,
    client_ip: str | None = None,
) -> AdminTPOItem:
    """Create an admin-invited, pre-approved, pre-verified TPO account."""
    normalized_email = payload.official_email.strip().lower()
    if db.scalar(select(User).where(User.email == normalized_email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this official email already exists",
        )

    now = datetime.now(UTC)
    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.temporary_password),
        role="tpo",
        is_verified=True,
        is_active=True,
        age_confirmed=True,
        ai_data_consent=False,
    )
    db.add(user)
    db.flush()

    profile = TPOProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        official_email=normalized_email,
        institution_name=payload.institution_name.strip(),
        department=payload.department.strip(),
        designation=payload.designation.strip(),
        contact_number=payload.contact_number.strip(),
        approval_status="approved",
        approved_by_user_id=actor.id,
        approved_at=now,
    )
    db.add(profile)
    db.flush()

    record_audit_log(
        db,
        actor=actor,
        action="tpo.invited",
        resource_type="tpo_profile",
        resource_id=str(profile.id),
        changes={
            "official_email": normalized_email,
            "institution_name": profile.institution_name,
            "approval_status": "approved",
        },
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(profile)
    profile.user = user
    return _to_admin_tpo_item(profile)


def update_tpo_approval(
    db: Session,
    actor: User,
    tpo_id: uuid.UUID,
    payload: AdminTPOApprovalUpdate,
    *,
    client_ip: str | None = None,
) -> AdminTPOItem:
    """Approve, reject, or suspend an institutional TPO profile."""
    profile = db.scalar(
        select(TPOProfile).options(joinedload(TPOProfile.user)).where(TPOProfile.id == tpo_id)
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="TPO profile not found"
        )

    previous_status = profile.approval_status
    profile.approval_status = payload.approval_status
    if payload.approval_status == "approved":
        profile.approved_by_user_id = actor.id
        profile.approved_at = datetime.now(UTC)
        profile.rejection_reason = None
    else:
        reason = payload.rejection_reason.strip() if payload.rejection_reason else None
        profile.rejection_reason = reason

    record_audit_log(
        db,
        actor=actor,
        action="tpo.approval_updated",
        resource_type="tpo_profile",
        resource_id=str(profile.id),
        changes={
            "previous_status": previous_status,
            "approval_status": payload.approval_status,
            "rejection_reason": profile.rejection_reason,
        },
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(profile)
    return _to_admin_tpo_item(profile)


def _to_admin_tpo_opp(job: Job) -> AdminTPOOpportunityItem:
    return AdminTPOOpportunityItem(
        id=job.id,
        tpo_profile_id=job.tpo_profile_id or uuid.UUID(int=0),
        institution_name=job.tpo_profile.institution_name if job.tpo_profile else "Unknown",
        officer_email=job.tpo_profile.official_email if job.tpo_profile else "unknown",
        title=job.title,
        company=job.company,
        opportunity_type=job.opportunity_type,  # type: ignore[arg-type]
        opportunity_status=job.opportunity_status,  # type: ignore[arg-type]
        location=job.location,
        deadline_at=job.expires_at,
        created_at=job.created_at,
    )


def list_admin_tpo_opportunities(
    db: Session, *, opportunity_status: str | None = None
) -> list[AdminTPOOpportunityItem]:
    stmt = (
        select(Job)
        .options(joinedload(Job.tpo_profile))
        .where(Job.tpo_profile_id.is_not(None))
        .order_by(Job.created_at.desc())
    )
    if opportunity_status and opportunity_status.strip():
        stmt = stmt.where(Job.opportunity_status == opportunity_status.strip())
    rows = list(db.scalars(stmt).all())
    return [_to_admin_tpo_opp(row) for row in rows]


def moderate_admin_tpo_opportunity(
    db: Session,
    actor: User,
    opportunity_id: uuid.UUID,
    payload: AdminTPOOpportunityModerate,
    *,
    client_ip: str | None = None,
) -> AdminTPOOpportunityItem:
    job = db.scalar(
        select(Job)
        .options(joinedload(Job.tpo_profile))
        .where(Job.id == opportunity_id, Job.tpo_profile_id.is_not(None))
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="TPO opportunity not found"
        )
    previous = job.opportunity_status
    job.opportunity_status = payload.opportunity_status
    job.is_active = payload.opportunity_status == "published"
    if payload.opportunity_status == "published" and job.published_at is None:
        job.published_at = datetime.now(UTC)

    record_audit_log(
        db,
        actor=actor,
        action="tpo_opportunity.moderated",
        resource_type="tpo_opportunity",
        resource_id=str(job.id),
        changes={
            "previous_status": previous,
            "opportunity_status": payload.opportunity_status,
            "reason": payload.reason,
        },
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(job)
    if payload.opportunity_status == "published":
        from app.services.notification_service import dispatch_tpo_opportunity_notifications

        dispatch_tpo_opportunity_notifications(db, job)
    return _to_admin_tpo_opp(job)


def delete_admin_tpo_opportunity(
    db: Session,
    actor: User,
    opportunity_id: uuid.UUID,
    *,
    client_ip: str | None = None,
) -> None:
    job = db.scalar(
        select(Job).where(Job.id == opportunity_id, Job.tpo_profile_id.is_not(None))
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="TPO opportunity not found"
        )
    record_audit_log(
        db,
        actor=actor,
        action="tpo_opportunity.admin_deleted",
        resource_type="tpo_opportunity",
        resource_id=str(job.id),
        changes={"title": job.title, "company": job.company},
        client_ip=client_ip,
    )
    db.delete(job)
    db.commit()
