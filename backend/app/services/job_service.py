import math
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.auth import User
from app.models.job import (
    CampusApplication,
    ExternalApplyClick,
    Job,
    JobAlert,
    JobApplication,
    JobView,
    SavedJob,
)
from app.models.profile import StudentProfile, StudentSkill
from app.schemas.job import (
    ApplicationCreateRequest,
    ApplicationStatus,
    ApplicationUpdateRequest,
    CampusApplicationStatus,
    ExternalApplyClickData,
    JobAlertCreateRequest,
    JobAlertRead,
    JobAlertUpdateRequest,
    JobApplicationRead,
    JobDetail,
    JobMatchBreakdown,
    JobSearchPage,
    JobSourceStatus,
    JobSummary,
)
from app.services.campus_placement_service import get_public_rounds_for_job
from app.services.eligibility_service import evaluate_student_eligibility
from app.services.job_sync_service import ensure_default_job_sources
from app.services.realtime_hub import publish_realtime_event
from app.services.tpo_opportunity_service import expire_overdue_tpo_opportunities

_PROFICIENCY_WEIGHT: dict[str, float] = {
    "beginner": 0.55,
    "intermediate": 0.85,
    "advanced": 1.0,
}

_EARLY_CAREER_TIERS = {"class_10", "class_12", "diploma", "undergraduate", "graduate_fresher"}


def _get_student_context(
    db: Session, user: User
) -> tuple[dict[str, str], str | None, str, str | None]:
    """Return (skill_name_lower -> proficiency, location, education_level, preferred_work_mode)."""
    profile = db.scalar(
        select(StudentProfile)
        .options(joinedload(StudentProfile.skills).joinedload(StudentSkill.skill))
        .where(StudentProfile.user_id == user.id)
    )
    if profile is None:
        return {}, None, "undergraduate", None

    skill_map: dict[str, str] = {}
    for entry in profile.skills:
        if entry.skill and entry.skill.name:
            skill_map[entry.skill.name.strip().lower()] = entry.proficiency

    prefs = profile.career_preferences if isinstance(profile.career_preferences, dict) else {}
    preferred_mode = (
        str(prefs.get("work_mode") or prefs.get("preferred_work_mode") or "").strip().lower()
        or None
    )
    return skill_map, profile.location, profile.education_level, preferred_mode


def _compute_job_match(
    job: Job,
    student_skills: dict[str, str],
    student_location: str | None,
    education_level: str,
    preferred_mode: str | None,
) -> JobMatchBreakdown:
    """Compute transparent deterministic compatibility score between student and job."""
    job_skills = [str(s).strip() for s in (job.required_skills or []) if str(s).strip()]
    matched: list[str] = []
    missing: list[str] = []
    weighted_sum = 0.0

    for req in job_skills:
        prof = student_skills.get(req.lower())
        if prof:
            matched.append(req)
            weighted_sum += _PROFICIENCY_WEIGHT.get(prof, 0.7)
        else:
            missing.append(req)

    if job_skills:
        skill_component = (weighted_sum / len(job_skills)) * 75.0
    elif student_skills:
        skill_component = 48.0
    else:
        skill_component = 35.0

    # Experience / education fit (up to 15 pts)
    exp_component = 10.0
    reasons: list[str] = []
    if education_level in _EARLY_CAREER_TIERS and job.experience_level in {
        "internship",
        "fresher",
        "entry",
    }:
        exp_component = 15.0
        reasons.append(f"Suitable for early-career / {job.experience_level} candidates")
    elif job.experience_level == "senior" and education_level in _EARLY_CAREER_TIERS:
        exp_component = 4.0
        reasons.append("Role requests senior experience beyond typical student baseline")
    else:
        exp_component = 11.0

    # Work mode / location fit (up to 10 pts)
    mode_component = 7.0
    if preferred_mode and preferred_mode == job.remote_type:
        mode_component = 10.0
        reasons.append(f"Matches your preferred {job.remote_type} work mode")
    elif job.remote_type == "remote":
        mode_component = 9.0
        reasons.append("Remote-friendly opportunity accessible from anywhere")
    elif student_location and student_location.lower() in job.location.lower():
        mode_component = 10.0
        reasons.append(f"Located near {student_location}")

    if matched:
        reasons.insert(0, f"Matches {len(matched)} required skill(s): {', '.join(matched[:4])}")
    elif missing:
        reasons.insert(0, f"Skill gap preview: learn {', '.join(missing[:3])} to qualify faster")
    else:
        reasons.insert(0, "General entry compatibility based on available job metadata")

    total = max(5, min(100, round(skill_component + exp_component + mode_component)))
    return JobMatchBreakdown(
        match_score=total,
        matched_skills=matched,
        missing_skills=missing,
        match_reasons=reasons,
    )


