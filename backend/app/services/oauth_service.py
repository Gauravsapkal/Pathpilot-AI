import uuid
from datetime import UTC, datetime
from typing import Any, Literal
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_oauth_state_token,
    decode_oauth_state_token,
    generate_opaque_token,
    hash_password,
    seal_secret_token,
    unseal_secret_token,
)
from app.models.auth import OAuthConnection, User
from app.models.prep import StudentProject
from app.models.profile import StudentProfile
from app.services.profile_service import calculate_completion_pct

OAuthProvider = Literal["github", "google"]


def get_oauth_providers_status() -> dict[str, bool]:
    settings = get_settings()
    return {
        "github_enabled": bool(settings.github_client_id and settings.github_client_secret),
        "google_enabled": bool(settings.google_client_id and settings.google_client_secret),
    }


def _default_redirect_uri(provider: OAuthProvider) -> str:
    settings = get_settings()
    return f"{settings.frontend_base_url.rstrip('/')}/auth/oauth/callback?provider={provider}"


def build_authorize_url(
    provider: OAuthProvider,
    *,
    redirect_uri: str | None = None,
    link_user_id: uuid.UUID | None = None,
) -> dict[str, str]:
    """Build signed provider authorization URL and CSRF state token."""
    settings = get_settings()
    effective_redirect = (
        redirect_uri.strip()
        if redirect_uri and redirect_uri.strip()
        else _default_redirect_uri(provider)
    )
    state = create_oauth_state_token(provider, link_user_id=link_user_id)

    if provider == "github":
        if not settings.github_client_id or not settings.github_client_secret:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="GitHub OAuth is not configured on this server yet",
            )
        params = urlencode(
            {
                "client_id": settings.github_client_id,
                "redirect_uri": effective_redirect,
                "scope": "read:user user:email public_repo",
                "state": state,
            }
        )
        return {
            "provider": provider,
            "authorize_url": f"https://github.com/login/oauth/authorize?{params}",
            "state": state,
        }

    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on this server yet",
        )
    params = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": effective_redirect,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "prompt": "select_account",
            "state": state,
        }
    )
    return {
        "provider": provider,
        "authorize_url": f"https://accounts.google.com/o/oauth2/v2/auth?{params}",
        "state": state,
    }


def _fetch_github_identity(
    code: str, redirect_uri: str, http: httpx.Client
) -> dict[str, Any]:
    settings = get_settings()
    token_resp = http.post(
        "https://github.com/login/oauth/access_token",
        data={
            "client_id": settings.github_client_id,
            "client_secret": settings.github_client_secret,
            "code": code,
            "redirect_uri": redirect_uri,
        },
        headers={"Accept": "application/json"},
    )
    token_resp.raise_for_status()
    token_data = token_resp.json()
    access_token = token_data.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="GitHub OAuth token exchange failed",
        )

    auth_headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json",
    }
    user_resp = http.get("https://api.github.com/user", headers=auth_headers)
    user_resp.raise_for_status()
    profile_json = user_resp.json()

    email = profile_json.get("email")
    if not email:
        emails_resp = http.get("https://api.github.com/user/emails", headers=auth_headers)
        if emails_resp.status_code == 200:
            for entry in emails_resp.json():
                if entry.get("verified") and entry.get("primary"):
                    email = entry.get("email")
                    break
            if not email:
                for entry in emails_resp.json():
                    if entry.get("verified"):
                        email = entry.get("email")
                        break

    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not verify an email address from GitHub account",
        )

    return {
        "provider_user_id": str(profile_json["id"]),
        "provider_username": profile_json.get("login"),
        "email": str(email).strip().lower(),
        "full_name": profile_json.get("name") or profile_json.get("login") or "GitHub Student",
        "avatar_url": profile_json.get("avatar_url"),
        "access_token": access_token,
        "refresh_token": token_data.get("refresh_token"),
    }


