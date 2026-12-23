import csv
import io
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import get_settings
from app.models.ai import ResumeAnalysis
from app.models.auth import User
from app.models.job import CampusApplication, Job
from app.models.notification import NotificationPreference, StudentNotification
from app.models.profile import StudentProfile, StudentSkill
from app.models.tpo import PlacementRound, TPOProfile
from app.schemas.job import CampusApplicationRead, CampusApplyRequest, PublicPlacementRound
from app.schemas.tpo import (
    PlacementRoundCreate,
    PlacementRoundItem,
    PlacementRoundUpdate,
    TPOAnnouncementRequest,
    TPOAnnouncementResult,
    TPOApplicantBulkStatusRequest,
    TPOApplicantItem,
    TPOApplicantStatusUpdate,
)
from app.services.admin_service import record_audit_log
from app.services.eligibility_service import evaluate_student_eligibility
from app.services.email_service import send_transactional_email
from app.services.realtime_hub import publish_realtime_event
from app.services.tpo_opportunity_service import (
    _get_owned_opportunity,
    expire_overdue_tpo_opportunities,
)
from app.services.xlsx_builder import build_xlsx_bytes

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe_csv_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in _CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _extract_academic_metrics(profile: StudentProfile | None) -> tuple[float | None, int | None]:
    if profile is None or not isinstance(profile.career_preferences, dict):
        return None, None
    prefs = profile.career_preferences
    raw_cgpa = prefs.get("cgpa")
    raw_backlogs = prefs.get("active_backlogs")
    cgpa: float | None = None
    backlogs: int | None = None
    if raw_cgpa is not None and raw_cgpa != "":
        try:
            cgpa = float(raw_cgpa)
        except (TypeError, ValueError):
            cgpa = None
    if raw_backlogs is not None and raw_backlogs != "":
        try:
            backlogs = int(raw_backlogs)
        except (TypeError, ValueError):
            backlogs = None
    return cgpa, backlogs


def _clean_phone(value: Any) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).strip().split())
    return cleaned[:32] if cleaned else None


def _extract_contact_phone(profile: StudentProfile | None) -> str | None:
    if profile is None or not isinstance(profile.career_preferences, dict):
        return None
    return _clean_phone(profile.career_preferences.get("contact_phone"))


def _latest_resume_phones_by_user(
    db: Session,
    user_ids: list[uuid.UUID],
) -> dict[uuid.UUID, str]:
    if not user_ids:
        return {}
    rows = db.scalars(
        select(ResumeAnalysis)
        .where(ResumeAnalysis.user_id.in_(user_ids))
        .order_by(ResumeAnalysis.created_at.desc())
    ).all()
    phones: dict[uuid.UUID, str] = {}
    for row in rows:
        if row.user_id in phones:
            continue
        payload = row.autofill_data
        if isinstance(payload, dict):
            phone = _clean_phone(payload.get("phone"))
            if phone:
                phones[row.user_id] = phone
    return phones


def _build_profile_snapshot(
    user: User,
    profile: StudentProfile | None,
    *,
    contact_phone: str | None = None,
) -> dict[str, Any]:
    cgpa, backlogs = _extract_academic_metrics(profile)
    resolved_phone = _clean_phone(contact_phone) or _extract_contact_phone(profile)
    skills: list[dict[str, Any]] = []
    if profile is not None:
        for entry in profile.skills:
            if entry.skill and entry.skill.name:
                skills.append(
                    {
                        "name": entry.skill.name,
                        "proficiency": entry.proficiency,
                        "is_verified": bool(entry.is_verified),
                    }
                )
    return {
        "full_name": profile.full_name if profile else user.email.split("@")[0],
        "email": user.email,
        "contact_phone": resolved_phone,
        "institution": profile.institution if profile else None,
        "branch": profile.branch if profile else None,
        "graduation_year": profile.graduation_year if profile else None,
        "education_level": profile.education_level if profile else None,
        "location": profile.location if profile else None,
        "cgpa": cgpa,
        "active_backlogs": backlogs,
        "portfolio_slug": profile.portfolio_slug if profile else None,
        "skills": skills,
        "verified_skills_count": sum(1 for item in skills if item["is_verified"]),
    }