def _to_job_summary(
    job: Job,
    breakdown: JobMatchBreakdown,
    is_saved: bool,
    app_status: ApplicationStatus | None,
    *,
    is_eligible: bool | None = None,
    eligibility_reasons: list[str] | None = None,
    external_clicked_at: datetime | None = None,
    campus_application_status: CampusApplicationStatus | None = None,
    campus_application_id: uuid.UUID | None = None,
) -> JobSummary:
    is_tpo = job.tpo_profile_id is not None
    institution = job.tpo_profile.institution_name if (is_tpo and job.tpo_profile) else None
    attribution = (
        f"Posted by TPO · {institution}"
        if is_tpo and institution
        else ("Posted by TPO" if is_tpo else job.source.attribution_text)
    )
    return JobSummary(
        id=job.id,
        source_provider=job.source.provider_key,
        source_name="Posted by TPO" if is_tpo else job.source.display_name,
        attribution_text=attribution,
        title=job.title,
        company=job.company,
        location=job.location,
        country=job.country,
        remote_type=job.remote_type,
        employment_type=job.employment_type,
        experience_level=job.experience_level,
        required_skills=list(job.required_skills or []),
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        compensation_label=job.compensation_label,
        posted_at=job.published_at or job.posted_at,
        deadline_at=job.expires_at,
        last_verified_at=job.last_verified_at,
        apply_url=job.apply_url,
        accept_portal_applications=bool(job.accept_portal_applications),
        is_tpo_posted=is_tpo,
        posted_by_institution=institution,
        opportunity_type=job.opportunity_type if is_tpo else None,
        eligibility_criteria=dict(job.eligibility_criteria or {}),
        is_eligible=is_eligible,
        eligibility_reasons=eligibility_reasons or [],
        match_score=breakdown.match_score,
        matched_skills=breakdown.matched_skills,
        is_saved=is_saved,
        application_status=app_status,
        campus_application_status=campus_application_status,
        campus_application_id=campus_application_id,
        external_clicked_at=external_clicked_at,
    )


def _student_campus_apps_map(
    db: Session, user: User
) -> dict[uuid.UUID, tuple[uuid.UUID, CampusApplicationStatus]]:
    rows = list(
        db.scalars(
            select(CampusApplication).where(
                CampusApplication.user_id == user.id,
                CampusApplication.status != "withdrawn",
            )
        ).all()
    )
    return {row.job_id: (row.id, row.status) for row in rows}  # type: ignore[misc]


def _student_saved_and_apps(
    db: Session, user: User
) -> tuple[set[uuid.UUID], dict[uuid.UUID, ApplicationStatus], dict[uuid.UUID, datetime]]:
    saved_ids = set(db.scalars(select(SavedJob.job_id).where(SavedJob.user_id == user.id)).all())
    app_rows = list(
        db.scalars(select(JobApplication).where(JobApplication.user_id == user.id)).all()
    )
    app_map: dict[uuid.UUID, ApplicationStatus] = {
        row.job_id: row.status  # type: ignore[misc]
        for row in app_rows
    }
    click_rows = list(
        db.scalars(
            select(ExternalApplyClick)
            .where(ExternalApplyClick.user_id == user.id)
            .order_by(ExternalApplyClick.clicked_at.asc())
        ).all()
    )
    click_map: dict[uuid.UUID, datetime] = {row.job_id: row.clicked_at for row in click_rows}
    return saved_ids, app_map, click_map


