import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.models.auth import User
from app.models.job import Job
from app.services.email_service import get_dev_outbox


def _extract_latest_token(recipient_email: str) -> str:
    matches = [
        item for item in get_dev_outbox() if item["to"].lower() == recipient_email.lower()
    ]
    assert matches, f"No email captured for {recipient_email}"
    parsed = urlparse(matches[-1]["action_url"])
    return parse_qs(parsed.query)["token"][0]


def _register_and_login_tpo(
    client: TestClient,
    *,
    full_name: str,
    email: str,
    institution_name: str,
    password: str = "TpoStrongPass123!",
) -> tuple[dict[str, str], dict]:
    reg = client.post(
        "/api/v1/tpo/auth/register",
        json={
            "full_name": full_name,
            "official_email": email,
            "institution_name": institution_name,
            "department": "Placement Cell",
            "designation": "Placement Officer",
            "contact_number": "+91 98220 00112",
            "password": password,
        },
    )
    assert reg.status_code == 201
    token = _extract_latest_token(email)
    verify_res = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verify_res.status_code == 200
    login_res = client.post(
        "/api/v1/tpo/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    payload = login_res.json()["data"]
    return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user"]


def test_tpo_opportunity_lifecycle_rbac_expiry_and_admin_moderation(
    client: TestClient,
    db_session,
) -> None:
    admin_user = User(
        email="admin_phase_c@pathpilot.edu",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        is_verified=True,
        is_active=True,
        age_confirmed=True,
    )
    db_session.add(admin_user)
    db_session.commit()

    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin_phase_c@pathpilot.edu", "password": "AdminPass123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['data']['access_token']}"}

    student_reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Campus Student",
            "email": "student.phasec@example.edu",
            "education_level": "undergraduate",
            "password": "StudentPass123!",
            "age_confirmed": True,
        },
    )
    assert student_reg.status_code == 201
    student_token = _extract_latest_token("student.phasec@example.edu")
    assert (
        client.post("/api/v1/auth/verify-email", json={"token": student_token}).status_code == 200
    )
    student_login = client.post(
        "/api/v1/auth/login",
        json={"email": "student.phasec@example.edu", "password": "StudentPass123!"},
    )
    student_headers = {"Authorization": f"Bearer {student_login.json()['data']['access_token']}"}

    tpo_a_headers, _ = _register_and_login_tpo(
        client,
        full_name="Dr. Ananya Sharma",
        email="ananya.tpo@coep.edu",
        institution_name="COEP Technological University",
    )
    tpo_b_headers, _ = _register_and_login_tpo(
        client,
        full_name="Prof. Vikram Rao",
        email="vikram.tpo@vjti.edu",
        institution_name="VJTI Mumbai",
    )

    future_deadline = (datetime.now(UTC) + timedelta(days=14)).isoformat()
    valid_payload = {
        "title": "Graduate Software Engineer",
        "company": "Acme Cloud Systems",
        "company_logo_url": "https://example.com/logo.png",
        "opportunity_type": "full_time",
        "description": "Build distributed Python and React services for enterprise analytics.",
        "responsibilities": "Design APIs, write tests, participate in code reviews.",
        "required_skills": ["Python", "FastAPI", "React"],
        "preferred_skills": ["PostgreSQL", "Docker"],
        "eligibility_criteria": {
            "required_degree": "B.Tech / B.E.",
            "eligible_branches": ["CSE", "IT"],
            "min_cgpa": 7.5,
            "graduation_years": [2026, 2027],
            "max_backlogs": 0,
            "experience_requirement": "Fresher (0-1 years)",
        },
        "location": "Pune, India",
        "remote_type": "hybrid",
        "salary_min": 1000000,
        "salary_max": 1400000,
        "salary_currency": "INR",
        "compensation_label": "10 - 14 LPA",
        "deadline_at": future_deadline,
        "apply_url": "https://careers.example.com/jobs/grad-swe",
        "contact_info": "placements@coep.edu",
        "additional_instructions": "Carry updated college ID card for interview.",
        "publish_immediately": False,
    }

    # 1. Pending TPO can read empty dashboard but is blocked (403) from creating opportunities
    pending_dash = client.get("/api/v1/tpo/dashboard", headers=tpo_a_headers)
    assert pending_dash.status_code == 200
    assert pending_dash.json()["data"]["approval_status"] == "pending"

    pending_create = client.post(
        "/api/v1/tpo/opportunities",
        headers=tpo_a_headers,
        json=valid_payload,
    )
    assert pending_create.status_code == 403

    # Approve both TPOs via Admin
    pending_res = client.get(
        "/api/v1/admin/tpos?approval_status=pending",
        headers=admin_headers,
    )
    pending_tpos = pending_res.json()["data"]
    assert len(pending_tpos) == 2
    for tpo_item in pending_tpos:
        app_res = client.patch(
            f"/api/v1/admin/tpos/{tpo_item['id']}/approval",
            headers=admin_headers,
            json={"approval_status": "approved"},
        )
        assert app_res.status_code == 200

    # 2. Validation rejects unsafe URLs, past deadline, and inverted salary range
    bad_url = {**valid_payload, "apply_url": "javascript:alert(1)"}
    res_bad_url = client.post("/api/v1/tpo/opportunities", headers=tpo_a_headers, json=bad_url)
    assert res_bad_url.status_code == 422

    bad_local_url = {**valid_payload, "apply_url": "http://localhost:8080/internal"}
    res_bad_local = client.post(
        "/api/v1/tpo/opportunities",
        headers=tpo_a_headers,
        json=bad_local_url,
    )
    assert res_bad_local.status_code == 422

    past_dt = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    past_deadline = {**valid_payload, "deadline_at": past_dt}
    res_past = client.post("/api/v1/tpo/opportunities", headers=tpo_a_headers, json=past_deadline)
    assert res_past.status_code == 422

    bad_salary = {**valid_payload, "salary_min": 1500000, "salary_max": 900000}
    res_salary = client.post("/api/v1/tpo/opportunities", headers=tpo_a_headers, json=bad_salary)
    assert res_salary.status_code == 422

    # 3. Create DRAFT opportunity -> visible to TPO A, hidden from students
    draft_res = client.post("/api/v1/tpo/opportunities", headers=tpo_a_headers, json=valid_payload)
    assert draft_res.status_code == 201
    draft_job = draft_res.json()["data"]
    opp_id = draft_job["id"]
    assert draft_job["opportunity_status"] == "draft"
    assert draft_job["eligibility_criteria"]["min_cgpa"] == 7.5

    student_jobs_before = client.get("/api/v1/jobs", headers=student_headers)
    assert student_jobs_before.status_code == 200
    assert all(j["id"] != opp_id for j in student_jobs_before.json()["data"]["items"])

    # Update draft and publish
    upd_res = client.patch(
        f"/api/v1/tpo/opportunities/{opp_id}",
        headers=tpo_a_headers,
        json={"title": "Graduate Software Engineer (Campus Drive)"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["data"]["title"] == "Graduate Software Engineer (Campus Drive)"

    pub_res = client.post(f"/api/v1/tpo/opportunities/{opp_id}/publish", headers=tpo_a_headers)
    assert pub_res.status_code == 200
    assert pub_res.json()["data"]["opportunity_status"] == "published"

    student_jobs_after = client.get("/api/v1/jobs", headers=student_headers)
    assert student_jobs_after.status_code == 200
    assert any(j["id"] == opp_id for j in student_jobs_after.json()["data"]["items"])

    # Create a second opportunity (internship) published immediately
    intern_payload = {
        **valid_payload,
        "title": "Summer Data Engineering Intern",
        "opportunity_type": "internship",
        "salary_min": 35000,
        "salary_max": 45000,
        "compensation_label": "35k - 45k / month",
        "apply_url": "https://careers.example.com/interns/data",
        "publish_immediately": True,
    }
    intern_res = client.post(
        "/api/v1/tpo/opportunities",
        headers=tpo_a_headers,
        json=intern_payload,
    )
    assert intern_res.status_code == 201
    intern_id = intern_res.json()["data"]["id"]
    assert intern_res.json()["data"]["opportunity_status"] == "published"

    # 4. Strict ownership: TPO B gets 403 accessing or modifying TPO A's opportunities
    res_other_get = client.get(f"/api/v1/tpo/opportunities/{opp_id}", headers=tpo_b_headers)
    assert res_other_get.status_code == 403
    res_other_patch = client.patch(
        f"/api/v1/tpo/opportunities/{opp_id}",
        headers=tpo_b_headers,
        json={"title": "Hijacked Title"},
    )
    assert res_other_patch.status_code == 403
    res_other_close = client.post(
        f"/api/v1/tpo/opportunities/{opp_id}/close",
        headers=tpo_b_headers,
    )
    assert res_other_close.status_code == 403
    res_other_del = client.delete(f"/api/v1/tpo/opportunities/{opp_id}", headers=tpo_b_headers)
    assert res_other_del.status_code == 403

    tpo_b_list = client.get("/api/v1/tpo/opportunities", headers=tpo_b_headers).json()["data"]
    assert tpo_b_list == []

    # 5. Dashboard reflects real DB metrics
    dash_res = client.get("/api/v1/tpo/dashboard", headers=tpo_a_headers)
    assert dash_res.status_code == 200
    dash = dash_res.json()["data"]
    assert dash["metrics"]["total_published"] == 2
    assert dash["metrics"]["active_jobs"] == 1
    assert dash["metrics"]["active_internships"] == 1
    assert dash["metrics"]["draft_count"] == 0
    assert len(dash["performance"]) == 2
    assert len(dash["recent_activity"]) >= 3

    # 6. Closing removes from student discovery
    close_res = client.post(f"/api/v1/tpo/opportunities/{opp_id}/close", headers=tpo_a_headers)
    assert close_res.status_code == 200
    assert close_res.json()["data"]["opportunity_status"] == "closed"

    student_jobs_closed = (
        client.get("/api/v1/jobs", headers=student_headers).json()["data"]["items"]
    )
    assert all(j["id"] != opp_id for j in student_jobs_closed)
    assert any(j["id"] == intern_id for j in student_jobs_closed)

    # 7. Overdue deadline auto-expires published internship and hides it from students
    intern_row = db_session.query(Job).filter(Job.id == uuid.UUID(intern_id)).first()
    assert intern_row is not None
    intern_row.expires_at = datetime.now(UTC) - timedelta(hours=2)
    db_session.commit()

    student_jobs_expired = (
        client.get("/api/v1/jobs", headers=student_headers).json()["data"]["items"]
    )
    assert all(j["id"] != intern_id for j in student_jobs_expired)

    dash_after_expiry = client.get("/api/v1/tpo/dashboard", headers=tpo_a_headers).json()["data"]
    assert dash_after_expiry["metrics"]["expired_count"] == 1
    assert dash_after_expiry["metrics"]["closed_count"] == 1
    assert dash_after_expiry["metrics"]["total_published"] == 0

    # 8. Admin moderation: list, re-publish closed opportunity, and delete
    admin_opps = client.get("/api/v1/admin/tpo-opportunities", headers=admin_headers)
    assert admin_opps.status_code == 200
    assert len(admin_opps.json()["data"]) == 2

    admin_mod = client.patch(
        f"/api/v1/admin/tpo-opportunities/{opp_id}/moderate",
        headers=admin_headers,
        json={"opportunity_status": "published", "reason": "Verified campus drive"},
    )
    assert admin_mod.status_code == 200
    assert admin_mod.json()["data"]["opportunity_status"] == "published"

    admin_del = client.delete(
        f"/api/v1/admin/tpo-opportunities/{intern_id}",
        headers=admin_headers,
    )
    assert admin_del.status_code == 204

    audit_res = client.get("/api/v1/admin/audit-logs?limit=20", headers=admin_headers)
    assert audit_res.status_code == 200
    actions = [entry["action"] for entry in audit_res.json()["data"]]
    assert "tpo_opportunity.moderated" in actions
    assert "tpo_opportunity.admin_deleted" in actions