def _to_campus_app_read(app: CampusApplication) -> CampusApplicationRead:
    job = app.job
    inst = (
        job.tpo_profile.institution_name
        if (job and job.tpo_profile)
        else "Campus Placement Cell"
    )
    return CampusApplicationRead(
        id=app.id,
        job_id=app.job_id,
        job_title=job.title if job else "Placement Opportunity",
        company=job.company if job else "Campus Employer",
        location=job.location if job else "On Campus",
        institution_name=inst,
        opportunity_type=job.opportunity_type if job else "placement_drive",
        status=app.status,  # type: ignore[arg-type]
        cover_note=app.cover_note,
        resume_analysis_id=app.resume_analysis_id,
        profile_snapshot=dict(app.profile_snapshot or {}),
        tpo_notes=app.tpo_notes,
        applied_at=app.applied_at,
        updated_at=app.updated_at,
    )


def submit_campus_application(
    db: Session,
    user: User,
    job_id: uuid.UUID,
    payload: CampusApplyRequest,
) -> CampusApplicationRead:
    """Allow a verified student to submit an in-portal campus application with profile snapshot."""
    expire_overdue_tpo_opportunities(db)
    job = db.scalar(
        select(Job)
        .options(joinedload(Job.tpo_profile))
        .where(
            Job.id == job_id,
            Job.tpo_profile_id.is_not(None),
            Job.is_active.is_(True),
            Job.opportunity_status == "published",
        )
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published campus opportunity not found",
        )
    if not job.accept_portal_applications:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This opportunity accepts applications via its external link only",
        )
    if job.expires_at is not None and _ensure_utc(job.expires_at) <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Application deadline has already passed",
        )

    profile = db.scalar(
        select(StudentProfile)
        .options(selectinload(StudentProfile.skills).selectinload(StudentSkill.skill))
        .where(StudentProfile.user_id == user.id)
    )
    is_eligible, reasons = evaluate_student_eligibility(job, profile)
    if is_eligible is False:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"You do not meet the eligibility criteria: {'; '.join(reasons)}",
        )

    if payload.resume_analysis_id is not None:
        analysis = db.scalar(
            select(ResumeAnalysis).where(
                ResumeAnalysis.id == payload.resume_analysis_id,
                ResumeAnalysis.user_id == user.id,
            )
        )
        if analysis is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attached resume analysis not found",
            )

    existing = db.scalar(
        select(CampusApplication)
        .options(joinedload(CampusApplication.job).joinedload(Job.tpo_profile))
        .where(CampusApplication.user_id == user.id, CampusApplication.job_id == job.id)
    )
    if existing is not None and existing.status != "withdrawn":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already applied to this campus opportunity",
        )

    resolved_phone = (
        _clean_phone(payload.contact_phone)
        or _extract_contact_phone(profile)
        or _latest_resume_phones_by_user(db, [user.id]).get(user.id)
    )
    if profile is not None and resolved_phone and (
        _clean_phone(payload.contact_phone) or not _extract_contact_phone(profile)
    ):
        prefs = dict(profile.career_preferences or {})
        prefs["contact_phone"] = resolved_phone
        profile.career_preferences = prefs

    snapshot = _build_profile_snapshot(user, profile, contact_phone=resolved_phone)
    clean_note = payload.cover_note.strip() if payload.cover_note else None
    now = datetime.now(UTC)
    if existing is not None:
        existing.status = "applied"
        existing.cover_note = clean_note
        existing.resume_analysis_id = payload.resume_analysis_id
        existing.profile_snapshot = snapshot
        existing.applied_at = now
        app_row = existing
    else:
        app_row = CampusApplication(
            user_id=user.id,
            job_id=job.id,
            resume_analysis_id=payload.resume_analysis_id,
            cover_note=clean_note,
            profile_snapshot=snapshot,
            status="applied",
            applied_at=now,
        )
        db.add(app_row)

    db.commit()
    reloaded = db.scalar(
        select(CampusApplication)
        .options(joinedload(CampusApplication.job).joinedload(Job.tpo_profile))
        .where(CampusApplication.id == app_row.id)
    )
    assert reloaded is not None
    return _to_campus_app_read(reloaded)