def search_jobs(
    db: Session,
    user: User,
    *,
    q: str | None = None,
    location: str | None = None,
    remote_type: str | None = None,
    employment_type: str | None = None,
    experience_level: str | None = None,
    skills: list[str] | None = None,
    salary_min: float | None = None,
    source_scope: str = "all",
    opportunity_type: str | None = None,
    eligible_only: bool = False,
    sort: str = "recent",
    page: int = 1,
    page_size: int = 12,
) -> JobSearchPage:
    """Query PostgreSQL cached jobs and published TPO opportunities cleanly."""
    expire_overdue_tpo_opportunities(db)
    sources = ensure_default_job_sources(db)
    jobs = list(
        db.scalars(
            select(Job)
            .options(joinedload(Job.source), joinedload(Job.tpo_profile))
            .where(Job.is_active.is_(True), Job.opportunity_status == "published")
        ).all()
    )

    student_profile = db.scalar(
        select(StudentProfile).where(StudentProfile.user_id == user.id)
    )
    student_skills, student_loc, edu_level, pref_mode = _get_student_context(db, user)
    saved_ids, app_map, click_map = _student_saved_and_apps(db, user)
    campus_map = _student_campus_apps_map(db, user)

    q_lower = q.strip().lower() if q and q.strip() else None
    loc_lower = location.strip().lower() if location and location.strip() else None
    skill_filters = [s.strip().lower() for s in (skills or []) if s.strip()]

    scored: list[tuple[Job, JobMatchBreakdown, bool | None, list[str]]] = []
    for job in jobs:
        if source_scope == "tpo" and job.tpo_profile_id is None:
            continue
        if source_scope == "external" and job.tpo_profile_id is not None:
            continue
        if opportunity_type and job.opportunity_type != opportunity_type:
            continue
        if remote_type and job.remote_type != remote_type:
            continue
        if employment_type and job.employment_type != employment_type:
            continue
        if experience_level and job.experience_level != experience_level:
            continue
        if loc_lower and loc_lower not in job.location.lower():
            continue
        if salary_min is not None:
            ceiling = job.salary_max if job.salary_max is not None else job.salary_min
            if ceiling is None or ceiling < salary_min:
                continue
        if q_lower:
            institution_text = (
                job.tpo_profile.institution_name
                if (job.tpo_profile_id and job.tpo_profile)
                else ""
            )
            haystack = (
                f"{job.title} {job.company} {job.location} {institution_text} "
                f"{' '.join(job.required_skills or [])} {job.description_sanitized[:600]}"
            ).lower()
            if q_lower not in haystack:
                continue
        if skill_filters:
            job_skill_set = {
                str(sk).lower()
                for sk in [*(job.required_skills or []), *(job.preferred_skills or [])]
            }
            if not any(
                any(flt in jsk for jsk in job_skill_set)
                for flt in skill_filters
            ):
                continue

        is_eligible, elig_reasons = evaluate_student_eligibility(job, student_profile)
        if eligible_only and is_eligible is False:
            continue

        breakdown = _compute_job_match(job, student_skills, student_loc, edu_level, pref_mode)
        scored.append((job, breakdown, is_eligible, elig_reasons))

    def _ts(dt: datetime | None) -> float:
        if dt is None:
            return 0.0
        return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).timestamp()

    if sort == "match":
        scored.sort(
            key=lambda item: (item[1].match_score, _ts(item[0].published_at or item[0].posted_at)),
            reverse=True,
        )
    elif sort == "salary":
        scored.sort(
            key=lambda item: (
                item[0].salary_max or item[0].salary_min or -1.0,
                item[1].match_score,
            ),
            reverse=True,
        )
    elif sort == "deadline":
        scored.sort(
            key=lambda item: (
                item[0].expires_at is None,
                _ts(item[0].expires_at) if item[0].expires_at is not None else float("inf"),
                -item[1].match_score,
            )
        )
    else:
        scored.sort(
            key=lambda item: (
                _ts(item[0].published_at or item[0].posted_at or item[0].last_verified_at),
                item[1].match_score,
            ),
            reverse=True,
        )

    total = len(scored)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)
    start = (safe_page - 1) * page_size
    slice_items = scored[start : start + page_size]

    summaries = [
        _to_job_summary(
            job,
            bd,
            job.id in saved_ids,
            app_map.get(job.id),
            is_eligible=is_elig,
            eligibility_reasons=elig_reasons,
            external_clicked_at=click_map.get(job.id),
            campus_application_status=(
                campus_map[job.id][1] if job.id in campus_map else None
            ),
            campus_application_id=(
                campus_map[job.id][0] if job.id in campus_map else None
            ),
        )
        for job, bd, is_elig, elig_reasons in slice_items
    ]
    source_statuses = [
        JobSourceStatus(
            provider_key=src.provider_key,
            display_name=src.display_name,
            is_enabled=src.is_enabled,
            health_status=src.health_status,
            last_sync_at=src.last_sync_at,
            attribution_text=src.attribution_text,
        )
        for src in sources
    ]

    return JobSearchPage(
        items=summaries,
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        sources=source_statuses,
    )


