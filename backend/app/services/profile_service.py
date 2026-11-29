import re
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.auth import User
from app.models.profile import Skill, StudentProfile, StudentSkill
from app.models.roadmap import SkillProgressLog
from app.schemas.profile import (
    CareerPreferences,
    ExperienceEntry,
    ProjectEntry,
    SkillItemOutput,
    StudentProfilePayload,
    StudentProfileUpdate,
)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "skill"


def calculate_completion_pct(profile: StudentProfile, skill_count: int) -> int:
    """Deterministically compute 0-100 profile completion percentage."""
    score = 0
    if profile.full_name and profile.full_name.strip():
        score += 10
    if profile.education_level:
        score += 10
    if profile.institution and profile.institution.strip():
        score += 10
    if profile.branch and profile.branch.strip():
        score += 10
    if profile.graduation_year is not None:
        score += 10
    if profile.location and profile.location.strip():
        score += 10
    if skill_count >= 1:
        score += 15
    if profile.interests:
        score += 10
    if profile.projects or profile.experience:
        score += 10
    prefs = profile.career_preferences or {}
    if prefs.get("target_roles") or prefs.get("work_modes"):
        score += 5
    return min(100, score)


def to_profile_payload(profile: StudentProfile, email: str) -> StudentProfilePayload:
    skills_out = [
        SkillItemOutput(
            skill_id=link.skill.id,
            slug=link.skill.slug,
            name=link.skill.name,
            proficiency=link.proficiency,  # type: ignore[arg-type]
            years_experience=link.years_experience,
        )
        for link in profile.skills
        if link.skill is not None
    ]
    prefs_dict = profile.career_preferences or {}
    return StudentProfilePayload(
        id=profile.id,
        user_id=profile.user_id,
        email=email,
        full_name=profile.full_name,
        education_level=profile.education_level,  # type: ignore[arg-type]
        institution=profile.institution,
        branch=profile.branch,
        graduation_year=profile.graduation_year,
        location=profile.location,
        skills=skills_out,
        interests=list(profile.interests or []),
        projects=[ProjectEntry.model_validate(item) for item in (profile.projects or [])],
        experience=[ExperienceEntry.model_validate(item) for item in (profile.experience or [])],
        career_preferences=CareerPreferences.model_validate(prefs_dict),
        completion_pct=profile.completion_pct,
        updated_at=profile.updated_at,
    )


def get_or_create_profile(db: Session, user: User) -> StudentProfile:
    """Fetch student's own profile (eager-loading skills) or create default if absent."""
    profile = db.scalar(
        select(StudentProfile)
        .options(selectinload(StudentProfile.skills).selectinload(StudentSkill.skill))
        .where(StudentProfile.user_id == user.id)
    )
    if profile is None:
        profile = StudentProfile(
            user_id=user.id,
            full_name=user.email.split("@")[0],
            education_level="undergraduate",
            interests=[],
            projects=[],
            experience=[],
            career_preferences={},
        )
        profile.completion_pct = calculate_completion_pct(profile, skill_count=0)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_student_profile(
    db: Session, user: User, payload: StudentProfileUpdate
) -> StudentProfile:
    """Update student profile, canonical skills, and recalculated completion percentage."""
    profile = get_or_create_profile(db, user)

    profile.full_name = payload.full_name.strip()
    profile.education_level = payload.education_level
    profile.institution = payload.institution.strip() if payload.institution else None
    profile.branch = payload.branch.strip() if payload.branch else None
    profile.graduation_year = payload.graduation_year
    profile.location = payload.location.strip() if payload.location else None
    profile.interests = [item.strip() for item in payload.interests if item.strip()]
    profile.projects = [item.model_dump() for item in payload.projects]
    profile.experience = [item.model_dump() for item in payload.experience]
    profile.career_preferences = payload.career_preferences.model_dump()

    # Capture previous proficiencies so skill additions/upgrades are logged
    previous_map = {
        link.skill.slug: link.proficiency
        for link in profile.skills
        if link.skill is not None
    }

    # Deduplicate requested skills by slug and resolve canonical Skill records
    profile.skills.clear()
    db.flush()

    seen_slugs: set[str] = set()
    for skill_input in payload.skills:
        clean_name = skill_input.name.strip()
        if not clean_name:
            continue
        slug = _slugify(clean_name)
        if slug in seen_slugs:
            continue
        seen_slugs.add(slug)

        skill = db.scalar(select(Skill).where(Skill.slug == slug))
        if skill is None:
            skill = Skill(slug=slug, name=clean_name, category="technical", aliases=[])
            db.add(skill)
            db.flush()

        prev_prof = previous_map.get(slug)
        if prev_prof != skill_input.proficiency:
            db.add(
                SkillProgressLog(
                    user_id=user.id,
                    skill_id=skill.id,
                    previous_proficiency=prev_prof,
                    new_proficiency=skill_input.proficiency,
                )
            )

        profile.skills.append(
            StudentSkill(
                skill_id=skill.id,
                proficiency=skill_input.proficiency,
                years_experience=skill_input.years_experience,
            )
        )

    profile.completion_pct = calculate_completion_pct(profile, skill_count=len(seen_slugs))
    db.commit()

    return get_or_create_profile(db, user)


def get_profile_for_actor(
    db: Session, target_user_id: uuid.UUID, actor: User
) -> tuple[StudentProfile, str]:
    """Enforce ownership or admin role before returning a student profile."""
    if actor.id != target_user_id and actor.role not in ("admin", "super_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not permitted to access another student's profile",
        )
    target_user = db.get(User, target_user_id)
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
    profile = get_or_create_profile(db, target_user)
    return profile, target_user.email
