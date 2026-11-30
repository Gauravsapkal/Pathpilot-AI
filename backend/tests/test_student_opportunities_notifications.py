from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.models.auth import User
from app.services.email_service import clear_dev_outbox, get_dev_outbox


def _extract_latest_token(recipient_email: str) -> str:
    matches = [
        item for item in get_dev_outbox() if item["to"].lower() == recipient_email.lower()
    ]
    assert matches, f"No verification email for {recipient_email}"
    parsed = urlparse(matches[-1]["action_url"])
    return parse_qs(parsed.query)["token"][0]


def _create_verified_student(
    client: TestClient,
    *,
    full_name: str,
    email: str,
    branch: str,
    graduation_year: int,
    skills: list[str],
) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "education_level": "undergraduate",
            "password": "StudentPass123!",
            "age_confirmed": True,
        },
    )
    assert reg.status_code == 201
    token = _extract_latest_token(email)
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StudentPass123!"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}
    prof = client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "full_name": full_name,
            "education_level": "undergraduate",
            "institution": "COEP Technological University",
            "branch": branch,
            "graduation_year": graduation_year,
            "location": "Pune, India",
            "skills": [{"name": sk, "proficiency": "intermediate"} for sk in skills],
            "interests": ["Backend Systems"],
            "projects": [],
            "experience": [],
            "career_preferences": {
                "target_roles": ["Software Engineer"],
                "work_modes": ["hybrid", "remote"],
                "preferred_locations": ["Pune"],
                "weekly_study_hours": 10,
            },
        },
    )
    assert prof.status_code == 200
    return headers


