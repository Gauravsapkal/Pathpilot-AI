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


def test_resend_email_transport_dispatches_via_https(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services import email_service

    captured: dict[str, object] = {}

    class _DummyResponse:
        status_code = 200

    def _fake_post(url: str, **kwargs: object) -> _DummyResponse:
        captured["url"] = url
        captured["kwargs"] = kwargs
        return _DummyResponse()

    monkeypatch.setattr(
        email_service,
        "get_settings",
        lambda: Settings(
            email_transport="resend",
            resend_api_key="re_test_123",
            email_from="noreply@pathpilot.local",
        ),
    )
    monkeypatch.setattr(email_service.httpx, "post", _fake_post)

    email_service.send_transactional_email(
        "student@example.edu",
        "Verify",
        "Click below",
        "https://example.com/verify?token=abc",
    )
    assert captured["url"] == "https://api.resend.com/emails"
    sent_json = captured["kwargs"]["json"]  # type: ignore[index]
    assert sent_json["to"] == ["student@example.edu"]


def test_brevo_email_transport_dispatches_via_https(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services import email_service

    captured: dict[str, object] = {}

    class _DummyResponse:
        status_code = 201

    def _fake_post(url: str, **kwargs: object) -> _DummyResponse:
        captured["url"] = url
        captured["kwargs"] = kwargs
        return _DummyResponse()

    monkeypatch.setattr(
        email_service,
        "get_settings",
        lambda: Settings(
            email_transport="brevo",
            brevo_api_key="xkeysib-test-123",
            email_from="gauravsapkal6264@gmail.com",
        ),
    )
    monkeypatch.setattr(email_service.httpx, "post", _fake_post)

    email_service.send_transactional_email(
        "otherstudent@example.edu",
        "Verify",
        "Click below",
        "https://example.com/verify?token=xyz",
    )
    assert captured["url"] == "https://api.brevo.com/v3/smtp/email"
    sent_json = captured["kwargs"]["json"]  # type: ignore[index]
    assert sent_json["to"] == [{"email": "otherstudent@example.edu"}]
    assert "htmlContent" in sent_json


def test_brevo_falls_back_to_resend_when_brevo_returns_401(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import email_service

    calls: list[str] = []

    class _Resp:
        def __init__(self, status_code: int, text: str = "") -> None:
            self.status_code = status_code
            self.text = text

    def _fake_post(url: str, **kwargs: object) -> _Resp:
        calls.append(url)
        if "brevo.com" in url:
            return _Resp(401, '{"message":"unrecognised IP"}')
        if "resend.com" in url:
            sender = kwargs["json"]["from"]  # type: ignore[index]
            if sender.endswith("@gmail.com"):
                return _Resp(403, "gmail.com domain is not verified")
            return _Resp(200, '{"id":"ok"}')
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(
        email_service,
        "get_settings",
        lambda: Settings(
            email_transport="brevo",
            brevo_api_key="xkeysib-test",
            resend_api_key="re_test",
            email_from="owner@gmail.com",
        ),
    )
    monkeypatch.setattr(email_service.httpx, "post", _fake_post)

    dispatched = email_service.send_transactional_email(
        "student@example.edu",
        "Reset password",
        "Use the link",
        "https://pathpilotai-v1.vercel.app/reset-password?token=abc",
    )
    assert dispatched is True
    assert calls == [
        "https://api.brevo.com/v3/smtp/email",
        "https://api.resend.com/emails",
    ]