def get_my_campus_application(
    db: Session, user: User, job_id: uuid.UUID
) -> CampusApplicationRead | None:
    row = db.scalar(
        select(CampusApplication)
        .options(joinedload(CampusApplication.job).joinedload(Job.tpo_profile))
        .where(CampusApplication.user_id == user.id, CampusApplication.job_id == job_id)
    )
    if row is None:
        return None
    return _to_campus_app_read(row)


def list_my_campus_applications(db: Session, user: User) -> list[CampusApplicationRead]:
    rows = list(
        db.scalars(
            select(CampusApplication)
            .options(joinedload(CampusApplication.job).joinedload(Job.tpo_profile))
            .where(CampusApplication.user_id == user.id)
            .order_by(CampusApplication.updated_at.desc())
        ).all()
    )
    return [_to_campus_app_read(r) for r in rows]


def withdraw_campus_application(
    db: Session, user: User, job_id: uuid.UUID
) -> CampusApplicationRead:
    app_row = db.scalar(
        select(CampusApplication)
        .options(joinedload(CampusApplication.job).joinedload(Job.tpo_profile))
        .where(CampusApplication.user_id == user.id, CampusApplication.job_id == job_id)
    )
    if app_row is None or app_row.status == "withdrawn":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active campus application not found",
        )
    if (
        app_row.job is not None
        and app_row.job.expires_at is not None
        and _ensure_utc(app_row.job.expires_at) <= datetime.now(UTC)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot withdraw after the opportunity deadline has passed",
        )
    app_row.status = "withdrawn"
    db.commit()
    db.refresh(app_row)
    return _to_campus_app_read(app_row)


def _to_tpo_applicant_item(
    app: CampusApplication,
    profile: StudentProfile | None,
    *,
    resume_phone_fallback: str | None = None,
) -> TPOApplicantItem:
    snap = dict(app.profile_snapshot or {})
    snap_skills = snap.get("skills") or []
    skill_names: list[str] = []
    verified_count = 0

    if profile is not None:
        cgpa, backlogs = _extract_academic_metrics(profile)
        for entry in profile.skills:
            if entry.skill and entry.skill.name:
                skill_names.append(entry.skill.name)
                if entry.is_verified:
                    verified_count += 1
        full_name = profile.full_name
        institution = profile.institution
        branch = profile.branch
        grad_year = profile.graduation_year
        edu_level: str | None = profile.education_level
        portfolio_slug: str | None = profile.portfolio_slug
    else:
        cgpa = snap.get("cgpa")
        backlogs = snap.get("active_backlogs")
        full_name = str(snap.get("full_name") or app.user.email.split("@")[0])
        institution = snap.get("institution")
        branch = snap.get("branch")
        grad_year = snap.get("graduation_year")
        raw_edu = snap.get("education_level")
        edu_level = str(raw_edu) if raw_edu else None
        raw_slug = snap.get("portfolio_slug")
        portfolio_slug = str(raw_slug) if raw_slug else None
        for item in snap_skills:
            if isinstance(item, dict) and item.get("name"):
                skill_names.append(str(item["name"]))
                if item.get("is_verified"):
                    verified_count += 1

    contact_phone = (
        _extract_contact_phone(profile)
        or _clean_phone(snap.get("contact_phone"))
        or _clean_phone(resume_phone_fallback)
    )

    return TPOApplicantItem(
        id=app.id,
        job_id=app.job_id,
        user_id=app.user_id,
        full_name=full_name,
        email=app.user.email,
        contact_phone=contact_phone,
        institution=institution,
        branch=branch,
        graduation_year=grad_year,
        education_level=edu_level,
        cgpa=cgpa,
        active_backlogs=backlogs,
        portfolio_slug=portfolio_slug,
        skills=skill_names,
        verified_skills_count=verified_count,
        cover_note=app.cover_note,
        resume_analysis_id=app.resume_analysis_id,
        status=app.status,  # type: ignore[arg-type]
        tpo_notes=app.tpo_notes,
        applied_at=app.applied_at,
        updated_at=app.updated_at,
    )


