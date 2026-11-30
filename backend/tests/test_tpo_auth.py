from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.core.deps import require_approved_tpo
from app.main import app
from app.models.tpo import TPOProfile
from app.services.email_service import get_dev_outbox


def _extract_latest_token(recipient_email: str) -> str:
    matches = [
        item for item in get_dev_outbox() if item["to"].lower() == recipient_email.lower()
    ]
    assert matches, f"No email captured for {recipient_email}"
    parsed = urlparse(matches[-1]["action_url"])
    return parse_qs(parsed.query)["token"][0]


def test_tpo_registration_verification_login_rbac_and_isolation(client: TestClient) -> None:
    # 1. Ordinary student registration cannot self-assign TPO role even if injected
    student_reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Student One",
            "email": "student1@example.edu",
            "education_level": "undergraduate",
            "password": "StudentPass123!",
            "age_confirmed": True,
            "role": "tpo",
        },
    )
    assert student_reg.status_code == 201
    assert student_reg.json()["data"]["role"] == "student"

    # Student cannot log in via dedicated TPO login portal
    student_tpo_login = client.post(
        "/api/v1/tpo/auth/login",
        json={"email": "student1@example.edu", "password": "StudentPass123!"},
    )
    assert student_tpo_login.status_code == 403

    # 2. TPO registers via dedicated TPO endpoint -> starts unverified & pending approval
    tpo_reg = client.post(
        "/api/v1/tpo/auth/register",
        json={
            "full_name": "Dr. Meera Kulkarni",
            "official_email": "meera.tpo@mitpune.edu",
            "institution_name": "MIT Academy of Engineering",
            "department": "Training & Placement Cell",
            "designation": "Chief Placement Officer",
            "contact_number": "+91 98220 11223",
            "password": "TpoStrongPass123!",
        },
    )
    assert tpo_reg.status_code == 201
    tpo_data = tpo_reg.json()["data"]
    assert tpo_data["role"] == "tpo"
    assert tpo_data["is_verified"] is False
    assert tpo_data["tpo_approval_status"] == "pending"

    # Verify email ownership
    token = _extract_latest_token("meera.tpo@mitpune.edu")
    verify_res = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verify_res.status_code == 200
    assert verify_res.json()["data"]["is_verified"] is True

    # 3. TPO signs in via dedicated TPO login endpoint -> gets access token & refresh cookie
    tpo_login = client.post(
        "/api/v1/tpo/auth/login",
        json={"email": "meera.tpo@mitpune.edu", "password": "TpoStrongPass123!"},
    )
    assert tpo_login.status_code == 200
    login_payload = tpo_login.json()["data"]
    assert login_payload["user"]["role"] == "tpo"
    assert login_payload["user"]["tpo_approval_status"] == "pending"
    tpo_headers = {"Authorization": f"Bearer {login_payload['access_token']}"}

    # TPO reads and updates own profile
    profile_res = client.get("/api/v1/tpo/profile/me", headers=tpo_headers)
    assert profile_res.status_code == 200
    assert profile_res.json()["data"]["institution_name"] == "MIT Academy of Engineering"

    patch_res = client.patch(
        "/api/v1/tpo/profile/me",
        headers=tpo_headers,
        json={
            "full_name": "Dr. Meera Kulkarni",
            "institution_name": "MIT Academy of Engineering, Alandi",
            "department": "Central Placement Office",
            "designation": "Head of Placements",
            "contact_number": "+91 98220 11224",
        },
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["designation"] == "Head of Placements"

    # 4. TPO is NEVER treated as admin and cannot touch student-only or admin-only routes
    assert client.get("/api/v1/admin/analytics/overview", headers=tpo_headers).status_code == 403
    assert client.get("/api/v1/admin/tpos", headers=tpo_headers).status_code == 403

    # Shared refresh rotation and password reset work for TPO sessions
    refresh_res = client.post("/api/v1/auth/refresh")
    assert refresh_res.status_code == 200
    assert refresh_res.json()["data"]["user"]["role"] == "tpo"

    forgot_res = client.post(
        "/api/v1/auth/forgot-password", json={"email": "meera.tpo@mitpune.edu"}
    )
    assert forgot_res.status_code == 200
    reset_token = _extract_latest_token("meera.tpo@mitpune.edu")
    reset_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "TpoUpdatedPass456!"},
    )
    assert reset_res.status_code == 200

    # Login with updated password succeeds
    tpo_relogin = client.post(
        "/api/v1/tpo/auth/login",
        json={"email": "meera.tpo@mitpune.edu", "password": "TpoUpdatedPass456!"},
    )
    assert tpo_relogin.status_code == 200


