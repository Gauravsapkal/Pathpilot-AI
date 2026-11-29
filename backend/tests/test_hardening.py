import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import SafeJsonFormatter


def test_production_safety_rejects_default_or_short_secrets() -> None:
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        Settings(
            app_env="production",
            secret_key="dev-secret-key-change-in-production-min-32",
            jwt_secret_key="a" * 40,
        ).validate_production_safety()

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        Settings(
            app_env="production",
            secret_key="x" * 40,
            jwt_secret_key="short",
        ).validate_production_safety()

    # Strong secrets pass cleanly
    Settings(
        app_env="production",
        secret_key="prod-secret-" + ("a" * 32),
        jwt_secret_key="prod-jwt-" + ("b" * 32),
    ).validate_production_safety()


def test_security_headers_and_auth_no_store(client: TestClient) -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in health.headers["permissions-policy"]

    auth_probe = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.edu", "password": "WrongPassword123!"},
    )
    assert auth_probe.status_code == 401
    assert auth_probe.headers.get("cache-control") == "no-store"


def test_safe_json_logger_redacts_sensitive_fields() -> None:
    import logging

    formatter = SafeJsonFormatter()
    record = logging.LogRecord(
        name="pathpilot.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Testing redaction",
        args=(),
        exc_info=None,
    )
    record.extra_data = {  # type: ignore[attr-defined]
        "password": "my-secret-password",
        "gemini_api_key": "AIzaSySecret",
        "path": "/api/v1/health",
    }
    output = formatter.format(record)
    assert "my-secret-password" not in output
    assert "AIzaSySecret" not in output
    assert "[REDACTED]" in output
    assert "/api/v1/health" in output


def test_database_url_normalizes_paas_postgres_schemes() -> None:
    s1 = Settings(database_url="postgres://user:pass@host:5432/db")
    s2 = Settings(database_url="postgresql://user:pass@host:5432/db")
    s3 = Settings(database_url="postgresql+psycopg://user:pass@host:5432/db")
    assert s1.database_url == "postgresql+psycopg://user:pass@host:5432/db"
    assert s2.database_url == "postgresql+psycopg://user:pass@host:5432/db"
    assert s3.database_url == "postgresql+psycopg://user:pass@host:5432/db"
