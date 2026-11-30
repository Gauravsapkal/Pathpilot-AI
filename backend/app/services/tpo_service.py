from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.auth import User
from app.models.tpo import TPOProfile
from app.schemas.tpo import TPOProfilePayload, TPOProfileUpdate, TPORegisterRequest
from app.services.auth_service import (
    _create_verification_token,
    _send_verification_email,
    authenticate_user,
)


def to_tpo_profile_payload(profile: TPOProfile) -> TPOProfilePayload:
    return TPOProfilePayload(
        id=profile.id,
        user_id=profile.user_id,
        full_name=profile.full_name,
        official_email=profile.official_email,
        institution_name=profile.institution_name,
        department=profile.department,
        designation=profile.designation,
        contact_number=profile.contact_number,
        approval_status=profile.approval_status,  # type: ignore[arg-type]
        approved_at=profile.approved_at,
        rejection_reason=profile.rejection_reason,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def register_tpo(db: Session, payload: TPORegisterRequest) -> tuple[User, TPOProfile]:
    """Create a pending TPO user account and institutional placement profile."""
    normalized_email = payload.official_email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this official email already exists",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="tpo",
        is_verified=False,
        is_active=True,
        age_confirmed=True,
        ai_data_consent=False,
    )
    db.add(user)
    db.flush()

    tpo_profile = TPOProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        official_email=normalized_email,
        institution_name=payload.institution_name.strip(),
        department=payload.department.strip(),
        designation=payload.designation.strip(),
        contact_number=payload.contact_number.strip(),
        approval_status="pending",
    )
    db.add(tpo_profile)

    raw_token = _create_verification_token(db, user)
    db.commit()
    db.refresh(user)
    db.refresh(tpo_profile)

    _send_verification_email(user.email, raw_token)
    return user, tpo_profile


def authenticate_tpo(db: Session, email: str, password: str) -> User:
    """Authenticate credentials and enforce that the account holds the tpo role."""
    user = authenticate_user(db, email, password)
    if user.role != "tpo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please use the Student or Admin login portal for this account",
        )
    return user


def get_tpo_profile_by_user(db: Session, user: User) -> TPOProfile:
    profile = db.scalar(select(TPOProfile).where(TPOProfile.user_id == user.id))
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="TPO profile record was not found for this account",
        )
    return profile


def update_tpo_profile(
    db: Session, user: User, payload: TPOProfileUpdate
) -> TPOProfile:
    profile = get_tpo_profile_by_user(db, user)
    profile.full_name = payload.full_name.strip()
    profile.institution_name = payload.institution_name.strip()
    profile.department = payload.department.strip()
    profile.designation = payload.designation.strip()
    profile.contact_number = payload.contact_number.strip()
    db.commit()
    db.refresh(profile)
    return profile
