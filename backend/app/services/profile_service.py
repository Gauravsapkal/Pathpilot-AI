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
    ResumeAutofillApplyRequest,
    SkillItemOutput,
    StudentProfilePayload,
    StudentProfileUpdate,
)
from app.services.admin_service import record_audit_log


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
            is_verified=bool(link.is_verified),
            verified_at=link.verified_at,
            is_portfolio_visible=bool(link.is_portfolio_visible),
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
        portfolio_slug=profile.portfolio_slug,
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

    # Capture previous proficiency & verification metadata before syncing
    previous_links = {
        link.skill.slug: {
            "proficiency": link.proficiency,
            "is_verified": bool(link.is_verified),
            "verified_at": link.verified_at,
            "verification_quiz_attempt_id": link.verification_quiz_attempt_id,
            "is_portfolio_visible": bool(link.is_portfolio_visible),
        }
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

        prev = previous_links.get(slug)
        prev_prof = str(prev["proficiency"]) if prev else None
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
                is_verified=bool(prev["is_verified"]) if prev else False,
                verified_at=prev["verified_at"] if prev else None,  # type: ignore[arg-type]
                verification_quiz_attempt_id=(
                    prev["verification_quiz_attempt_id"] if prev else None  # type: ignore[arg-type]
                ),
                is_portfolio_visible=(
                    skill_input.is_portfolio_visible
                    if skill_input.is_portfolio_visible is not None
                    else (bool(prev["is_portfolio_visible"]) if prev else True)
                ),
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


def apply_resume_autofill(
    db: Session,
    user: User,
    payload: ResumeAutofillApplyRequest,
    *,
    client_ip: str | None = None,
) -> StudentProfile:
    """Safely merge or selectively apply user-confirmed resume autofill fields."""
    profile = get_or_create_profile(db, user)
    updated_sections: list[str] = []
    replace_mode = payload.merge_mode == "replace"
    default_email_prefix = user.email.split("@")[0]

    if payload.apply_basic_info:
        if payload.full_name and (
            replace_mode or not profile.full_name or profile.full_name == default_email_prefix
        ):
            profile.full_name = payload.full_name.strip()
            updated_sections.append("full_name")
        if payload.location and (replace_mode or not profile.location):
            profile.location = payload.location.strip()
            updated_sections.append("location")
        if payload.contact_phone and payload.contact_phone.strip():
            prefs = dict(profile.career_preferences or {})
            if replace_mode or not prefs.get("contact_phone"):
                prefs["contact_phone"] = payload.contact_phone.strip()[:32]
                profile.career_preferences = prefs
                updated_sections.append("contact_phone")
        if payload.interests:
            if replace_mode:
                profile.interests = [i.strip() for i in payload.interests if i.strip()][:25]
            else:
                existing_int = list(profile.interests or [])
                seen_int = {i.lower() for i in existing_int}
                for item in payload.interests:
                    clean = item.strip()
                    if clean and clean.lower() not in seen_int:
                        existing_int.append(clean)
                        seen_int.add(clean.lower())
                profile.interests = existing_int[:25]
            updated_sections.append("interests")
        if payload.target_roles:
            prefs = dict(profile.career_preferences or {})
            if replace_mode:
                prefs["target_roles"] = [r.strip() for r in payload.target_roles if r.strip()][:10]
            else:
                existing_roles = list(prefs.get("target_roles") or [])
                seen_roles = {str(r).lower() for r in existing_roles}
                for role in payload.target_roles:
                    clean = role.strip()
                    if clean and clean.lower() not in seen_roles:
                        existing_roles.append(clean)
                        seen_roles.add(clean.lower())
                prefs["target_roles"] = existing_roles[:10]
            profile.career_preferences = prefs
            updated_sections.append("target_roles")

    if payload.apply_education:
        if payload.education_level and (replace_mode or not profile.education_level):
            profile.education_level = payload.education_level
            updated_sections.append("education_level")
        if payload.institution and (replace_mode or not profile.institution):
            profile.institution = payload.institution.strip()
            updated_sections.append("institution")
        if payload.branch and (replace_mode or not profile.branch):
            profile.branch = payload.branch.strip()
            updated_sections.append("branch")
        if payload.graduation_year is not None and (
            replace_mode or profile.graduation_year is None
        ):
            profile.graduation_year = payload.graduation_year
            updated_sections.append("graduation_year")

    if payload.apply_projects and payload.projects:
        if replace_mode:
            profile.projects = [p.model_dump() for p in payload.projects[:20]]
        else:
            existing_proj = list(profile.projects or [])
            seen_titles = {str(p.get("title", "")).strip().lower() for p in existing_proj}
            for proj in payload.projects:
                if proj.title.strip().lower() not in seen_titles:
                    existing_proj.append(proj.model_dump())
                    seen_titles.add(proj.title.strip().lower())
            profile.projects = existing_proj[:20]
        updated_sections.append("projects")

    if payload.apply_experience and payload.experience:
        if replace_mode:
            profile.experience = [e.model_dump() for e in payload.experience[:20]]
        else:
            existing_exp = list(profile.experience or [])
            seen_exp = {
                (
                    str(e.get("role", "")).strip().lower(),
                    str(e.get("organization", "")).strip().lower(),
                )
                for e in existing_exp
            }
            for exp in payload.experience:
                key = (exp.role.strip().lower(), exp.organization.strip().lower())
                if key not in seen_exp:
                    existing_exp.append(exp.model_dump())
                    seen_exp.add(key)
            profile.experience = existing_exp[:20]
        updated_sections.append("experience")

    previous_skill_links = {
        link.skill.slug: {
            "proficiency": link.proficiency,
            "is_verified": bool(link.is_verified),
            "verified_at": link.verified_at,
            "verification_quiz_attempt_id": link.verification_quiz_attempt_id,
            "is_portfolio_visible": bool(link.is_portfolio_visible),
        }
        for link in profile.skills
        if link.skill is not None
    }
    seen_slugs = {slug: str(info["proficiency"]) for slug, info in previous_skill_links.items()}
    if payload.apply_skills and payload.skills:
        if replace_mode:
            profile.skills.clear()
            db.flush()
            current_slugs: set[str] = set()
        else:
            current_slugs = set(seen_slugs.keys())

        for skill_input in payload.skills:
            clean_name = skill_input.name.strip()
            if not clean_name:
                continue
            slug = _slugify(clean_name)
            if slug in current_slugs:
                continue
            current_slugs.add(slug)

            skill = db.scalar(select(Skill).where(Skill.slug == slug))
            if skill is None:
                skill = Skill(slug=slug, name=clean_name, category="technical", aliases=[])
                db.add(skill)
                db.flush()

            prev = previous_skill_links.get(slug)
            prev_prof = seen_slugs.get(slug)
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
                    is_verified=bool(prev["is_verified"]) if prev else False,
                    verified_at=prev["verified_at"] if prev else None,  # type: ignore[arg-type]
                    verification_quiz_attempt_id=(
                        prev["verification_quiz_attempt_id"] if prev else None  # type: ignore[arg-type]
                    ),
                    is_portfolio_visible=(
                        bool(prev["is_portfolio_visible"]) if prev else True
                    ),
                )
            )
        updated_sections.append("skills")

    skill_count = len(profile.skills)
    profile.completion_pct = calculate_completion_pct(profile, skill_count=skill_count)

    record_audit_log(
        db,
        actor=user,
        action="profile.resume_autofill_applied",
        resource_type="student_profile",
        resource_id=str(profile.id),
        changes={
            "merge_mode": payload.merge_mode,
            "sections_updated": updated_sections,
            "source_file_name": payload.source_file_name,
        },
        client_ip=client_ip,
    )
    db.commit()
    return get_or_create_profile(db, user)
