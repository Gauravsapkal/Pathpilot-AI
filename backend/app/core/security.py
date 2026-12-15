import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings

_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if len(plain_password) > 128:
        raise ValueError("Password exceeds maximum allowed length")
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    if not plain_password or len(plain_password) > 128:
        return False
    try:
        return bool(_password_hasher.verify(password_hash, plain_password))
    except (VerifyMismatchError, ValueError):
        return False


def generate_opaque_token() -> str:
    """Generate a high-entropy URL-safe opaque token."""
    return secrets.token_urlsafe(48)


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of an opaque token for database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_ip(ip_address: str | None) -> str | None:
    """Hash client IP with server secret key for privacy-preserving audit trails."""
    if not ip_address:
        return None
    settings = get_settings()
    salted = f"{settings.secret_key}:{ip_address}"
    return hashlib.sha256(salted.encode("utf-8")).hexdigest()


def create_access_token(user_id: uuid.UUID, role: str, is_verified: bool) -> str:
    """Create a short-lived signed JWT access token."""
    settings = get_settings()
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "verified": is_verified,
        "type": "access",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return str(jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm))


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "role", "exp", "iat", "type"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return dict(payload)


def _derive_cipher_key() -> bytes:
    settings = get_settings()
    return hashlib.sha256(f"pathpilot-oauth:{settings.secret_key}".encode()).digest()


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    blocks: list[bytes] = []
    counter = 0
    while sum(len(b) for b in blocks) < length:
        blocks.append(hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest())
        counter += 1
    return b"".join(blocks)[:length]


def seal_secret_token(plaintext: str | None) -> str | None:
    """Encrypt an OAuth credential at rest with nonce + HMAC-SHA256 integrity."""
    if not plaintext:
        return None
    key = _derive_cipher_key()
    nonce = secrets.token_bytes(16)
    data = plaintext.encode("utf-8")
    stream = _keystream(key, nonce, len(data))
    ciphertext = bytes(a ^ b for a, b in zip(data, stream, strict=True))
    tag = hmac.digest(key, nonce + ciphertext, hashlib.sha256)
    return base64.urlsafe_b64encode(nonce + tag + ciphertext).decode("ascii")


def unseal_secret_token(sealed: str | None) -> str | None:
    """Decrypt and authenticate a stored OAuth credential."""
    if not sealed:
        return None
    try:
        raw = base64.urlsafe_b64decode(sealed.encode("ascii"))
    except Exception:
        return None
    if len(raw) < 48:
        return None
    nonce, tag, ciphertext = raw[:16], raw[16:48], raw[48:]
    key = _derive_cipher_key()
    expected = hmac.digest(key, nonce + ciphertext, hashlib.sha256)
    if not hmac.compare_digest(tag, expected):
        return None
    stream = _keystream(key, nonce, len(ciphertext))
    return bytes(a ^ b for a, b in zip(ciphertext, stream, strict=True)).decode("utf-8")


def create_oauth_state_token(
    provider: str, *, link_user_id: uuid.UUID | None = None
) -> str:
    """Create a short-lived signed JWT CSRF state token for OAuth flows."""
    settings = get_settings()
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=10)
    payload: dict[str, Any] = {
        "provider": provider,
        "link_user_id": str(link_user_id) if link_user_id else None,
        "nonce": secrets.token_urlsafe(12),
        "type": "oauth_state",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return str(jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm))


def decode_oauth_state_token(token: str, expected_provider: str) -> dict[str, Any]:
    """Validate an OAuth CSRF state token and ensure provider consistency."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["provider", "exp", "type"]},
    )
    if payload.get("type") != "oauth_state" or payload.get("provider") != expected_provider:
        raise jwt.InvalidTokenError("Invalid OAuth state")
    return dict(payload)