def list_tpo_applicants(
    db: Session,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    *,
    status_filter: str | None = None,
    branch: str | None = None,
    min_cgpa: float | None = None,
    skill: str | None = None,
    q: str | None = None,
    sort_by: str = "applied_at",
) -> list[TPOApplicantItem]:
    """List and filter campus applicants for an opportunity owned by the signed-in TPO."""
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    apps = list(
        db.scalars(
            select(CampusApplication)
            .options(joinedload(CampusApplication.user))
            .where(CampusApplication.job_id == job.id)
            .order_by(CampusApplication.applied_at.desc())
        ).all()
    )
    if not apps:
        return []

    user_ids = [a.user_id for a in apps]
    profiles = list(
        db.scalars(
            select(StudentProfile)
            .options(selectinload(StudentProfile.skills).selectinload(StudentSkill.skill))
            .where(StudentProfile.user_id.in_(user_ids))
        ).all()
    )
    profile_by_uid = {p.user_id: p for p in profiles}
    resume_phone_by_uid = _latest_resume_phones_by_user(db, user_ids)

    items: list[TPOApplicantItem] = []
    status_needle = (
        status_filter.strip().lower() if status_filter and status_filter.strip() else None
    )
    branch_needle = branch.strip().lower() if branch and branch.strip() else None
    skill_needle = skill.strip().lower() if skill and skill.strip() else None
    q_needle = q.strip().lower() if q and q.strip() else None

    for app in apps:
        item = _to_tpo_applicant_item(
            app,
            profile_by_uid.get(app.user_id),
            resume_phone_fallback=resume_phone_by_uid.get(app.user_id),
        )
        if status_needle and item.status.lower() != status_needle:
            continue
        if branch_needle and (not item.branch or branch_needle not in item.branch.lower()):
            continue
        if min_cgpa is not None and (item.cgpa is None or item.cgpa < min_cgpa):
            continue
        if skill_needle and not any(skill_needle in sk.lower() for sk in item.skills):
            continue
        if q_needle:
            haystack = (
                f"{item.full_name} {item.email} {item.contact_phone or ''} "
                f"{item.branch or ''} {item.institution or ''} {' '.join(item.skills)}"
            ).lower()
            if q_needle not in haystack:
                continue
        items.append(item)

    if sort_by == "name":
        items.sort(key=lambda x: x.full_name.lower())
    elif sort_by == "cgpa":
        items.sort(key=lambda x: (x.cgpa is None, -(x.cgpa or 0.0), x.full_name.lower()))
    else:
        items.sort(key=lambda x: _ensure_utc(x.applied_at), reverse=True)

    return items


def _safe_export_slug(job: Job) -> str:
    company_slug = "".join(
        ch if ch.isalnum() else "_" for ch in job.company.lower()
    )[:24].strip("_")
    title_slug = "".join(
        ch if ch.isalnum() else "_" for ch in job.title.lower()
    )[:32].strip("_")
    parts = [part for part in (company_slug, title_slug) if part]
    return "_".join(parts) or "drive"


def export_tpo_applicants_csv(
    db: Session,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    *,
    status_filter: str | None = None,
    branch: str | None = None,
    min_cgpa: float | None = None,
    skill: str | None = None,
    q: str | None = None,
) -> tuple[str, str]:
    """Generate formula-safe CSV roster for visiting HRs / placement committee."""
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    applicants = list_tpo_applicants(
        db,
        tpo,
        opportunity_id,
        status_filter=status_filter,
        branch=branch,
        min_cgpa=min_cgpa,
        skill=skill,
        q=q,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Full Name",
            "Email",
            "Mobile No.",
            "Institution",
            "Branch",
            "Education",
            "Graduation Year",
            "CGPA",
            "Active Backlogs",
            "Verified Skills",
            "Skills",
            "Status",
            "TPO Notes",
            "Applied At (UTC)",
        ]
    )
    for row in applicants:
        writer.writerow(
            [
                _safe_csv_cell(row.full_name),
                _safe_csv_cell(row.email),
                _safe_csv_cell(row.contact_phone or ""),
                _safe_csv_cell(row.institution or ""),
                _safe_csv_cell(row.branch or ""),
                _safe_csv_cell(row.education_level or ""),
                _safe_csv_cell(row.graduation_year or ""),
                _safe_csv_cell(row.cgpa if row.cgpa is not None else ""),
                _safe_csv_cell(row.active_backlogs if row.active_backlogs is not None else ""),
                _safe_csv_cell(row.verified_skills_count),
                _safe_csv_cell(", ".join(row.skills)),
                _safe_csv_cell(row.status),
                _safe_csv_cell(row.tpo_notes or ""),
                _safe_csv_cell(_ensure_utc(row.applied_at).isoformat()),
            ]
        )
    filename = f"applicants_{_safe_export_slug(job)}.csv"
    return buf.getvalue(), filename