def get_job_detail(db: Session, user: User, job_id: uuid.UUID) -> JobDetail:
    """Fetch a single job detail, record view telemetry, and return match explanation."""
    expire_overdue_tpo_opportunities(db)
    job = db.scalar(
        select(Job)
        .options(joinedload(Job.source), joinedload(Job.tpo_profile))
        .where(
            Job.id == job_id,
            Job.is_active.is_(True),
            Job.opportunity_status == "published",
        )
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job listing not found")

    db.add(JobView(user_id=user.id, job_id=job.id))
    db.commit()

    student_profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    student_skills, student_loc, edu_level, pref_mode = _get_student_context(db, user)
    saved_ids, app_map, click_map = _student_saved_and_apps(db, user)
    is_eligible, elig_reasons = evaluate_student_eligibility(job, student_profile)
    breakdown = _compute_job_match(job, student_skills, student_loc, edu_level, pref_mode)
    campus_entry = _student_campus_apps_map(db, user).get(job.id)
    rounds = get_public_rounds_for_job(db, job.id) if job.tpo_profile_id else []
    summary = _to_job_summary(
        job,
        breakdown,
        job.id in saved_ids,
        app_map.get(job.id),
        is_eligible=is_eligible,
        eligibility_reasons=elig_reasons,
        external_clicked_at=click_map.get(job.id),
        campus_application_status=campus_entry[1] if campus_entry else None,
        campus_application_id=campus_entry[0] if campus_entry else None,
    )

    return JobDetail(
        **summary.model_dump(),
        description_sanitized=job.description_sanitized,
        responsibilities=job.responsibilities,
        preferred_skills=list(job.preferred_skills or []),
        company_logo_url=job.company_logo_url,
        contact_info=job.contact_info,
        additional_instructions=job.additional_instructions,
        expires_at=job.expires_at,
        match_breakdown=breakdown,
        placement_rounds=rounds,
    )


def record_external_apply_click(
    db: Session, user: User, job_id: uuid.UUID
) -> ExternalApplyClickData:
    """Track external apply link click separately from confirmed applications."""
    expire_overdue_tpo_opportunities(db)
    job = db.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.is_active.is_(True),
            Job.opportunity_status == "published",
        )
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job listing not found")

    click = ExternalApplyClick(user_id=user.id, job_id=job.id)
    db.add(click)
    job.external_apply_clicks = (job.external_apply_clicks or 0) + 1
    db.commit()
    db.refresh(click)
    return ExternalApplyClickData(
        job_id=job.id,
        clicked_at=click.clicked_at,
        external_apply_clicks=job.external_apply_clicks,
        apply_url=job.apply_url,
    )


def save_job(db: Session, user: User, job_id: uuid.UUID) -> bool:
    """Idempotently bookmark a job listing for the authenticated student."""
    expire_overdue_tpo_opportunities(db)
    job = db.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.is_active.is_(True),
            Job.opportunity_status == "published",
        )
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job listing not found")

    existing = db.scalar(
        select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id)
    )
    if existing is None:
        db.add(SavedJob(user_id=user.id, job_id=job_id))
        db.commit()
    return True


