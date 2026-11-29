from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.services.email_service import get_dev_outbox


def _verified_student(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Prep Student",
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
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


def test_recommended_projects_portfolio_tracker_evidence_and_ownership(client: TestClient) -> None:
    headers_a = _verified_student(client, "prep_proj_a@example.edu")
    headers_b = _verified_student(client, "prep_proj_b@example.edu")

    assert client.get("/api/v1/projects/recommended").status_code == 401

    client.put(
        "/api/v1/profiles/me",
        headers=headers_a,
        json={
            "full_name": "Prep Student",
            "education_level": "undergraduate",
            "skills": [
                {"name": "SQL", "proficiency": "intermediate"},
                {"name": "Python", "proficiency": "beginner"},
            ],
        },
    )

    rec_res = client.get(
        "/api/v1/projects/recommended?career_id=data-analyst", headers=headers_a
    )
    assert rec_res.status_code == 200
    projects = rec_res.json()["data"]
    assert len(projects) >= 2
    first = projects[0]
    assert first["career_slug"] == "data-analyst"
    assert len(first["milestones"]) >= 3

    # Reject unsafe URL scheme
    bad_create = client.post(
        "/api/v1/projects/student",
        headers=headers_a,
        json={"project_id": first["id"], "github_url": "javascript:alert(1)"},
    )
    assert bad_create.status_code == 422

    # Start catalog project cleanly
    start_res = client.post(
        "/api/v1/projects/student",
        headers=headers_a,
        json={
            "project_id": first["id"],
            "status": "in_progress",
            "github_url": "https://github.com/student/retail-cohort",
            "is_portfolio_visible": True,
        },
    )
    assert start_res.status_code == 201
    sp = start_res.json()["data"]
    sp_id = sp["id"]

    # Complete all milestones -> auto-completes project & updates progress/me
    patch_res = client.patch(
        f"/api/v1/projects/student/{sp_id}",
        headers=headers_a,
        json={"completed_milestones": sp["catalog_milestones"], "notes": "Deployed live demo"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["status"] == "completed"
    assert patch_res.json()["data"]["completion_pct"] == 100

    prog_res = client.get("/api/v1/progress/me", headers=headers_a)
    assert prog_res.status_code == 200
    assert prog_res.json()["data"]["completed_projects_count"] >= 1

    # Evidence upload validation & success
    bad_ev = client.post(
        f"/api/v1/projects/student/{sp_id}/evidence",
        headers=headers_a,
        files={"file": ("script.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ev.status_code == 400

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"0" * 64
    ok_ev = client.post(
        f"/api/v1/projects/student/{sp_id}/evidence",
        headers=headers_a,
        files={"file": ("dashboard.png", png_bytes, "image/png")},
    )
    assert ok_ev.status_code == 200
    assert ok_ev.json()["data"]["evidence_storage_key"] is not None

    # Cross-student isolation
    assert (
        client.patch(
            f"/api/v1/projects/student/{sp_id}",
            headers=headers_b,
            json={"status": "saved"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/projects/student/{sp_id}", headers=headers_b).status_code == 403
    assert client.delete(f"/api/v1/projects/student/{sp_id}", headers=headers_a).status_code == 204


def test_interview_questions_and_practice_sessions(client: TestClient) -> None:
    headers_a = _verified_student(client, "prep_int_a@example.edu")
    headers_b = _verified_student(client, "prep_int_b@example.edu")

    q_res = client.get(
        "/api/v1/interview/questions?career_id=data-analyst", headers=headers_a
    )
    assert q_res.status_code == 200
    questions = q_res.json()["data"]
    assert len(questions) >= 5  # Data Analyst technical + shared HR/behavioral questions

    tech_q = next(q for q in questions if q["category"] == "technical")
    hr_q = next(q for q in questions if q["category"] in {"hr", "behavioral"})

    submit_res = client.post(
        "/api/v1/interview/sessions",
        headers=headers_a,
        json={
            "career_id": "data-analyst",
            "category": "mixed",
            "answers": [
                {
                    "question_id": tech_q["id"],
                    "answer_text": (
                        "WHERE filters rows before GROUP BY while HAVING filters "
                        "aggregate groups after grouping in SQL."
                    ),
                    "self_rating": 5,
                },
                {
                    "question_id": hr_q["id"],
                    "answer_text": (
                        "In my college project I identified a SQL skill gap and built a cohort "
                        "dashboard with measurable outcome."
                    ),
                    "self_rating": 4,
                },
            ],
        },
    )
    assert submit_res.status_code == 201
    session = submit_res.json()["data"]
    assert session["total_questions"] == 2
    assert session["average_self_rating"] == 4.5
    assert "Covered" in session["answers"][0]["feedback"]

    assert len(client.get("/api/v1/interview/sessions", headers=headers_a).json()["data"]) == 1
    assert len(client.get("/api/v1/interview/sessions", headers=headers_b).json()["data"]) == 0
