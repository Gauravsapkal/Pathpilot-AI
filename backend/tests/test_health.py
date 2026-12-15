from fastapi.testclient import TestClient

from app.api.v1 import health as health_module


def test_health_endpoint_returns_200(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["status"] == "ok"
    assert body["data"]["service"] == "PathPilot AI"
    assert body["meta"]["request_id"].startswith("req_")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_readiness_endpoint_reports_ok_when_dependencies_healthy(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(health_module, "check_database_health", lambda: (True, None))
    monkeypatch.setattr(health_module, "check_redis_health", lambda _url: (True, None))

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["status"] == "ok"
    assert body["data"]["dependencies"]["database"]["status"] == "ok"
    assert body["data"]["dependencies"]["redis"]["status"] == "ok"


def test_readiness_endpoint_returns_503_when_dependency_unavailable(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(health_module, "check_database_health", lambda: (False, "conn refused"))
    monkeypatch.setattr(health_module, "check_redis_health", lambda _url: (True, None))

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["data"]["status"] == "degraded"
    assert body["data"]["dependencies"]["database"]["status"] == "unavailable"
    assert body["data"]["dependencies"]["redis"]["status"] == "ok"


def test_cors_allows_configured_origin_and_rejects_unlisted(client: TestClient) -> None:
    allowed = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    vercel_preview = client.options(
        "/api/v1/auth/verify-email",
        headers={
            "Origin": "https://frontend-apve3896m-dyp10.vercel.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert vercel_preview.status_code == 200
    assert (
        vercel_preview.headers.get("access-control-allow-origin")
        == "https://frontend-apve3896m-dyp10.vercel.app"
    )

    blocked = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in blocked.headers


def test_not_found_uses_standard_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/nonexistent")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "HTTP_404"
    assert body["error"]["request_id"].startswith("req_")
