from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.services.email_service import get_dev_outbox


def _verified_headers(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Roadmap Student",
            "email": email,
            "education_level": "undergraduate",
            "password": "StrongPass123",
            "age_confirmed": True,
        },
    )
    assert reg.status_code == 201
    msgs = [m for m in get_dev_outbox() if m["to"] == email]
    token = parse_qs(urlparse(msgs[-1]["action_url"]).query)["token"][0]
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "StrongPass123"}
    )
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


def test_skill_gap_multi_career_comparison(client: TestClient) -> None:
    headers = _verified_headers(client, "gaps@example.edu")

    # SQL = intermediate (matches target), Excel = beginner (developing vs intermediate),
    # Python = beginner (matches Data Analyst beginner target)
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "full_name": "Gap Tester",
            "education_level": "undergraduate",
            "skills": [
                {"name": "SQL", "proficiency": "intermediate"},
                {"name": "Excel", "proficiency": "beginner"},
                {"name": "Python", "proficiency": "beginner"},
            ],
        },
    )

    res = client.get(
        "/api/v1/skill-gaps?career_ids=data-analyst,backend-developer",
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert len(data["careers"]) == 2

    da = data["careers"][0]
    assert da["career_slug"] == "data-analyst"
    matched_slugs = {s["skill_slug"] for s in da["matched_skills"]}
    dev_slugs = {s["skill_slug"] for s in da["developing_skills"]}
    missing_slugs = {s["skill_slug"] for s in da["missing_skills"]}

    assert {"sql", "python"}.issubset(matched_slugs)
    assert "excel" in dev_slugs
    assert "pandas" in missing_slugs

    pandas_item = next(i for i in da["missing_skills"] if i["skill_slug"] == "pandas")
    assert pandas_item["priority"] == "high"
    assert pandas_item["recommended_proficiency"] == "beginner"


def test_roadmap_generation_task_toggle_progress_and_ownership(client: TestClient) -> None:
    headers_a = _verified_headers(client, "rm_a@example.edu")
    headers_b = _verified_headers(client, "rm_b@example.edu")

    # Upgrade Python proficiency to log skill progress history
    client.put(
        "/api/v1/profiles/me",
        headers=headers_a,
        json={
            "full_name": "Student A",
            "education_level": "undergraduate",
            "skills": [{"name": "SQL", "proficiency": "beginner"}],
        },
    )
    client.put(
        "/api/v1/profiles/me",
        headers=headers_a,
        json={
            "full_name": "Student A",
            "education_level": "undergraduate",
            "skills": [{"name": "SQL", "proficiency": "intermediate"}],
            "projects": [{"title": "Campus Tracker", "description": "SQL project"}],
        },
    )

    gen = client.post(
        "/api/v1/roadmaps/generate",
        headers=headers_a,
        json={"career_id": "data-analyst", "weekly_hours": 12},
    )
    assert gen.status_code == 200
    roadmap = gen.json()["data"]
    assert roadmap["weekly_hours"] == 12
    assert roadmap["completion_pct"] == 0
    assert len(roadmap["milestones"]) >= 3

    # SQL is already matched -> should NOT appear in Core Foundations missing required milestone
    core_titles = [
        m["title"] for m in roadmap["milestones"] if "Core Foundations" in m["title"]
    ]
    assert all("SQL" not in title for title in core_titles)

    # Toggle first task complete -> recalculates completion_pct
    first_task = roadmap["milestones"][0]["tasks"][0]
    toggle1 = client.patch(
        f"/api/v1/roadmaps/{roadmap['id']}/tasks/{first_task['id']}",
        headers=headers_a,
        json={"is_completed": True},
    )
    assert toggle1.status_code == 200
    updated_rm = toggle1.json()["data"]
    assert updated_rm["completion_pct"] > 0
    assert updated_rm["milestones"][0]["tasks"][0]["is_completed"] is True

    # Student B cannot view or modify Student A's roadmap
    assert client.get(f"/api/v1/roadmaps/{roadmap['id']}", headers=headers_b).status_code == 403
    assert (
        client.patch(
            f"/api/v1/roadmaps/{roadmap['id']}/tasks/{first_task['id']}",
            headers=headers_b,
            json={"is_completed": False},
        ).status_code
        == 403
    )

    # Progress endpoint reflects live DB state
    prog = client.get("/api/v1/progress/me", headers=headers_a)
    assert prog.status_code == 200
    p_data = prog.json()["data"]
    assert p_data["active_roadmap_count"] == 1
    assert p_data["completed_tasks_count"] == 1
    assert p_data["completed_projects_count"] >= 1
    assert len(p_data["skill_progress_history"]) >= 2
