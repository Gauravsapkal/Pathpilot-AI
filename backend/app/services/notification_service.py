import logging
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.auth import User
from app.models.job import Job
from app.models.notification import NotificationPreference, StudentNotification
from app.models.profile import StudentProfile, StudentSkill
from app.schemas.notification import (
    NotificationInboxData,
    NotificationPreferencePayload,
    StudentNotificationRead,
)
from app.services.eligibility_service import evaluate_student_eligibility
from app.services.email_service import send_transactional_email
from app.services.realtime_hub import publish_realtime_event

logger = logging.getLogger("pathpilot.notifications")


def get_or_default_preferences(db: Session, user: User) -> NotificationPreferencePayload:
    """Return student notification preferences (creating defaults if none saved yet)."""
    pref = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    )
    if pref is None:
        return NotificationPreferencePayload()
    return NotificationPreferencePayload(
        tpo_opportunities_in_app=pref.tpo_opportunities_in_app,
        tpo_opportunities_email=pref.tpo_opportunities_email,
        include_jobs=pref.include_jobs,
        include_internships=pref.include_internships,
        preferred_locations=list(pref.preferred_locations or []),
    )


def update_preferences(
    db: Session,
    user: User,
    payload: NotificationPreferencePayload,
) -> NotificationPreferencePayload:
    """Create or update notification delivery preferences for a student."""
    pref = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    )
    cleaned_locs = [loc.strip() for loc in payload.preferred_locations if loc.strip()][:10]
    if pref is None:
        pref = NotificationPreference(
            user_id=user.id,
            tpo_opportunities_in_app=payload.tpo_opportunities_in_app,
            tpo_opportunities_email=payload.tpo_opportunities_email,
            include_jobs=payload.include_jobs,
            include_internships=payload.include_internships,
            preferred_locations=cleaned_locs,
        )
        db.add(pref)
    else:
        pref.tpo_opportunities_in_app = payload.tpo_opportunities_in_app
        pref.tpo_opportunities_email = payload.tpo_opportunities_email
        pref.include_jobs = payload.include_jobs
        pref.include_internships = payload.include_internships
        pref.preferred_locations = cleaned_locs
    db.commit()
    db.refresh(pref)
    return get_or_default_preferences(db, user)


def list_student_notifications(db: Session, user: User, limit: int = 30) -> NotificationInboxData:
    """List persistent in-app notifications for the authenticated student."""
    rows = list(
        db.scalars(
            select(StudentNotification)
            .where(StudentNotification.user_id == user.id)
            .order_by(StudentNotification.created_at.desc())
            .limit(limit)
        ).all()
    )
    unread_count = sum(1 for row in rows if not row.is_read)
    items = [StudentNotificationRead.model_validate(row, from_attributes=True) for row in rows]
    return NotificationInboxData(items=items, unread_count=unread_count)


def mark_notification_read(
    db: Session,
    user: User,
    notification_id: uuid.UUID,
) -> StudentNotificationRead:
    """Mark one student notification as read with strict ownership check."""
    row = db.get(StudentNotification, notification_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found"
        )
    if row.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this notification",
        )
    if not row.is_read:
        row.is_read = True
        db.commit()
        db.refresh(row)
    return StudentNotificationRead.model_validate(row, from_attributes=True)


def mark_all_notifications_read(db: Session, user: User) -> NotificationInboxData:
    """Mark all unread notifications as read for the authenticated student."""
    rows = list(
        db.scalars(
            select(StudentNotification).where(
                StudentNotification.user_id == user.id,
                StudentNotification.is_read.is_(False),
            )
        ).all()
    )
    for row in rows:
        row.is_read = True
    if rows:
        db.commit()
    return list_student_notifications(db, user)


def _matches_role_type(pref: NotificationPreference | None, job: Job) -> bool:
    if pref is None:
        return True
    is_intern = job.opportunity_type == "internship" or job.employment_type == "internship"
    if is_intern and not pref.include_internships:
        return False
    if not is_intern and not pref.include_jobs:
        return False
    if pref.preferred_locations:
        loc_lower = (job.location or "").lower()
        if job.remote_type != "remote" and not any(
            pl.strip().lower() in loc_lower for pl in pref.preferred_locations if pl.strip()
        ):
            return False
    return True