def _fetch_google_identity(
    code: str, redirect_uri: str, http: httpx.Client
) -> dict[str, Any]:
    settings = get_settings()
    token_resp = http.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "code": code,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
        headers={"Accept": "application/json"},
    )
    token_resp.raise_for_status()
    token_data = token_resp.json()
    access_token = token_data.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google OAuth token exchange failed",
        )

    info_resp = http.get(
        "https://www.googleapis.com/oauth2/v3/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    info_resp.raise_for_status()
    info = info_resp.json()
    email = info.get("email")
    if not email or info.get("email_verified") is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google account must have a verified email address",
        )

    return {
        "provider_user_id": str(info["sub"]),
        "provider_username": None,
        "email": str(email).strip().lower(),
        "full_name": info.get("name") or str(email).split("@")[0],
        "avatar_url": info.get("picture"),
        "access_token": access_token,
        "refresh_token": token_data.get("refresh_token"),
    }


def exchange_oauth_code(
    db: Session,
    provider: OAuthProvider,
    *,
    code: str,
    state: str,
    redirect_uri: str | None = None,
    http_client: httpx.Client | None = None,
) -> User:
    """Validate OAuth CSRF state, exchange auth code, and sign in or link user cleanly."""
    try:
        state_payload = decode_oauth_state_token(state, provider)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OAuth state token",
        ) from exc

    effective_redirect = (
        redirect_uri.strip()
        if redirect_uri and redirect_uri.strip()
        else _default_redirect_uri(provider)
    )

    owns_client = http_client is None
    http = http_client or httpx.Client(timeout=15.0)
    try:
        if provider == "github":
            ident = _fetch_github_identity(code, effective_redirect, http)
        else:
            ident = _fetch_google_identity(code, effective_redirect, http)
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not communicate with {provider} OAuth provider",
        ) from exc
    finally:
        if owns_client:
            http.close()

    link_uid_raw = state_payload.get("link_user_id")
    existing_conn = db.scalar(
        select(OAuthConnection).where(
            OAuthConnection.provider == provider,
            OAuthConnection.provider_user_id == ident["provider_user_id"],
        )
    )

    user: User | None
    if link_uid_raw:
        target_uid = uuid.UUID(str(link_uid_raw))
        target_user = db.get(User, target_uid)
        if target_user is None or not target_user.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        if existing_conn is not None and existing_conn.user_id != target_user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"This {provider} account is already linked to another PathPilot user",
            )
        user = target_user
    elif existing_conn is not None:
        user = db.get(User, existing_conn.user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    else:
        user = db.scalar(select(User).where(User.email == ident["email"]))
        if user is None:
            user = User(
                email=ident["email"],
                password_hash=hash_password(generate_opaque_token()[:48]),
                role="student",
                is_verified=True,
                is_active=True,
                age_confirmed=True,
                ai_data_consent=False,
            )
            db.add(user)
            db.flush()
            profile = StudentProfile(
                user_id=user.id,
                full_name=str(ident["full_name"])[:150],
                education_level="undergraduate",
                interests=[],
                projects=[],
                experience=[],
                career_preferences={},
            )
            profile.completion_pct = calculate_completion_pct(profile, skill_count=0)
            db.add(profile)
        elif not user.is_verified:
            user.is_verified = True

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    user_conn = db.scalar(
        select(OAuthConnection).where(
            OAuthConnection.user_id == user.id,
            OAuthConnection.provider == provider,
        )
    )
    if user_conn is None:
        user_conn = OAuthConnection(
            user_id=user.id,
            provider=provider,
            provider_user_id=ident["provider_user_id"],
            provider_username=ident["provider_username"],
            email=ident["email"],
            avatar_url=ident["avatar_url"],
            access_token_encrypted=seal_secret_token(ident["access_token"]),
            refresh_token_encrypted=seal_secret_token(ident.get("refresh_token")),
        )
        db.add(user_conn)
    else:
        user_conn.provider_user_id = ident["provider_user_id"]
        user_conn.provider_username = ident["provider_username"]
        user_conn.email = ident["email"]
        user_conn.avatar_url = ident["avatar_url"]
        user_conn.access_token_encrypted = seal_secret_token(ident["access_token"])
        if ident.get("refresh_token"):
            user_conn.refresh_token_encrypted = seal_secret_token(ident["refresh_token"])

    user.last_login_at = datetime.now(UTC)
    db.commit()
    db.refresh(user)
    return user


def list_user_connections(db: Session, user: User) -> list[dict[str, Any]]:
    rows = list(
        db.scalars(
            select(OAuthConnection)
            .where(OAuthConnection.user_id == user.id)
            .order_by(OAuthConnection.connected_at.asc())
        ).all()
    )
    return [
        {
            "provider": r.provider,
            "provider_username": r.provider_username,
            "email": r.email,
            "avatar_url": r.avatar_url,
            "connected_at": r.connected_at,
        }
        for r in rows
    ]


def disconnect_oauth_provider(db: Session, user: User, provider: OAuthProvider) -> None:
    conn = db.scalar(
        select(OAuthConnection).where(
            OAuthConnection.user_id == user.id,
            OAuthConnection.provider == provider,
        )
    )
    if conn is not None:
        db.delete(conn)
        db.commit()


def fetch_github_repositories(
    db: Session,
    user: User,
    *,
    github_username: str | None = None,
    http_client: httpx.Client | None = None,
) -> list[dict[str, Any]]:
    """Fetch public (or OAuth-authorized) GitHub repositories for portfolio import."""
    conn = db.scalar(
        select(OAuthConnection).where(
            OAuthConnection.user_id == user.id,
            OAuthConnection.provider == "github",
        )
    )
    headers = {"Accept": "application/vnd.github+json"}
    token = unseal_secret_token(conn.access_token_encrypted) if conn else None
    username = (github_username or "").strip()

    if username:
        url = f"https://api.github.com/users/{username}/repos?sort=updated&per_page=20"
    elif token:
        headers["Authorization"] = f"Bearer {token}"
        url = "https://api.github.com/user/repos?sort=updated&per_page=20&type=owner"
    elif conn and conn.provider_username:
        url = f"https://api.github.com/users/{conn.provider_username}/repos?sort=updated&per_page=20"
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Connect your GitHub account or provide a GitHub username to fetch repositories",
        )

    owns_client = http_client is None
    http = http_client or httpx.Client(timeout=12.0)
    try:
        resp = http.get(url, headers=headers)
        if resp.status_code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="GitHub user not found",
            )
        resp.raise_for_status()
        repos_raw = resp.json()
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not fetch repositories from GitHub API",
        ) from exc
    finally:
        if owns_client:
            http.close()

    existing_urls = set(
        db.scalars(
            select(StudentProject.github_url).where(
                StudentProject.user_id == user.id,
                StudentProject.github_url.is_not(None),
            )
        ).all()
    )

    items: list[dict[str, Any]] = []
    for repo in repos_raw:
        if not isinstance(repo, dict):
            continue
        html_url = str(repo.get("html_url") or "")
        if not html_url:
            continue
        items.append(
            {
                "id": repo.get("id"),
                "name": str(repo.get("name") or "Repository"),
                "full_name": str(repo.get("full_name") or ""),
                "description": str(repo.get("description") or ""),
                "html_url": html_url,
                "language": repo.get("language"),
                "stargazers_count": int(repo.get("stargazers_count") or 0),
                "already_imported": html_url in existing_urls,
            }
        )
    return items


def import_github_repositories(
    db: Session,
    user: User,
    repos: list[dict[str, str | None]],
) -> list[StudentProject]:
    """Import selected GitHub repositories as portfolio-visible StudentProjects."""
    existing_urls = set(
        db.scalars(
            select(StudentProject.github_url).where(
                StudentProject.user_id == user.id,
                StudentProject.github_url.is_not(None),
            )
        ).all()
    )
    created: list[StudentProject] = []
    for repo in repos[:20]:
        url = str(repo.get("html_url") or "").strip()
        name = str(repo.get("name") or "").strip()
        if not url or not name or url in existing_urls:
            continue
        desc = str(repo.get("description") or "").strip()
        lang = str(repo.get("language") or "").strip()
        notes = f"{desc}{f' [{lang}]' if lang else ''}".strip() or None
        proj = StudentProject(
            user_id=user.id,
            title=name[:200],
            status="completed",
            github_url=url[:500],
            notes=notes,
            completed_milestones=[],
            is_portfolio_visible=True,
        )
        db.add(proj)
        existing_urls.add(url)
        created.append(proj)

    if created:
        db.commit()
        for proj in created:
            db.refresh(proj)
    return created