def test_student_discovery_tpo_attribution_click_tracking_and_notifications(
    client: TestClient,
    db_session,
) -> None:
    clear_dev_outbox()
    admin = User(
        email="admin_phase_d@pathpilot.edu",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        is_verified=True,
        is_active=True,
        age_confirmed=True,
    )
    db_session.add(admin)
    db_session.commit()

    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin_phase_d@pathpilot.edu", "password": "AdminPass123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['data']['access_token']}"}

    # Register and approve TPO via Admin invite
    tpo_invite = client.post(
        "/api/v1/admin/tpos/invite",
        headers=admin_headers,
        json={
            "full_name": "Dr.Meera Joshi",
            "official_email": "meera.d@coep.edu",
            "institution_name": "COEP Technological University",
            "department": "Placement Cell",
            "designation": "TPO",
            "contact_number": "+91 98220 33445",
            "temporary_password": "TpoStrongPass123!",
        },
    )
    assert tpo_invite.status_code == 201
    tpo_login = client.post(
        "/api/v1/tpo/auth/login",
        json={"email": "meera.d@coep.edu", "password": "TpoStrongPass123!"},
    )
    tpo_headers = {"Authorization": f"Bearer {tpo_login.json()['data']['access_token']}"}

    # Create two students: one eligible CSE 2026, one ineligible Mechanical 2025
    eligible_headers = _create_verified_student(
        client,
        full_name="Aarav Deshmukh",
        email="aarav.cse@coep.edu",
        branch="CSE",
        graduation_year=2026,
        skills=["Python", "FastAPI"],
    )
    ineligible_headers = _create_verified_student(
        client,
        full_name="Rohan Kulkarni",
        email="rohan.mech@coep.edu",
        branch="Mechanical",
        graduation_year=2025,
        skills=["AutoCAD"],
    )

    # Clear outbox before TPO publishes so we measure notification emails cleanly
    clear_dev_outbox()

    soon_deadline = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    later_deadline = (datetime.now(UTC) + timedelta(days=20)).isoformat()

    # Publish Placement Drive / Full-time Job targeted at CSE/IT 2026
    job_res = client.post(
        "/api/v1/tpo/opportunities",
        headers=tpo_headers,
        json={
            "title": "Campus Graduate Backend Engineer",
            "company": "FinCloud Tech",
            "opportunity_type": "graduate_trainee",
            "description": "Develop Python FastAPI backend services for cloud banking.",
            "required_skills": ["Python", "FastAPI"],
            "eligibility_criteria": {
                "required_degree": "B.Tech",
                "eligible_branches": ["CSE", "IT"],
                "graduation_years": [2026],
            },
            "location": "Pune, India",
            "remote_type": "hybrid",
            "salary_min": 900000,
            "salary_max": 1200000,
            "compensation_label": "9 - 12 LPA",
            "deadline_at": later_deadline,
            "apply_url": "https://careers.example.com/fincloud-backend",
            "publish_immediately": True,
        },
    )
    assert job_res.status_code == 201
    job_id = job_res.json()["data"]["id"]

    # Also publish an internship with a sooner deadline -> verifies sort=deadline
    intern_res = client.post(
        "/api/v1/tpo/opportunities",
        headers=tpo_headers,
        json={
            "title": "Campus AI Summer Intern",
            "company": "NeuroLabs",
            "opportunity_type": "internship",
            "description": "Applied machine learning internship for computer science students.",
            "required_skills": ["Python"],
            "eligibility_criteria": {
                "required_degree": "B.Tech",
                "eligible_branches": ["CSE"],
                "graduation_years": [2026],
            },
            "location": "Remote",
            "remote_type": "remote",
            "salary_min": 30000,
            "salary_max": 45000,
            "compensation_label": "30k - 45k / month",
            "deadline_at": soon_deadline,
            "apply_url": "https://careers.example.com/neurolabs-intern",
            "publish_immediately": True,
        },
    )
    assert intern_res.status_code == 201
    intern_id = intern_res.json()["data"]["id"]

    # 1. Eligible student discovers Posted by TPO jobs, sorts by deadline, filters by type/scope
    list_res = client.get(
        "/api/v1/jobs?source_scope=tpo&eligible_only=true&sort=deadline",
        headers=eligible_headers,
    )
    assert list_res.status_code == 200
    items = list_res.json()["data"]["items"]
    assert len(items) == 2
    assert items[0]["id"] == intern_id  # sooner deadline comes first
    assert items[0]["is_tpo_posted"] is True
    assert items[0]["source_name"] == "Posted by TPO"
    assert items[0]["posted_by_institution"] == "COEP Technological University"
    assert items[0]["is_eligible"] is True

    type_filtered = client.get(
        "/api/v1/jobs?source_scope=tpo&opportunity_type=graduate_trainee",
        headers=eligible_headers,
    ).json()["data"]["items"]
    assert len(type_filtered) == 1
    assert type_filtered[0]["id"] == job_id

    # Ineligible student sees is_eligible=False and eligible_only=true hides restricted drives
    inelig_all = client.get("/api/v1/jobs?source_scope=tpo", headers=ineligible_headers).json()[
        "data"
    ]["items"]
    assert len(inelig_all) == 2
    assert all(row["is_eligible"] is False for row in inelig_all)

    inelig_filtered = client.get(
        "/api/v1/jobs?source_scope=tpo&eligible_only=true",
        headers=ineligible_headers,
    ).json()["data"]["items"]
    assert inelig_filtered == []

    # 2. External click tracking NEVER fakes a submitted JobApplication
    click_res = client.post(
        f"/api/v1/jobs/{job_id}/external-click",
        headers=eligible_headers,
    )
    assert click_res.status_code == 200
    assert click_res.json()["data"]["external_apply_clicks"] == 1

    my_apps = client.get("/api/v1/applications/me", headers=eligible_headers).json()["data"]
    assert my_apps == []

    # Job summary shows external_clicked_at while application_status remains None
    detail_after_click = client.get(f"/api/v1/jobs/{job_id}", headers=eligible_headers).json()[
        "data"
    ]
    assert detail_after_click["external_clicked_at"] is not None
    assert detail_after_click["application_status"] is None

    # 3. Eligibility-based notifications sent ONLY to eligible student & never duplicated
    elig_inbox = client.get("/api/v1/notifications", headers=eligible_headers)
    assert elig_inbox.status_code == 200
    assert elig_inbox.json()["data"]["unread_count"] == 2
    notif_id = elig_inbox.json()["data"]["items"][0]["id"]

    inelig_inbox = client.get("/api/v1/notifications", headers=ineligible_headers)
    assert inelig_inbox.status_code == 200
    assert inelig_inbox.json()["data"]["unread_count"] == 0

    outbox_recipients = {mail["to"] for mail in get_dev_outbox()}
    assert "aarav.cse@coep.edu" in outbox_recipients
    assert "rohan.mech@coep.edu" not in outbox_recipients

    # Re-publishing the same job must NOT create duplicate notifications
    repub = client.post(
        f"/api/v1/tpo/opportunities/{job_id}/publish",
        headers=tpo_headers,
    )
    assert repub.status_code == 200
    assert (
        client.get("/api/v1/notifications", headers=eligible_headers).json()["data"]["unread_count"]
        == 2
    )

    # Notification ownership & read marking + preferences
    bad_read = client.post(
        f"/api/v1/notifications/{notif_id}/read",
        headers=ineligible_headers,
    )
    assert bad_read.status_code == 403
    ok_read = client.post(
        f"/api/v1/notifications/{notif_id}/read",
        headers=eligible_headers,
    )
    assert ok_read.status_code == 200
    assert (
        client.get("/api/v1/notifications", headers=eligible_headers).json()["data"]["unread_count"]
        == 1
    )

    pref_upd = client.put(
        "/api/v1/notifications/preferences",
        headers=eligible_headers,
        json={
            "tpo_opportunities_in_app": True,
            "tpo_opportunities_email": False,
            "include_jobs": True,
            "include_internships": False,
            "preferred_locations": ["Pune"],
        },
    )
    assert pref_upd.status_code == 200
    assert pref_upd.json()["data"]["include_internships"] is False
