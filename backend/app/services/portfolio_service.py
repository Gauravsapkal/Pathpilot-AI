import re
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.auth import User
from app.models.prep import StudentProject
from app.models.profile import StudentProfile, StudentSkill
from app.schemas.profile import (
    ExperienceEntry,
    PublicPortfolioPayload,
    PublicPortfolioProject,
    PublicPortfolioSkill,
)
from app.services.profile_service import get_or_create_profile

_RESERVED_SLUGS = {
    "admin",
    "api",
    "login",
    "register",
    "tpo",
    "dashboard",
    "profile",
    "settings",
    "portfolio",
    "jobs",
    "careers",
    "resume",
    "projects",
    "assistant",
    "roadmap",
    "skill-gaps",
    "assessment",
    "interview-prep",
}

_SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,58}[a-z0-9])$")


def normalize_portfolio_slug(raw: str | None) -> str | None:
    if raw is None or not raw.strip():
        return None
    cleaned = re.sub(r"[^a-z0-9-]+", "-", raw.strip().lower()).strip("-")
    if len(cleaned) < 3 or not _SLUG_RE.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Portfolio slug must be 3-60 lowercase letters, numbers, or hyphens",
        )
    if cleaned in _RESERVED_SLUGS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="This portfolio URL slug is reserved",
        )
    return cleaned


def update_portfolio_slug(
    db: Session, user: User, raw_slug: str | None
) -> StudentProfile:
    """Claim, update, or clear the student's unique public portfolio slug."""
    profile = get_or_create_profile(db, user)
    normalized = normalize_portfolio_slug(raw_slug)

    if normalized is not None:
        conflict = db.scalar(
            select(StudentProfile.id).where(
                StudentProfile.portfolio_slug == normalized,
                StudentProfile.id != profile.id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This portfolio URL slug is already claimed by another student",
            )

    profile.portfolio_slug = normalized
    db.commit()
    return get_or_create_profile(db, user)


def update_skill_portfolio_visibility(
    db: Session, user: User, skill_id: uuid.UUID, visible: bool
) -> StudentProfile:
    """Toggle whether a student's skill appears on their public portfolio."""
    profile = get_or_create_profile(db, user)
    link = db.scalar(
        select(StudentSkill).where(
            StudentSkill.profile_id == profile.id,
            StudentSkill.skill_id == skill_id,
        )
    )
    if link is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found on your profile",
        )
    link.is_portfolio_visible = visible
    db.commit()
    return get_or_create_profile(db, user)


def get_public_portfolio_by_slug(db: Session, slug: str) -> PublicPortfolioPayload:
    """Return strictly non-PII public showcase data for a claimed student portfolio slug."""
    cleaned = slug.strip().lower()
    profile = db.scalar(
        select(StudentProfile)
        .options(selectinload(StudentProfile.skills).selectinload(StudentSkill.skill))
        .where(StudentProfile.portfolio_slug == cleaned)
    )
    if profile is None or not profile.portfolio_slug:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Public portfolio not found",
        )

    visible_skills: list[PublicPortfolioSkill] = []
    verified_count = 0
    for link in profile.skills:
        if link.skill is None:
            continue
        if link.is_verified:
            verified_count += 1
        if not link.is_portfolio_visible:
            continue
        visible_skills.append(
            PublicPortfolioSkill(
                slug=link.skill.slug,
                name=link.skill.name,
                proficiency=link.proficiency,  # type: ignore[arg-type]
                is_verified=bool(link.is_verified),
                verified_at=link.verified_at,
            )
        )
    visible_skills.sort(key=lambda s: (not s.is_verified, s.name.lower()))

    tracker_projects = list(
        db.scalars(
            select(StudentProject)
            .options(joinedload(StudentProject.catalog_project))
            .where(
                StudentProject.user_id == profile.user_id,
                StudentProject.is_portfolio_visible.is_(True),
            )
            .order_by(StudentProject.updated_at.desc())
        ).all()
    )
    projects_out: list[PublicPortfolioProject] = []
    seen_titles: set[str] = set()
    for proj in tracker_projects:
        seen_titles.add(proj.title.strip().lower())
        catalog = proj.catalog_project
        projects_out.append(
            PublicPortfolioProject(
                id=str(proj.id),
                title=proj.title,
                description=catalog.description if catalog else (proj.notes or ""),
                technologies=list(catalog.technologies or []) if catalog else [],
                status=proj.status,
                github_url=proj.github_url,
                completed_milestones=list(proj.completed_milestones or []),
                source="tracker",
            )
        )

    for idx, item in enumerate(profile.projects or []):
        title = str(item.get("title") or "").strip()
        if not title or title.lower() in seen_titles:
            continue
        projects_out.append(
            PublicPortfolioProject(
                id=f"profile-{idx}",
                title=title,
                description=str(item.get("description") or ""),
                technologies=[],
                status="completed",
                github_url=item.get("url"),
                completed_milestones=[],
                source="profile",
            )
        )

    return PublicPortfolioPayload(
        portfolio_slug=profile.portfolio_slug,
        full_name=profile.full_name,
        education_level=profile.education_level,  # type: ignore[arg-type]
        institution=profile.institution,
        branch=profile.branch,
        graduation_year=profile.graduation_year,
        location=profile.location,
        interests=list(profile.interests or []),
        experience=[ExperienceEntry.model_validate(e) for e in (profile.experience or [])],
        skills=visible_skills,
        projects=projects_out,
        verified_skills_count=verified_count,
        updated_at=profile.updated_at,
    )
