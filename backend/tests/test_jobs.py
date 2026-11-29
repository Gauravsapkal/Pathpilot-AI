from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.integrations.jobs.normalizer import sanitize_html, validate_apply_url
from app.integrations.jobs.registry import get_job_adapter
from app.models.job import Job, JobSource, JobSyncLog
from app.services.career_seed import ensure_default_careers
from app.services.email_service import get_dev_outbox
from app.services.job_sync_service import ensure_default_job_sources, sync_job_source


def _register_verify_and_login(
    client: TestClient, email: str, password: str = "StrongPass123!"
) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Job Tester",
            "email": email,
            "password": password,
            "education_level": "undergraduate",
            "age_confirmed": True,
        },
    )
    assert reg.status_code == 201
    msgs = [m for m in get_dev_outbox() if m["to"] == email]
    token = parse_qs(urlparse(msgs[-1]["action_url"]).query)["token"][0]
    ver = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert ver.status_code == 200
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return str(login.json()["data"]["access_token"])


def test_html_sanitizer_and_url_validator() -> None:
    dirty = (
        "<p>Build <strong>Python</strong> &amp; SQL pipelines</p>"
        "<script>alert('xss')</script><iframe src='https://evil.test'></iframe>"
        "<ul><li>Work with Pandas</li></ul>"
    )
    cleaned = sanitize_html(dirty)
    assert "Python" in cleaned
    assert "Work with Pandas" in cleaned
    assert "script" not in cleaned.lower()
    assert "alert" not in cleaned.lower()
    assert "iframe" not in cleaned.lower()

    assert validate_apply_url("https://boards.greenhouse.io/acme/jobs/123") is not None
    assert validate_apply_url("javascript:alert(1)") is None
    assert validate_apply_url("data:text/html,hi") is None