def _skill_overlap(job: Job, student_skills_lower: set[str]) -> bool:
    req = {s.strip().lower() for s in (job.required_skills or []) if s.strip()}
    if not req:
        return True
    return bool(req.intersection(student_skills_lower))


def dispatch_tpo_opportunity_notifications(db: Session, job: Job) -> int:
    """Dispatch deduplicated eligibility-matched notifications for a published TPO opportunity."""
    if job.tpo_profile_id is None or job.opportunity_status != "published":
        return 0

    institution = job.tpo_profile.institution_name if job.tpo_profile else "Campus Placement Cell"
    students = list(
        db.scalars(
            select(User)
            .where(
                User.role == "student",
                User.is_active.is_(True),
                User.is_verified.is_(True),
            )
        ).all()
    )
    if not students:
        return 0

    settings = get_settings()
    target_url = f"{settings.frontend_base_url.rstrip('/')}/jobs?scope=tpo"
    notified_count = 0

    for student in students:
        profile = db.scalar(
            select(StudentProfile)
            .options(joinedload(StudentProfile.skills).joinedload(StudentSkill.skill))
            .where(StudentProfile.user_id == student.id)
        )
        pref = db.scalar(
            select(NotificationPreference).where(NotificationPreference.user_id == student.id)
        )
        if not _matches_role_type(pref, job):
            continue

        is_eligible, _ = evaluate_student_eligibility(job, profile)
        if is_eligible is False:
            continue

        student_skills_lower = (
            {
                ss.skill.name.strip().lower()
                for ss in profile.skills
                if ss.skill is not None and ss.skill.name
            }
            if profile is not None
            else set()
        )
        criteria = dict(job.eligibility_criteria or {})
        has_academic_constraints = bool(
            criteria.get("eligible_branches")
            or criteria.get("graduation_years")
            or criteria.get("required_degree")
        )
        if not has_academic_constraints and job.required_skills and student_skills_lower:
            if not _skill_overlap(job, student_skills_lower):
                continue

        # Dedup check: never create duplicate notifications for the same (student, job, type)
        existing = db.scalar(
            select(StudentNotification).where(
                StudentNotification.user_id == student.id,
                StudentNotification.job_id == job.id,
                StudentNotification.notification_type == "tpo_opportunity",
            )
        )
        if existing is not None:
            continue

        in_app_enabled = pref.tpo_opportunities_in_app if pref is not None else True
        email_enabled = pref.tpo_opportunities_email if pref is not None else True
        if not in_app_enabled and not email_enabled:
            continue

        title = f"New Campus Opportunity: {job.title}"
        message = f"Posted by TPO ({institution}) · {job.company} ({job.location})"

        if in_app_enabled:
            notif = StudentNotification(
                user_id=student.id,
                job_id=job.id,
                notification_type="tpo_opportunity",
                title=title,
                message=message,
                href="/jobs?scope=tpo",
                is_read=False,
            )
            db.add(notif)
            try:
                db.commit()
                notified_count += 1
            except IntegrityError:
                db.rollback()
                continue

            publish_realtime_event(
                {
                    "type": "tpo_opportunity",
                    "user_id": str(student.id),
                    "job_id": str(job.id),
                    "title": title,
                    "description": message,
                    "href": "/jobs?scope=tpo",
                    "timestamp": datetime.now(UTC).isoformat(),
                }
            )

        if email_enabled:
            try:
                send_transactional_email(
                    to_email=student.email,
                    subject=f"[PathPilot AI] {title} at {job.company}",
                    body_text=(
                        f"{title}\n"
                        f"Company: {job.company}\n"
                        f"Posted by TPO: {institution}\n"
                        f"Location: {job.location} ({job.remote_type})\n\n"
                        "Open PathPilot AI Jobs & Internships to inspect eligibility and apply."
                    ),
                    action_url=target_url,
                )
                if not in_app_enabled:
                    notified_count += 1
            except Exception as exc:
                logger.warning(
                    "Failed sending TPO opportunity email",
                    extra={"extra_data": {"recipient": student.email, "error": str(exc)}},
                )

    return notified_count
