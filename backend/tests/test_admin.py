from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.auth import User
from app.services.email_service import get_dev_outbox


def _verified_student(client: TestClient, email: str) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Student Target",
            "email": email,
            "password": "StrongPass123!",
            "education_level": "undergraduate",
            "age_confirmed": True,
        },
    )
    assert reg.status_code == 201
    msgs = [m for m in get_dev_outbox() if m["to"] == email]
    token = parse_qs(urlparse(msgs[-1]["action_url"]).query)["token"][0]
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    login_data = login.json()["data"]
    return {"Authorization": f"Bearer {login_data['access_token']}"}, str(login_data["user"]["id"])


def _create_super_admin(
    client: TestClient, db_session: Session, email: str = "superadmin@example.edu"
) -> dict[str, str]:
    admin = User(
        email=email,
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        is_verified=True,
        is_active=True,
        age_confirmed=True,
    )
    db_session.add(admin)
    db_session.commit()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SuperPass123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


def test_admin_rbac_analytics_content_crud_job_ops_and_immutable_audit(
    client: TestClient, db_session: Session
) -> None:
    student_headers, student_id = _verified_student(client, "admin_test_student@example.edu")
    super_headers = _create_super_admin(client, db_session)

    # 1. Students cannot access admin endpoints
    assert client.get("/api/v1/admin/analytics/overview").status_code == 401
    assert (
        client.get("/api/v1/admin/analytics/overview", headers=student_headers).status_code == 403
    )
    assert client.get("/api/v1/admin/audit-logs", headers=student_headers).status_code == 403

    # 2. Super admin promotes a student to admin -> audit log written
    promote = client.patch(
        f"/api/v1/admin/users/{student_id}/role",
        headers=super_headers,
        json={"role": "admin"},
    )
    assert promote.status_code == 200
    assert promote.json()["data"]["role"] == "admin"

    # Re-login promoted user so JWT reflects admin role
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin_test_student@example.edu", "password": "StrongPass123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['data']['access_token']}"}

    # Regular admin cannot escalate roles (super_admin only)
    assert (
        client.patch(
            f"/api/v1/admin/users/{student_id}/role",
            headers=admin_headers,
            json={"role": "student"},
        ).status_code
        == 403
    )

    # 3. Analytics & student roster
    overview = client.get("/api/v1/admin/analytics/overview", headers=admin_headers)
    assert overview.status_code == 200
    stats = overview.json()["data"]
    assert stats["total_careers"] >= 12
    assert stats["total_admins"] >= 2

    roster = client.get("/api/v1/admin/students", headers=admin_headers)
    assert roster.status_code == 200

    # 4. Content CRUD: Skill, Career, Resource, Project, Question
    sk_res = client.post(
        "/api/v1/admin/skills",
        headers=admin_headers,
        json={"name": "GraphQL", "category": "technical", "aliases": ["gql"]},
    )
    assert sk_res.status_code == 201

    car_res = client.post(
        "/api/v1/admin/careers",
        headers=admin_headers,
        json={
            "title": "Platform Security Engineer",
            "category": "security_cloud",
            "description": "Design identity, audit pipelines, and zero-trust runtime controls.",
        },
    )
    assert car_res.status_code == 201

    res_create = client.post(
        "/api/v1/admin/resources",
        headers=admin_headers,
        json={
            "title": "PostgreSQL Security Guide",
            "url": "https://www.postgresql.org/docs/current/security.html",
            "provider": "PostgreSQL Docs",
            "resource_type": "docs",
            "difficulty": "intermediate",
            "is_free": True,
        },
    )
    assert res_create.status_code == 201

    proj_create = client.post(
        "/api/v1/admin/projects",
        headers=admin_headers,
        json={
            "career_slug": "data-analyst",
            "title": "Supply Chain SLA Monitor",
            "problem_statement": "Detect warehouse fulfillment delays across regional hubs.",
            "description": "Aggregate delivery SLA metrics using SQL and Pandas dashboards.",
            "technologies": ["SQL", "Pandas"],
            "difficulty": "intermediate",
            "estimated_hours": 14,
            "milestones": ["Ingest SLA logs", "Build KPI rollup"],
        },
    )
    assert proj_create.status_code == 201

    q_create = client.post(
        "/api/v1/admin/questions",
        headers=admin_headers,
        json={
            "career_slug": "backend-developer",
            "category": "technical",
            "difficulty": "intermediate",
            "question_text": "How do you prevent race conditions during token rotation?",
            "guidance_points": ["transaction", "lock", "revoke", "family_id"],
        },
    )
    assert q_create.status_code == 201

    # 5. Job Provider Config Update + Sync Log view
    gh_patch = client.patch(
        "/api/v1/admin/job-sources/greenhouse",
        headers=admin_headers,
        json={"is_enabled": True, "config": {"board_tokens": ["gitlab"]}, "rate_limit_rpm": 45},
    )
    assert gh_patch.status_code == 200
    assert gh_patch.json()["data"]["is_enabled"] is True

    sync_logs = client.get("/api/v1/admin/job-sync-logs", headers=admin_headers)
    assert sync_logs.status_code == 200

    # 6. Audit logs verify all actions recorded & append-only (no DELETE allowed)
    audit_res = client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert audit_res.status_code == 200
    actions = {entry["action"] for entry in audit_res.json()["data"]}
    assert {
        "user.role_updated",
        "skill.created",
        "career.created",
        "resource.created",
        "project.created",
        "question.created",
        "job_source.updated",
    }.issubset(actions)
    assert client.delete("/api/v1/admin/audit-logs", headers=super_headers).status_code == 405