def export_tpo_applicants_xlsx(
    db: Session,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    *,
    status_filter: str | None = None,
    branch: str | None = None,
    min_cgpa: float | None = None,
    skill: str | None = None,
    q: str | None = None,
) -> tuple[bytes, str]:
    """Generate formatted `.xlsx` Excel workbook of applied students for an opportunity."""
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    applicants = list_tpo_applicants(
        db,
        tpo,
        opportunity_id,
        status_filter=status_filter,
        branch=branch,
        min_cgpa=min_cgpa,
        skill=skill,
        q=q,
    )
    applicant_headers = [
        "Full Name",
        "Email",
        "Mobile No.",
        "Institution",
        "Branch",
        "Education",
        "Graduation Year",
        "CGPA",
        "Active Backlogs",
        "Verified Skills",
        "Skills",
        "Status",
        "TPO Notes",
        "Applied At (UTC)",
    ]
    applicant_rows: list[list[Any]] = [
        [
            row.full_name,
            row.email,
            row.contact_phone or "",
            row.institution or "",
            row.branch or "",
            row.education_level or "",
            row.graduation_year if row.graduation_year is not None else "",
            row.cgpa if row.cgpa is not None else "",
            row.active_backlogs if row.active_backlogs is not None else "",
            row.verified_skills_count,
            ", ".join(row.skills),
            row.status.replace("_", " ").title(),
            row.tpo_notes or "",
            _ensure_utc(row.applied_at).strftime("%Y-%m-%d %H:%M"),
        ]
        for row in applicants
    ]

    shortlisted_or_selected = sum(
        1 for row in applicants if row.status in {"shortlisted", "interviewing", "selected"}
    )
    summary_headers = ["Drive Field", "Details"]
    summary_rows: list[list[Any]] = [
        ["Opportunity Title", job.title],
        ["Company", job.company],
        ["Institution / Placement Cell", tpo.institution_name],
        ["Opportunity Type", (job.opportunity_type or "full_time").replace("_", " ").title()],
        ["Work Mode", (job.remote_type or "onsite").title()],
        ["Location", job.location],
        ["Status", (job.opportunity_status or "published").title()],
        [
            "Deadline (UTC)",
            _ensure_utc(job.expires_at).strftime("%Y-%m-%d %H:%M")
            if job.expires_at
            else "Open",
        ],
        ["Exported Applicants", len(applicants)],
        ["Shortlisted / Interviewing / Selected", shortlisted_or_selected],
        ["Generated At (UTC)", datetime.now(UTC).strftime("%Y-%m-%d %H:%M")],
    ]

    workbook_bytes = build_xlsx_bytes(
        [
            ("Applied Students", applicant_headers, applicant_rows),
            ("Drive Summary", summary_headers, summary_rows),
        ]
    )
    filename = f"applicants_{_safe_export_slug(job)}.xlsx"
    return workbook_bytes, filename


def _notify_student_status_change(
    db: Session,
    job: Job,
    tpo: TPOProfile,
    application: CampusApplication,
) -> None:
    notif_type = f"campus_status:{application.status}"[:40]
    label = application.status.replace("_", " ").title()
    title = f"Application Update: {label} · {job.company}"[:200]
    message = (
        f"Your application for {job.title} at {job.company} ({tpo.institution_name}) "
        f"has moved to {label}."
    )
    if application.tpo_notes:
        message = f"{message} Note: {application.tpo_notes}"

    existing = db.scalar(
        select(StudentNotification).where(
            StudentNotification.user_id == application.user_id,
            StudentNotification.job_id == job.id,
            StudentNotification.notification_type == notif_type,
        )
    )
    if existing is None:
        db.add(
            StudentNotification(
                user_id=application.user_id,
                job_id=job.id,
                notification_type=notif_type,
                title=title,
                message=message,
                href="/jobs?tab=applications",
                is_read=False,
            )
        )
    else:
        existing.title = title
        existing.message = message
        existing.is_read = False

    publish_realtime_event(
        {
            "type": "campus_application_status",
            "user_id": str(application.user_id),
            "title": title,
            "description": message,
            "href": "/jobs",
        }
    )


