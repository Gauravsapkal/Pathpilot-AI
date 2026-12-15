import logging
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_ip,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.auth import (
    EmailVerificationToken,
    PasswordResetToken,
    RefreshToken,
    User,
)
from app.models.profile import StudentProfile
from app.schemas.auth import RegisterRequest, UserPublic
from app.services.email_service import send_transactional_email
from app.services.profile_service import calculate_completion_pct

logger = logging.getLogger("pathpilot.auth")


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def to_user_public(user: User) -> UserPublic:
    tpo_status: str | None = None
    if user.role == "tpo" and user.tpo_profile is not None:
        tpo_status = user.tpo_profile.approval_status
    return UserPublic(
        id=user.id,
        email=user.email,
        role=user.role,  # type: ignore[arg-type]
        is_verified=user.is_verified,
        is_active=user.is_active,
        ai_data_consent=user.ai_data_consent,
        tpo_approval_status=tpo_status,  # type: ignore[arg-type]
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


def _create_verification_token(db: Session, user: User) -> str:
    settings = get_settings()
    raw_token = generate_opaque_token()
    record = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(UTC) + timedelta(hours=settings.email_verification_expire_hours),
    )
    db.add(record)
    return raw_token


def _send_verification_email(email: str, raw_token: str) -> None:
    settings = get_settings()
    verify_url = f"{settings.frontend_base_url.rstrip('/')}/verify-email?token={raw_token}"
    send_transactional_email(
        to_email=email,
        subject="Verify your PathPilot AI email address",
        body_text=(
            "Welcome to PathPilot AI! Please verify your email address "
            "to unlock your student workspace."
        ),
        action_url=verify_url,
    )


def register_student(db: Session, payload: RegisterRequest) -> User:
    """Create a new student account, initial profile, and verification token."""
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="student",  # Public registration always assigns student role
        is_verified=False,
        is_active=True,
        age_confirmed=payload.age_confirmed,
        ai_data_consent=False,
    )
    db.add(user)
    db.flush()

    profile = StudentProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        education_level=payload.education_level,
        interests=[],
        projects=[],
        experience=[],
        career_preferences={},
    )
    profile.completion_pct = calculate_completion_pct(profile, skill_count=0)
    db.add(profile)

    raw_token = _create_verification_token(db, user)
    db.commit()
    db.refresh(user)

    _send_verification_email(user.email, raw_token)
    return user


def verify_email_token(db: Session, raw_token: str) -> User:
    """Confirm email verification token and mark user verified."""
    token_hash = hash_token(raw_token.strip())
    record = db.scalar(
        select(EmailVerificationToken).where(EmailVerificationToken.token_hash == token_hash)
    )
    now = datetime.now(UTC)
    if (
        record is None
        or record.used_at is not None
        or _ensure_utc(record.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired email verification token",
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is unavailable for verification",
        )

    record.used_at = now
    user.is_verified = True
    db.commit()
    db.refresh(user)
    return user


def resend_verification_email(db: Session, email: str) -> None:
    """Re-issue an email verification token without revealing account existence."""
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == normalized_email))
    if user is None or not user.is_active or user.is_verified:
        logger.info(
            "Skipped verification resend",
            extra={
                "extra_data": {
                    "email": normalized_email,
                    "reason": (
                        "not_found"
                        if user is None
                        else ("inactive" if not user.is_active else "already_verified")
                    ),
                }
            },
        )
        return

    raw_token = _create_verification_token(db, user)
    db.commit()
    _send_verification_email(user.email, raw_token)


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Verify credentials and return active user."""
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is deactivated",
        )
    user.last_login_at = datetime.now(UTC)
    db.commit()
    db.refresh(user)
    return user


def issue_session_tokens(
    db: Session,
    user: User,
    user_agent: str | None = None,
    ip_address: str | None = None,
    family_id: uuid.UUID | None = None,
) -> tuple[str, str, int]:
    """Create JWT access token and persist hashed opaque refresh token."""
    settings = get_settings()
    raw_refresh = generate_opaque_token()
    token_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        family_id=family_id or uuid.uuid4(),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
        user_agent=user_agent[:512] if user_agent else None,
        ip_hash=hash_ip(ip_address),
    )
    db.add(token_record)
    db.commit()

    access_token = create_access_token(user.id, user.role, user.is_verified)
    return access_token, raw_refresh, settings.access_token_expire_minutes * 60


def rotate_refresh_token(
    db: Session,
    raw_refresh_token: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[User, str, str, int]:
    """Rotate a valid refresh token and revoke token family on reuse."""
    token_hash = hash_token(raw_refresh_token)
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = datetime.now(UTC)

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh session",
        )

    if record.revoked_at is not None:
        # Refresh token reuse detected — revoke entire family immediately
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == record.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session revoked due to token reuse detection",
        )

    if _ensure_utc(record.expires_at) <= now:
        record.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session expired",
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable",
        )

    record.revoked_at = now
    db.flush()
    access_token, new_refresh, expires_in = issue_session_tokens(
        db=db,
        user=user,
        user_agent=user_agent,
        ip_address=ip_address,
        family_id=record.family_id,
    )
    return user, access_token, new_refresh, expires_in


def revoke_refresh_token(db: Session, raw_refresh_token: str | None) -> None:
    """Revoke the presented refresh token if found."""
    if not raw_refresh_token:
        return
    token_hash = hash_token(raw_refresh_token)
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if record is not None and record.revoked_at is None:
        record.revoked_at = datetime.now(UTC)
        db.commit()


def request_password_reset(db: Session, email: str) -> None:
    """Create password reset token if account exists; never leak existence."""
    settings = get_settings()
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == normalized_email))
    if user is None or not user.is_active:
        logger.info(
            "Skipped password reset dispatch",
            extra={
                "extra_data": {
                    "email": normalized_email,
                    "reason": "not_found" if user is None else "inactive",
                }
            },
        )
        return

    raw_token = generate_opaque_token()
    record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(UTC) + timedelta(minutes=settings.password_reset_expire_minutes),
    )
    db.add(record)
    db.commit()

    reset_url = f"{settings.frontend_base_url.rstrip('/')}/reset-password?token={raw_token}"
    send_transactional_email(
        to_email=user.email,
        subject="Reset your PathPilot AI password",
        body_text="A password reset was requested for your PathPilot AI account.",
        action_url=reset_url,
    )


def reset_password(db: Session, raw_token: str, new_password: str) -> None:
    """Validate password reset token, update Argon2id hash, and revoke active sessions."""
    token_hash = hash_token(raw_token.strip())
    record = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )
    now = datetime.now(UTC)
    if (
        record is None
        or record.used_at is not None
        or _ensure_utc(record.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token",
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is unavailable",
        )

    user.password_hash = hash_password(new_password)
    record.used_at = now
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