def unsave_job(db: Session, user: User, job_id: uuid.UUID) -> bool:
    """Remove a saved job bookmark owned by the authenticated student."""
    existing = db.scalar(
        select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id)
    )
    if existing is not None:
        db.delete(existing)
        db.commit()
    return False


def list_saved_jobs(db: Session, user: User) -> list[JobSummary]:
    """List saved jobs belonging strictly to the authenticated student."""
    rows = list(
        db.scalars(
            select(SavedJob)
            .options(joinedload(SavedJob.job).joinedload(Job.source))
            .options(joinedload(SavedJob.job).joinedload(Job.tpo_profile))
            .where(SavedJob.user_id == user.id)
            .order_by(SavedJob.created_at.desc())
        ).all()
    )
    student_profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    student_skills, student_loc, edu_level, pref_mode = _get_student_context(db, user)
    _, app_map, click_map = _student_saved_and_apps(db, user)
    campus_map = _student_campus_apps_map(db, user)

    results: list[JobSummary] = []
    for row in rows:
        if row.job is None:
            continue
        is_eligible, elig_reasons = evaluate_student_eligibility(row.job, student_profile)
        bd = _compute_job_match(row.job, student_skills, student_loc, edu_level, pref_mode)
        results.append(
            _to_job_summary(
                row.job,
                bd,
                True,
                app_map.get(row.job.id),
                is_eligible=is_eligible,
                eligibility_reasons=elig_reasons,
                external_clicked_at=click_map.get(row.job.id),
                campus_application_status=(
                    campus_map[row.job.id][1] if row.job.id in campus_map else None
                ),
                campus_application_id=(
                    campus_map[row.job.id][0] if row.job.id in campus_map else None
                ),
            )
        )
    return results