def update_applicant_status(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    application_id: uuid.UUID,
    payload: TPOApplicantStatusUpdate,
    *,
    client_ip: str | None = None,
) -> TPOApplicantItem:
    """Update a single campus application stage and notify the student."""
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    app = db.scalar(
        select(CampusApplication)
        .options(joinedload(CampusApplication.user))
        .where(
            CampusApplication.id == application_id,
            CampusApplication.job_id == job.id,
        )
    )
    if app is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Campus application not found"
        )
    if app.status == "withdrawn":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student has withdrawn this application",
        )

    old_status = app.status
    app.status = payload.status
    if payload.tpo_notes is not None:
        app.tpo_notes = payload.tpo_notes.strip() or None

    _notify_student_status_change(db, job, tpo, app)
    record_audit_log(
        db,
        actor=actor,
        action="campus_application.status_updated",
        resource_type="campus_application",
        resource_id=str(app.id),
        changes={"old_status": old_status, "new_status": app.status},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(app)

    profile = db.scalar(
        select(StudentProfile)
        .options(selectinload(StudentProfile.skills).selectinload(StudentSkill.skill))
        .where(StudentProfile.user_id == app.user_id)
    )
    return _to_tpo_applicant_item(app, profile)


def bulk_update_applicant_status(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    payload: TPOApplicantBulkStatusRequest,
    *,
    client_ip: str | None = None,
) -> list[TPOApplicantItem]:
    """Bulk update application stages for multiple applicants of an owned opportunity."""
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    apps = list(
        db.scalars(
            select(CampusApplication)
            .options(joinedload(CampusApplication.user))
            .where(
                CampusApplication.job_id == job.id,
                CampusApplication.id.in_(payload.application_ids),
                CampusApplication.status != "withdrawn",
            )
        ).all()
    )
    for app in apps:
        app.status = payload.status
        if payload.tpo_notes is not None:
            app.tpo_notes = payload.tpo_notes.strip() or None
        _notify_student_status_change(db, job, tpo, app)

    record_audit_log(
        db,
        actor=actor,
        action="campus_application.bulk_status_updated",
        resource_type="tpo_opportunity",
        resource_id=str(job.id),
        changes={"count": len(apps), "new_status": payload.status},
        client_ip=client_ip,
    )
    db.commit()

    user_ids = [a.user_id for a in apps]
    profiles = (
        list(
            db.scalars(
                select(StudentProfile)
                .options(selectinload(StudentProfile.skills).selectinload(StudentSkill.skill))
                .where(StudentProfile.user_id.in_(user_ids))
            ).all()
        )
        if user_ids
        else []
    )
    profile_map = {p.user_id: p for p in profiles}
    return [_to_tpo_applicant_item(a, profile_map.get(a.user_id)) for a in apps]


def _to_round_item(row: PlacementRound) -> PlacementRoundItem:
    return PlacementRoundItem(
        id=row.id,
        job_id=row.job_id,
        round_number=row.round_number,
        round_type=row.round_type,  # type: ignore[arg-type]
        title=row.title,
        description=row.description,
        scheduled_at=row.scheduled_at,
        venue=row.venue,
        meeting_link=row.meeting_link,
        instructions=row.instructions,
        is_completed=row.is_completed,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def get_public_rounds_for_job(db: Session, job_id: uuid.UUID) -> list[PublicPlacementRound]:
    rows = list(
        db.scalars(
            select(PlacementRound)
            .where(PlacementRound.job_id == job_id)
            .order_by(PlacementRound.round_number.asc(), PlacementRound.scheduled_at.asc())
        ).all()
    )
    return [
        PublicPlacementRound(
            id=r.id,
            round_number=r.round_number,
            round_type=r.round_type,
            title=r.title,
            description=r.description,
            scheduled_at=r.scheduled_at,
            venue=r.venue,
            meeting_link=r.meeting_link,
            instructions=r.instructions,
            is_completed=r.is_completed,
        )
        for r in rows
    ]


def list_rounds(
    db: Session, tpo: TPOProfile, opportunity_id: uuid.UUID
) -> list[PlacementRoundItem]:
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    rows = list(
        db.scalars(
            select(PlacementRound)
            .where(PlacementRound.job_id == job.id)
            .order_by(PlacementRound.round_number.asc(), PlacementRound.created_at.asc())
        ).all()
    )
    return [_to_round_item(r) for r in rows]


def create_round(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    payload: PlacementRoundCreate,
    *,
    client_ip: str | None = None,
) -> PlacementRoundItem:
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    row = PlacementRound(
        job_id=job.id,
        round_number=payload.round_number,
        round_type=payload.round_type,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        scheduled_at=payload.scheduled_at,
        venue=payload.venue.strip() if payload.venue else None,
        meeting_link=payload.meeting_link,
        instructions=payload.instructions.strip() if payload.instructions else None,
    )
    db.add(row)
    db.flush()
    record_audit_log(
        db,
        actor=actor,
        action="placement_round.created",
        resource_type="placement_round",
        resource_id=str(row.id),
        changes={"job_id": str(job.id), "title": row.title},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(row)
    return _to_round_item(row)


def update_round(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    round_id: uuid.UUID,
    payload: PlacementRoundUpdate,
    *,
    client_ip: str | None = None,
) -> PlacementRoundItem:
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    row = db.scalar(
        select(PlacementRound).where(
            PlacementRound.id == round_id, PlacementRound.job_id == job.id
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found")

    if payload.round_number is not None:
        row.round_number = payload.round_number
    if payload.round_type is not None:
        row.round_type = payload.round_type
    if payload.title is not None:
        row.title = payload.title.strip()
    if payload.description is not None:
        row.description = payload.description.strip() or None
    if payload.scheduled_at is not None:
        row.scheduled_at = payload.scheduled_at
    if payload.venue is not None:
        row.venue = payload.venue.strip() or None
    if payload.meeting_link is not None:
        row.meeting_link = payload.meeting_link
    if payload.instructions is not None:
        row.instructions = payload.instructions.strip() or None
    if payload.is_completed is not None:
        row.is_completed = payload.is_completed

    record_audit_log(
        db,
        actor=actor,
        action="placement_round.updated",
        resource_type="placement_round",
        resource_id=str(row.id),
        changes={"title": row.title, "is_completed": row.is_completed},
        client_ip=client_ip,
    )
    db.commit()
    db.refresh(row)
    return _to_round_item(row)


def delete_round(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    round_id: uuid.UUID,
    *,
    client_ip: str | None = None,
) -> None:
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    row = db.scalar(
        select(PlacementRound).where(
            PlacementRound.id == round_id, PlacementRound.job_id == job.id
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found")
    db.delete(row)
    record_audit_log(
        db,
        actor=actor,
        action="placement_round.deleted",
        resource_type="placement_round",
        resource_id=str(round_id),
        changes={"job_id": str(job.id)},
        client_ip=client_ip,
    )
    db.commit()


def send_tpo_announcement(
    db: Session,
    actor: User,
    tpo: TPOProfile,
    opportunity_id: uuid.UUID,
    payload: TPOAnnouncementRequest,
    *,
    client_ip: str | None = None,
) -> TPOAnnouncementResult:
    """Broadcast a targeted placement announcement via Notification Center and email."""
    job = _get_owned_opportunity(db, tpo, opportunity_id)
    settings = get_settings()

    recipient_users: list[User] = []
    if payload.audience in {"all_applicants", "shortlisted_only"}:
        stmt = (
            select(CampusApplication)
            .options(joinedload(CampusApplication.user))
            .where(CampusApplication.job_id == job.id, CampusApplication.status != "withdrawn")
        )
        if payload.audience == "shortlisted_only":
            stmt = stmt.where(
                CampusApplication.status.in_(["shortlisted", "round_1", "round_2", "hr", "offered"])
            )
        apps = list(db.scalars(stmt).all())
        recipient_users = [a.user for a in apps if a.user and a.user.is_active]
    else:
        students = list(
            db.scalars(
                select(User)
                .options(joinedload(User.profile))
                .where(User.role == "student", User.is_verified.is_(True), User.is_active.is_(True))
            ).all()
        )
        for st in students:
            elig, _ = evaluate_student_eligibility(job, st.profile)
            if elig is not False:
                recipient_users.append(st)

    prefs = (
        {
            p.user_id: p
            for p in db.scalars(
                select(NotificationPreference).where(
                    NotificationPreference.user_id.in_([u.id for u in recipient_users])
                )
            ).all()
        }
        if recipient_users
        else {}
    )

    ann_tag = f"tpo_ann:{uuid.uuid4().hex[:12]}"
    title = f"[{job.company}] {payload.title.strip()}"[:200]
    body = payload.message.strip()
    notified = 0
    emailed = 0

    for stu in recipient_users:
        pref = prefs.get(stu.id)
        if pref is None or pref.tpo_opportunities_in_app:
            db.add(
                StudentNotification(
                    user_id=stu.id,
                    job_id=job.id,
                    notification_type=ann_tag,
                    title=title,
                    message=body,
                    href="/jobs",
                    is_read=False,
                )
            )
            notified += 1
            publish_realtime_event(
                {
                    "type": "tpo_announcement",
                    "user_id": str(stu.id),
                    "title": title,
                    "description": body[:160],
                    "href": "/jobs",
                }
            )

        if payload.send_email and (pref is None or pref.tpo_opportunities_email):
            target_url = f"{settings.frontend_base_url.rstrip('/')}/jobs"
            send_transactional_email(
                to_email=stu.email,
                subject=title,
                body_text=(
                    f"{body}\n\nOpportunity: {job.title} at {job.company} "
                    f"({tpo.institution_name})"
                ),
                action_url=target_url,
            )
            emailed += 1

    record_audit_log(
        db,
        actor=actor,
        action="tpo_opportunity.announcement_sent",
        resource_type="tpo_opportunity",
        resource_id=str(job.id),
        changes={"audience": payload.audience, "notified": notified, "emailed": emailed},
        client_ip=client_ip,
    )
    db.commit()
    return TPOAnnouncementResult(recipients_notified=notified, emails_dispatched=emailed)


def send_upcoming_round_reminders(db: Session) -> int:
    """Dispatch 24h reminders for upcoming placement rounds scheduled in the next day."""
    now = datetime.now(UTC)
    horizon = now + timedelta(hours=24)
    rounds = list(
        db.scalars(
            select(PlacementRound)
            .options(joinedload(PlacementRound.job).joinedload(Job.tpo_profile))
            .where(
                PlacementRound.is_completed.is_(False),
                PlacementRound.scheduled_at.is_not(None),
            )
        ).all()
    )
    sent = 0
    for rnd in rounds:
        if rnd.scheduled_at is None:
            continue
        sched = _ensure_utc(rnd.scheduled_at)
        if not (now <= sched <= horizon):
            continue
        if rnd.job is None or rnd.job.opportunity_status != "published":
            continue
        apps = list(
            db.scalars(
                select(CampusApplication).where(
                    CampusApplication.job_id == rnd.job_id,
                    CampusApplication.status.in_(
                        ["applied", "shortlisted", "round_1", "round_2", "hr"]
                    ),
                )
            ).all()
        )
        notif_type = f"round_rem:{str(rnd.id)[:18]}"[:40]
        for app in apps:
            exists = db.scalar(
                select(StudentNotification.id).where(
                    StudentNotification.user_id == app.user_id,
                    StudentNotification.job_id == rnd.job_id,
                    StudentNotification.notification_type == notif_type,
                )
            )
            if exists is not None:
                continue
            db.add(
                StudentNotification(
                    user_id=app.user_id,
                    job_id=rnd.job_id,
                    notification_type=notif_type,
                    title=f"Upcoming Round: {rnd.title} ({rnd.job.company})"[:200],
                    message=(
                        f"Scheduled at {sched.strftime('%d %b %Y, %H:%M UTC')}"
                        f"{f' · Venue: {rnd.venue}' if rnd.venue else ''}."
                    ),
                    href="/jobs",
                    is_read=False,
                )
            )
            sent += 1
    if sent > 0:
        db.commit()
    return sent