def test_admin_tpo_approval_invite_and_approved_guard(client: TestClient, db_session) -> None:
    from fastapi import Depends

    from app.core.security import hash_password
    from app.models.auth import User

    # Temporary route probe exercising require_approved_tpo dependency directly
    @app.get("/api/v1/tpo/_approved-probe")
    def _approved_probe(
        profile: TPOProfile = Depends(require_approved_tpo),
    ) -> dict[str, str]:
        return {"institution": profile.institution_name}

    try:
        admin_user = User(
            email="admin_tpo_ops@pathpilot.edu",
            password_hash=hash_password("AdminPass123!"),
            role="admin",
            is_verified=True,
            is_active=True,
            age_confirmed=True,
        )
        db_session.add(admin_user)
        db_session.commit()

        # Register pending TPO
        reg = client.post(
            "/api/v1/tpo/auth/register",
            json={
                "full_name": "Prof. Arjun Nair",
                "official_email": "arjun.tpo@nitk.edu",
                "institution_name": "NITK Surathkal",
                "department": "Career Development Centre",
                "designation": "Placement Coordinator",
                "contact_number": "+91 98450 55667",
                "password": "TpoPassword123!",
            },
        )
        assert reg.status_code == 201
        token = _extract_latest_token("arjun.tpo@nitk.edu")
        client.post("/api/v1/auth/verify-email", json={"token": token})

        tpo_login = client.post(
            "/api/v1/tpo/auth/login",
            json={"email": "arjun.tpo@nitk.edu", "password": "TpoPassword123!"},
        )
        tpo_headers = {"Authorization": f"Bearer {tpo_login.json()['data']['access_token']}"}

        # Pending TPO blocked by require_approved_tpo
        assert client.get("/api/v1/tpo/_approved-probe", headers=tpo_headers).status_code == 403

        # Admin lists and approves TPO
        admin_login = client.post(
            "/api/v1/auth/login",
            json={"email": "admin_tpo_ops@pathpilot.edu", "password": "AdminPass123!"},
        )
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['data']['access_token']}"}

        tpos_res = client.get("/api/v1/admin/tpos?approval_status=pending", headers=admin_headers)
        assert tpos_res.status_code == 200
        assert len(tpos_res.json()["data"]) == 1
        tpo_id = tpos_res.json()["data"][0]["id"]

        approve_res = client.patch(
            f"/api/v1/admin/tpos/{tpo_id}/approval",
            headers=admin_headers,
            json={"approval_status": "approved"},
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["data"]["approval_status"] == "approved"

        # Approved TPO now passes require_approved_tpo guard
        probe_ok = client.get("/api/v1/tpo/_approved-probe", headers=tpo_headers)
        assert probe_ok.status_code == 200
        assert probe_ok.json()["institution"] == "NITK Surathkal"

        # Admin invites a pre-approved TPO account
        invite_res = client.post(
            "/api/v1/admin/tpos/invite",
            headers=admin_headers,
            json={
                "full_name": "Kavita Deshmukh",
                "official_email": "kavita.tpo@coep.edu",
                "institution_name": "COEP Technological University",
                "department": "TPO Office",
                "designation": "Training Officer",
                "contact_number": "+91 98111 22334",
                "temporary_password": "InvitedTpoPass123!",
            },
        )
        assert invite_res.status_code == 201
        assert invite_res.json()["data"]["approval_status"] == "approved"
        assert invite_res.json()["data"]["is_verified"] is True

        # Check audit trail recorded approval and invite
        audits = client.get("/api/v1/admin/audit-logs", headers=admin_headers).json()["data"]
        actions = [entry["action"] for entry in audits]
        assert "tpo.approval_updated" in actions
        assert "tpo.invited" in actions
    finally:
        # Clean temporary probe route from FastAPI app
        probe_path = "/api/v1/tpo/_approved-probe"
        app.router.routes = [
            r for r in app.router.routes if getattr(r, "path", None) != probe_path
        ]