def test_provider_adapters_sync_dedup_expiry_and_backoff(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    ensure_default_careers(db_session)
    ensure_default_job_sources(db_session)

    now_ts = int(datetime.now(UTC).timestamp())
    expired_ts = int((datetime.now(UTC) - timedelta(days=2)).timestamp())
    attempts = {"count": 0}

    def _mock_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "himalayas.app" in url:
            attempts["count"] += 1
            if attempts["count"] == 1:
                return httpx.Response(429, headers={"Retry-After": "0"})
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "guid": "him-1",
                            "title": "Junior Python & SQL Analyst",
                            "companyName": "Acme Data",
                            "locationRestrictions": ["India"],
                            "employmentType": "Full Time",
                            "seniority": ["Entry-level"],
                            "categories": ["Data", "Python"],
                            "description": (
                                "<p>Use Python, SQL and Pandas.<script>bad()</script></p>"
                            ),
                            "minSalary": 700000,
                            "maxSalary": 950000,
                            "currency": "INR",
                            "pubDate": now_ts,
                            "expiryDate": now_ts + 864000,
                            "applicationLink": "https://himalayas.app/jobs/acme-python-sql",
                        },
                        {
                            "guid": "him-expired",
                            "title": "Expired Role",
                            "companyName": "Old Corp",
                            "locationRestrictions": [],
                            "employmentType": "Full Time",
                            "seniority": ["Entry-level"],
                            "description": "<p>Expired</p>",
                            "pubDate": now_ts - 864000,
                            "expiryDate": expired_ts,
                            "applicationLink": "https://himalayas.app/jobs/expired",
                        },
                        {
                            "guid": "him-bad-url",
                            "title": "Unsafe URL Role",
                            "companyName": "Bad Corp",
                            "applicationLink": "javascript:alert(1)",
                        },
                    ]
                },
            )
        if "greenhouse.io" in url:
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 9001,
                            "title": "Junior Python & SQL Analyst",
                            "company_name": "Acme Data",
                            "location": {"name": "Remote (India)"},
                            "absolute_url": "https://boards.greenhouse.io/acmedata/jobs/9001",
                            "content": "<p>Duplicate role on Greenhouse</p>",
                            "updated_at": datetime.now(UTC).isoformat(),
                        },
                        {
                            "id": 9002,
                            "title": "Frontend React Intern",
                            "company_name": "Acme Data",
                            "location": {"name": "Bengaluru, India (Hybrid)"},
                            "absolute_url": "https://boards.greenhouse.io/acmedata/jobs/9002",
                            "content": "<p>Build React and TypeScript interfaces.</p>",
                            "updated_at": datetime.now(UTC).isoformat(),
                        },
                    ]
                },
            )
        if "api.lever.co" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "lev-1",
                        "text": "DevOps Docker Intern",
                        "categories": {
                            "location": "Remote",
                            "commitment": "Internship",
                            "team": "Platform",
                        },
                        "workplaceType": "remote",
                        "description": "<p>Learn Docker and Linux CI/CD.</p>",
                        "hostedUrl": "https://jobs.lever.co/cloudlabs/lev-1",
                        "createdAt": now_ts * 1000,
                    }
                ],
            )
        if "api.adzuna.com" in url:
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "adz-1",
                            "title": "Fresher Data Analyst",
                            "company": {"display_name": "FinTech India"},
                            "location": {"display_name": "Pune, Maharashtra"},
                            "redirect_url": "https://www.adzuna.in/details/adz-1",
                            "description": "Excel, SQL and Tableau reporting",
                            "salary_min": 500000,
                            "salary_max": 700000,
                            "created": datetime.now(UTC).isoformat(),
                            "contract_time": "full_time",
                        }
                    ]
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(_mock_handler)
    with httpx.Client(transport=transport) as mock_client:
        # Patch retry backoff to 0 for fast deterministic unit testing
        monkeypatch.setattr(
            "app.integrations.jobs.base.BaseJobAdapter.retry_backoff_seconds", 0.0
        )

        # 1. Himalayas sync (exercises 429 retry + expiry deactivation + XSS url/script filtering)
        him_log = sync_job_source(db_session, "himalayas", client=mock_client)
        assert him_log.status == "success"
        assert him_log.fetched_count == 2  # javascript: role skipped during normalization
        assert him_log.inserted_count == 2
        assert him_log.expired_count == 1  # him-expired deactivated immediately
        assert attempts["count"] == 2

        # Re-sync Himalayas -> updates existing without duplicating
        him_log_2 = sync_job_source(db_session, "himalayas", client=mock_client)
        assert him_log_2.inserted_count == 0
        assert him_log_2.updated_count == 2

        # 2. Greenhouse sync -> deduplicates Acme Data "Junior Python & SQL Analyst" cross-source!
        gh_source = db_session.scalar(
            select(JobSource).where(JobSource.provider_key == "greenhouse")
        )
        assert gh_source is not None
        gh_source.is_enabled = True
        gh_source.config = {"board_tokens": ["acmedata"]}
        db_session.commit()

        gh_log = sync_job_source(db_session, "greenhouse", client=mock_client)
        assert gh_log.status == "success"
        assert gh_log.fetched_count == 2
        assert gh_log.inserted_count == 1  # only Frontend React Intern inserted

        # 3. Lever sync
        lever_source = db_session.scalar(
            select(JobSource).where(JobSource.provider_key == "lever")
        )
        assert lever_source is not None
        lever_source.is_enabled = True
        lever_source.config = {"company_slugs": ["cloudlabs"]}
        db_session.commit()
        lever_log = sync_job_source(db_session, "lever", client=mock_client)
        assert lever_log.status == "success"
        assert lever_log.inserted_count == 1

        # 4. Adzuna disabled by default fails safely when keys absent, works when configured
        adzuna_adapter = get_job_adapter("adzuna")
        assert adzuna_adapter.provider_key == "adzuna"
        monkeypatch.setenv("ADZUNA_APP_ID", "demo-app")
        monkeypatch.setenv("ADZUNA_APP_KEY", "demo-key")
        get_settings.cache_clear()
        adz_log = sync_job_source(db_session, "adzuna", client=mock_client, force=True)
        assert adz_log.status == "success"
        assert adz_log.inserted_count == 1
        get_settings.cache_clear()

    active_jobs = list(db_session.scalars(select(Job).where(Job.is_active.is_(True))).all())
    assert len(active_jobs) == 4  # him-1 + gh-intern + lever-1 + adz-1
    logs = list(db_session.scalars(select(JobSyncLog)).all())
    assert len(logs) >= 4


