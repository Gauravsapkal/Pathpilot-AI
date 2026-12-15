from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.auth import User
from app.services.email_service import get_dev_outbox


def _extract_token_from_last_email(recipient: str) -> str:
    messages = [m for m in get_dev_outbox() if m["to"] == recipient]
    assert messages, f"Expected email to {recipient}"
    url = messages[-1]["action_url"]
    return parse_qs(urlparse(url).query)["token"][0]


def _register_and_verify(
    client: TestClient, email: str, password: str = "StrongPass123", name: str = "Aarav Sharma"
) -> str:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "email": email,
            "education_level": "undergraduate",
            "password": password,
            "age_confirmed": True,
        },
    )
    assert res.status_code == 201
    token = _extract_token_from_last_email(email)
    verify_res = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verify_res.status_code == 200
    assert verify_res.json()["data"]["is_verified"] is True
    return str(res.json()["data"]["id"])


def test_registration_stores_argon2id_and_blocks_unverified_profile_access(
    client: TestClient, db_session: Session
) -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Patel",
            "email": "priya@example.edu",
            "education_level": "diploma",
            "password": "MyPassword99",
            "age_confirmed": True,
            "role": "super_admin",  # Must be ignored/never granted publicly
        },
    )
    assert res.status_code == 201
    data = res.json()["data"]
    assert data["role"] == "student"
    assert data["is_verified"] is False

    user = db_session.scalar(select(User).where(User.email == "priya@example.edu"))
    assert user is not None
    assert user.password_hash.startswith("$argon2id$")
    assert user.password_hash != "MyPassword99"

    # Login before email verification returns token with is_verified=False,
    # and protected student endpoints reject unverified access with 403.
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "priya@example.edu", "password": "MyPassword99"},
    )
    assert login_res.status_code == 200
    access_token = login_res.json()["data"]["access_token"]

    profile_res = client.get(
        "/api/v1/profiles/me", headers={"Authorization": f"Bearer {access_token}"}
    )
    assert profile_res.status_code == 403


def test_unauthenticated_requests_are_rejected(client: TestClient) -> None:
    assert client.get("/api/v1/profiles/me").status_code == 401
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/users").status_code == 401


def test_login_refresh_rotation_reuse_detection_and_logout(client: TestClient) -> None:
    _register_and_verify(client, "student1@example.edu")

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "student1@example.edu", "password": "StrongPass123"},
    )
    assert login_res.status_code == 200
    first_cookie = login_res.cookies.get("pathpilot_refresh")
    assert first_cookie is not None

    # Rotate refresh token
    refresh_res = client.post("/api/v1/auth/refresh")
    assert refresh_res.status_code == 200
    second_cookie = refresh_res.cookies.get("pathpilot_refresh")
    assert second_cookie is not None
    assert second_cookie != first_cookie

    # Reuse the old (revoked) first_cookie -> must trigger family revocation and 401
    client.cookies.set("pathpilot_refresh", first_cookie)
    reuse_res = client.post("/api/v1/auth/refresh")
    assert reuse_res.status_code == 401

    # Now even second_cookie is revoked because family was invalidated
    client.cookies.set("pathpilot_refresh", second_cookie)
    after_revocation = client.post("/api/v1/auth/refresh")
    assert after_revocation.status_code == 401

    # Re-login and logout cleanly
    login2 = client.post(
        "/api/v1/auth/login",
        json={"email": "student1@example.edu", "password": "StrongPass123"},
    )
    assert login2.status_code == 200
    logout_res = client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_password_reset_workflow_revokes_existing_sessions(client: TestClient) -> None:
    _register_and_verify(client, "reset@example.edu", password="OldPassword1")
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.edu", "password": "OldPassword1"},
    )
    assert login_res.status_code == 200

    forgot_res = client.post(
        "/api/v1/auth/forgot-password", json={"email": "reset@example.edu"}
    )
    assert forgot_res.status_code == 200
    reset_token = _extract_token_from_last_email("reset@example.edu")

    reset_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": f"  {reset_token}\n", "new_password": "NewPassword9"},
    )
    assert reset_res.status_code == 200

    # Prior refresh session must be revoked
    assert client.post("/api/v1/auth/refresh").status_code == 401
    # Old password fails, new password succeeds
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.edu", "password": "OldPassword1"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.edu", "password": "NewPassword9"},
        ).status_code
        == 200
    )