def _serialize_application(app: JobApplication) -> JobApplicationRead:
    is_tpo = app.job.tpo_profile_id is not None
    institution = app.job.tpo_profile.institution_name if (is_tpo and app.job.tpo_profile) else None
    attribution = (
        f"Posted by TPO · {institution}"
        if is_tpo and institution
        else ("Posted by TPO" if is_tpo else app.job.source.attribution_text)
    )
    return JobApplicationRead(
        id=app.id,
        job_id=app.job_id,
        job_title=app.job.title,
        company=app.job.company,
        location=app.job.location,
        remote_type=app.job.remote_type,
        apply_url=app.job.apply_url,
        source_name="Posted by TPO" if is_tpo else app.job.source.display_name,
        attribution_text=attribution,
        status=app.status,  # type: ignore[arg-type]
        applied_at=app.applied_at,
        notes=app.notes,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


def upsert_application(
    db: Session, user: User, payload: ApplicationCreateRequest
) -> JobApplicationRead:
    """Create or update a self-reported application status entry."""
    job = db.scalar(
        select(Job)
        .options(joinedload(Job.source))
        .where(
            Job.id == payload.job_id,
            Job.is_active.is_(True),
            Job.opportunity_status == "published",
        )
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job listing not found")

    app = db.scalar(
        select(JobApplication)
        .options(joinedload(JobApplication.job).joinedload(Job.source))
        .where(JobApplication.user_id == user.id, JobApplication.job_id == payload.job_id)
    )
    default_applied_at = (
        payload.applied_at
        if payload.applied_at is not None
        else (datetime.now(UTC) if payload.status == "applied" else None)
    )

    if app is None:
        app = JobApplication(
            user_id=user.id,
            job_id=payload.job_id,
            status=payload.status,
            applied_at=default_applied_at,
            notes=payload.notes.strip() if payload.notes else None,
        )
        db.add(app)
    else:
        app.status = payload.status
        if payload.applied_at is not None:
            app.applied_at = payload.applied_at
        elif payload.status == "applied" and app.applied_at is None:
            app.applied_at = datetime.now(UTC)
        if payload.notes is not None:
            app.notes = payload.notes.strip() or None

    db.commit()
    app = db.scalar(
        select(JobApplication)
        .options(joinedload(JobApplication.job).joinedload(Job.source))
        .where(JobApplication.id == app.id)
    )
    assert app is not None

    publish_realtime_event(
        {
            "type": "application_updated",
            "user_id": str(user.id),
            "application_id": str(app.id),
            "job_id": str(app.job_id),
            "status": app.status,
            "title": f"Application updated: {app.job.title}",
            "description": f"{app.job.company} · Status set to {app.status}.",
            "href": "/jobs?tab=applications",
            "timestamp": datetime.now(UTC).isoformat(),
        }
    )
    return _serialize_application(app)


def list_my_applications(db: Session, user: User) -> list[JobApplicationRead]:
    """List applications owned by the authenticated student."""
    rows = list(
        db.scalars(
            select(JobApplication)
            .options(joinedload(JobApplication.job).joinedload(Job.source))
            .where(JobApplication.user_id == user.id)
            .order_by(JobApplication.updated_at.desc())
        ).all()
    )
    return [_serialize_application(row) for row in rows if row.job is not None]


def update_application(
    db: Session, user: User, application_id: uuid.UUID, payload: ApplicationUpdateRequest
) -> JobApplicationRead:
    """Update an owned application status, date, or notes."""
    app = db.scalar(
        select(JobApplication)
        .options(joinedload(JobApplication.job).joinedload(Job.source))
        .where(JobApplication.id == application_id)
    )
    if app is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tracked application not found"
        )
    if app.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this application",
        )

    if payload.status is not None:
        app.status = payload.status
        if payload.status == "applied" and app.applied_at is None and payload.applied_at is None:
            app.applied_at = datetime.now(UTC)
    if payload.applied_at is not None:
        app.applied_at = payload.applied_at
    if payload.notes is not None:
        app.notes = payload.notes.strip() or None

    db.commit()
    db.refresh(app)

    publish_realtime_event(
        {
            "type": "application_updated",
            "user_id": str(user.id),
            "application_id": str(app.id),
            "job_id": str(app.job_id),
            "status": app.status,
            "title": f"Application updated: {app.job.title}",
            "description": f"{app.job.company} · Status set to {app.status}.",
            "href": "/jobs?tab=applications",
            "timestamp": datetime.now(UTC).isoformat(),
        }
    )
    return _serialize_application(app)


def list_job_alerts(db: Session, user: User) -> list[JobAlertRead]:
    """List saved job alerts owned by the authenticated student."""
    rows = list(
        db.scalars(
            select(JobAlert)
            .where(JobAlert.user_id == user.id)
            .order_by(JobAlert.created_at.desc())
        ).all()
    )
    return [JobAlertRead.model_validate(row, from_attributes=True) for row in rows]


def create_job_alert(
    db: Session, user: User, payload: JobAlertCreateRequest
) -> JobAlertRead:
    """Create a saved job search alert for the authenticated student."""
    alert = JobAlert(
        user_id=user.id,
        keywords=payload.keywords.strip(),
        location=payload.location.strip() if payload.location else None,
        remote_type=payload.remote_type,
        frequency=payload.frequency,
        is_active=True,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return JobAlertRead.model_validate(alert, from_attributes=True)


def update_job_alert(
    db: Session, user: User, alert_id: uuid.UUID, payload: JobAlertUpdateRequest
) -> JobAlertRead:
    """Toggle active status or frequency of an owned job alert."""
    alert = db.get(JobAlert, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job alert not found")
    if alert.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this job alert",
        )
    if payload.is_active is not None:
        alert.is_active = payload.is_active
    if payload.frequency is not None:
        alert.frequency = payload.frequency
    db.commit()
    db.refresh(alert)
    return JobAlertRead.model_validate(alert, from_attributes=True)


def delete_job_alert(db: Session, user: User, alert_id: uuid.UUID) -> None:
    """Delete an owned job alert."""
    alert = db.get(JobAlert, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job alert not found")
    if alert.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this job alert",
        )
    db.delete(alert)
    db.commit()