def test_job_search_matching_saved_applications_alerts_and_websocket(
    client: TestClient, db_session: Session
) -> None:
    ensure_default_careers(db_session)
    sources = ensure_default_job_sources(db_session)
    himalayas = next(s for s in sources if s.provider_key == "himalayas")

    job1 = Job(
        source_id=himalayas.id,
        external_job_id="ext-py-1",
        dedup_hash="hash-1",
        title="Python & SQL Data Intern",
        company="MetricFlow",
        location="Remote (India)",
        country="India",
        remote_type="remote",
        employment_type="internship",
        experience_level="internship",
        description_sanitized="Analyze product metrics using Python, SQL, and Pandas.",
        required_skills=["Python", "SQL", "Pandas"],
        salary_min=25000.0,
        salary_max=40000.0,
        salary_currency="INR",
        posted_at=datetime.now(UTC),
        apply_url="https://himalayas.app/jobs/metricflow-intern",
        last_verified_at=datetime.now(UTC),
        is_active=True,
    )
    job2 = Job(
        source_id=himalayas.id,
        external_job_id="ext-react-2",
        dedup_hash="hash-2",
        title="Frontend React Developer",
        company="PixelCraft",
        location="Bengaluru, India",
        country="India",
        remote_type="hybrid",
        employment_type="full_time",
        experience_level="entry",
        description_sanitized="Build accessible React & TypeScript interfaces.",
        required_skills=["React", "TypeScript"],
        posted_at=datetime.now(UTC) - timedelta(hours=2),
        apply_url="https://himalayas.app/jobs/pixelcraft-fe",
        last_verified_at=datetime.now(UTC),
        is_active=True,
    )
    db_session.add_all([job1, job2])
    db_session.commit()

    # Unauthenticated access rejected
    assert client.get("/api/v1/jobs").status_code == 401

    token_a = _register_verify_and_login(client, "jobstudent_a@example.edu")
    token_b = _register_verify_and_login(client, "jobstudent_b@example.edu")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Populate student A's skills -> job1 should score higher than job2
    put_prof = client.put(
        "/api/v1/profiles/me",
        headers=headers_a,
        json={
            "full_name": "Job Tester",
            "education_level": "undergraduate",
            "skills": [
                {"name": "Python", "proficiency": "intermediate"},
                {"name": "SQL", "proficiency": "advanced"},
            ],
            "career_preferences": {"work_mode": "remote"},
        },
    )
    assert put_prof.status_code == 200

    unfiltered = client.get("/api/v1/jobs?sort=match", headers=headers_a)
    assert unfiltered.status_code == 200
    all_items = unfiltered.json()["data"]["items"]
    assert len(all_items) == 2
    assert all_items[0]["id"] == str(job1.id)
    assert all_items[0]["match_score"] > all_items[1]["match_score"]

    search_res = client.get(
        "/api/v1/jobs?sort=match&remote_type=remote&employment_type=internship",
        headers=headers_a,
    )
    assert search_res.status_code == 200
    items = search_res.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["id"] == str(job1.id)
    assert items[0]["match_score"] >= 70
    assert "Python" in items[0]["matched_skills"]

    # Job detail records view and exposes explainability + apply_url
    detail_res = client.get(f"/api/v1/jobs/{job1.id}", headers=headers_a)
    assert detail_res.status_code == 200
    detail = detail_res.json()["data"]
    assert detail["apply_url"] == "https://himalayas.app/jobs/metricflow-intern"
    assert "Pandas" in detail["match_breakdown"]["missing_skills"]

    # Save & unsave
    assert client.post(f"/api/v1/jobs/{job1.id}/save", headers=headers_a).status_code == 200
    saved_list = client.get("/api/v1/jobs/saved", headers=headers_a)
    assert saved_list.status_code == 200
    assert len(saved_list.json()["data"]) == 1

    assert client.delete(f"/api/v1/jobs/{job1.id}/save", headers=headers_a).status_code == 200
    assert len(client.get("/api/v1/jobs/saved", headers=headers_a).json()["data"]) == 0

    # WebSocket rejects invalid token and delivers live update when application is tracked
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws/updates?token=bad-token"):
            pass

    with client.websocket_connect(f"/api/v1/ws/updates?token={token_a}") as ws:
        connected_msg = ws.receive_json()
        assert connected_msg["type"] == "connected"
        ws.send_text("ping")
        assert ws.receive_json()["type"] == "pong"

        app_create = client.post(
            "/api/v1/applications",
            headers=headers_a,
            json={"job_id": str(job1.id), "status": "applied", "notes": "Applied via portal"},
        )
        assert app_create.status_code == 200
        app_id = app_create.json()["data"]["id"]

        ws_event = ws.receive_json()
        assert ws_event["type"] == "application_updated"
        assert ws_event["status"] == "applied"

    # Cross-user ownership checks on applications & alerts
    assert (
        client.patch(
            f"/api/v1/applications/{app_id}",
            headers=headers_b,
            json={"status": "offer"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/applications/{app_id}",
            headers=headers_a,
            json={"status": "interviewing", "notes": "Round 1 scheduled"},
        ).json()["data"]["status"]
        == "interviewing"
    )

    alert_create = client.post(
        "/api/v1/job-alerts",
        headers=headers_a,
        json={"keywords": "Python Data", "remote_type": "remote", "frequency": "daily"},
    )
    assert alert_create.status_code == 201
    alert_id = alert_create.json()["data"]["id"]
    assert client.delete(f"/api/v1/job-alerts/{alert_id}", headers=headers_b).status_code == 403
    assert client.delete(f"/api/v1/job-alerts/{alert_id}", headers=headers_a).status_code == 204