def test_profile_update_completion_and_cross_student_isolation(client: TestClient) -> None:
    _register_and_verify(client, "alice@example.edu", name="Alice")
    bob_id = _register_and_verify(client, "bob@example.edu", name="Bob")

    alice_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.edu", "password": "StrongPass123"},
    )
    alice_token = alice_login.json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {alice_token}"}

    initial_profile = client.get("/api/v1/profiles/me", headers=headers)
    assert initial_profile.status_code == 200
    assert initial_profile.json()["data"]["completion_pct"] == 20

    update_res = client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "full_name": "Alice Verma",
            "education_level": "undergraduate",
            "institution": "NIT Pune",
            "branch": "Computer Science",
            "graduation_year": 2027,
            "location": "Pune, India",
            "skills": [
                {"name": "Python", "proficiency": "intermediate", "years_experience": 1.5},
                {"name": "SQL", "proficiency": "beginner"},
            ],
            "interests": ["Data Analytics", "Backend Engineering"],
            "projects": [{"title": "Career Tracker", "description": "FastAPI app"}],
            "experience": [],
            "career_preferences": {
                "target_roles": ["Data Analyst"],
                "work_modes": ["remote", "hybrid"],
                "preferred_locations": ["Pune", "Bengaluru"],
                "weekly_study_hours": 12,
            },
        },
    )
    assert update_res.status_code == 200
    updated = update_res.json()["data"]
    assert updated["completion_pct"] == 100
    assert len(updated["skills"]) == 2

    # Student Alice cannot view Student Bob's profile
    forbidden_res = client.get(f"/api/v1/profiles/{bob_id}", headers=headers)
    assert forbidden_res.status_code == 403


def test_server_side_rbac_and_super_admin_role_management(
    client: TestClient, db_session: Session
) -> None:
    student_id = _register_and_verify(client, "stu@example.edu")
    student_login = client.post(
        "/api/v1/auth/login", json={"email": "stu@example.edu", "password": "StrongPass123"}
    )
    student_headers = {"Authorization": f"Bearer {student_login.json()['data']['access_token']}"}

    assert client.get("/api/v1/users", headers=student_headers).status_code == 403
    assert (
        client.patch(
            f"/api/v1/users/{student_id}/role",
            headers=student_headers,
            json={"role": "admin"},
        ).status_code
        == 403
    )

    super_admin = User(
        email="root@pathpilot.dev",
        password_hash=hash_password("RootAdminPass123"),
        role="super_admin",
        is_verified=True,
        is_active=True,
        age_confirmed=True,
    )
    db_session.add(super_admin)
    db_session.commit()

    sa_login = client.post(
        "/api/v1/auth/login",
        json={"email": "root@pathpilot.dev", "password": "RootAdminPass123"},
    )
    sa_headers = {"Authorization": f"Bearer {sa_login.json()['data']['access_token']}"}

    list_res = client.get("/api/v1/users", headers=sa_headers)
    assert list_res.status_code == 200
    assert len(list_res.json()["data"]) >= 2

    promote_res = client.patch(
        f"/api/v1/users/{student_id}/role",
        headers=sa_headers,
        json={"role": "admin"},
    )
    assert promote_res.status_code == 200
    assert promote_res.json()["data"]["role"] == "admin"


def test_login_rate_limiting_enforced(client: TestClient) -> None:
    for _ in range(10):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.edu", "password": "WrongPassword1"},
        )
        assert res.status_code == 401

    throttled = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.edu", "password": "WrongPassword1"},
    )
    assert throttled.status_code == 429
