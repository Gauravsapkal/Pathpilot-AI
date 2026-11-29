from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.ml.experimental.career_classifier import (
    build_synthetic_benchmark_dataset,
    evaluate_experimental_classifier,
)
from app.services.email_service import get_dev_outbox


def _create_verified_student(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Rec Student",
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
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


def _submit_domain_assessment(
    client: TestClient, headers: dict[str, str], prefer_domain: str
) -> None:
    questions = client.get("/api/v1/assessments/questions", headers=headers).json()["data"]
    aid = client.post("/api/v1/assessments", headers=headers).json()["data"]["id"]

    responses = []
    for q in questions:
        if q["question_type"] == "single_choice":
            idx = 1 if prefer_domain == "data" and len(q["options"]) > 1 else 2
            if q["code"] == "q09_learning_preference":
                idx = 0
            elif q["code"] == "q10_career_goal":
                idx = 1 if prefer_domain == "data" else 0
            responses.append(
                {
                    "question_id": q["id"],
                    "selected_option_ids": [q["options"][idx % len(q["options"])]["id"]],
                    "rating_value": None,
                }
            )
        elif q["question_type"] == "multi_select":
            opt_idx = 1 if prefer_domain == "data" else 3
            responses.append(
                {
                    "question_id": q["id"],
                    "selected_option_ids": [q["options"][opt_idx]["id"]],
                    "rating_value": None,
                }
            )
        else:
            if prefer_domain == "data" and q["code"] == "q04_data_analytics_enjoyment":
                rating = 5
            elif prefer_domain == "frontend" and q["code"] == "q06_design_enjoyment":
                rating = 5
            else:
                rating = 1
            responses.append(
                {"question_id": q["id"], "selected_option_ids": [], "rating_value": rating}
            )

    save = client.put(
        f"/api/v1/assessments/{aid}/responses",
        headers=headers,
        json={"current_step": 10, "responses": responses},
    )
    assert save.status_code == 200
    sub = client.post(f"/api/v1/assessments/{aid}/submit", headers=headers)
    assert sub.status_code == 200


def test_career_catalogue_contains_12_roles_and_detail_lookup(client: TestClient) -> None:
    res = client.get("/api/v1/careers")
    assert res.status_code == 200
    body = res.json()
    assert body["meta"]["total_items"] == 12
    slugs = {c["slug"] for c in body["data"]}
    assert {
        "software-developer",
        "python-developer",
        "frontend-developer",
        "backend-developer",
        "data-analyst",
        "data-scientist",
        "ai-ml-engineer",
        "cybersecurity-analyst",
        "cloud-engineer",
        "devops-engineer",
        "network-engineer",
        "business-analyst",
    }.issubset(slugs)

    detail_by_slug = client.get("/api/v1/careers/data-analyst")
    assert detail_by_slug.status_code == 200
    detail = detail_by_slug.json()["data"]
    assert detail["title"] == "Data Analyst"
    assert len(detail["responsibilities"]) >= 3
    assert len(detail["related_careers"]) >= 2

    detail_by_uuid = client.get(f"/api/v1/careers/{detail['id']}")
    assert detail_by_uuid.status_code == 200


def test_recommendations_depend_on_actual_data_and_are_deterministic(
    client: TestClient,
) -> None:
    headers_data = _create_verified_student(client, "data_student@example.edu")
    headers_fe = _create_verified_student(client, "fe_student@example.edu")

    # Data-oriented profile & assessment
    client.put(
        "/api/v1/profiles/me",
        headers=headers_data,
        json={
            "full_name": "Data Student",
            "education_level": "undergraduate",
            "branch": "Data Science",
            "skills": [
                {"name": "SQL", "proficiency": "advanced"},
                {"name": "Excel", "proficiency": "intermediate"},
                {"name": "Python", "proficiency": "intermediate"},
                {"name": "Pandas", "proficiency": "intermediate"},
            ],
            "interests": ["Data Analytics"],
        },
    )
    _submit_domain_assessment(client, headers_data, "data")

    run1 = client.post("/api/v1/recommendations/generate", headers=headers_data)
    assert run1.status_code == 200
    d1 = run1.json()["data"]
    assert d1["engine_type"] == "deterministic_weighted_v1"
    assert d1["weights_config"] == {"skills": 0.5, "interests": 0.3, "education": 0.2}
    assert d1["items"][0]["career_slug"] == "data-analyst"
    assert d1["items"][0]["total_score"] > d1["items"][-1]["total_score"]
    assert len(d1["items"][0]["explanation"]) >= 3
    assert len(d1["items"][0]["matched_skills"]) >= 3
    assert len(d1["items"][0]["missing_skills"]) >= 1

    # Re-running with identical inputs yields bit-for-bit identical ranking & scores
    run2 = client.post("/api/v1/recommendations/generate", headers=headers_data)
    assert run2.status_code == 200
    d2 = run2.json()["data"]
    assert [
        (i["career_slug"], i["total_score"], i["skill_score"], i["interest_score"])
        for i in d1["items"]
    ] == [
        (i["career_slug"], i["total_score"], i["skill_score"], i["interest_score"])
        for i in d2["items"]
    ]

    # Frontend-oriented student gets Frontend Developer ranked #1
    client.put(
        "/api/v1/profiles/me",
        headers=headers_fe,
        json={
            "full_name": "Frontend Student",
            "education_level": "diploma",
            "skills": [
                {"name": "React", "proficiency": "advanced"},
                {"name": "TypeScript", "proficiency": "intermediate"},
                {"name": "HTML/CSS", "proficiency": "intermediate"},
                {"name": "Tailwind CSS", "proficiency": "intermediate"},
            ],
            "interests": ["UI/UX Design"],
        },
    )
    _submit_domain_assessment(client, headers_fe, "frontend")

    fe_run = client.post("/api/v1/recommendations/generate", headers=headers_fe)
    assert fe_run.status_code == 200
    assert fe_run.json()["data"]["items"][0]["career_slug"] == "frontend-developer"


def test_recommendations_handle_sparse_profile_and_feedback_ownership(
    client: TestClient,
) -> None:
    headers_empty = _create_verified_student(client, "sparse@example.edu")
    headers_other = _create_verified_student(client, "other@example.edu")

    # Sparse profile (no skills, no assessment) still generates valid normalized baseline
    gen = client.post("/api/v1/recommendations/generate", headers=headers_empty)
    assert gen.status_code == 200
    run = gen.json()["data"]
    assert len(run["items"]) == 12
    assert run["items"][0]["skill_score"] == 0.0
    assert run["items"][0]["interest_score"] == 50.0

    # History endpoint returns saved run
    hist = client.get("/api/v1/recommendations/me", headers=headers_empty)
    assert hist.status_code == 200
    assert len(hist.json()["data"]) == 1

    # Owner can submit feedback
    top_career_id = run["items"][0]["career_id"]
    fb_ok = client.post(
        "/api/v1/recommendations/feedback",
        headers=headers_empty,
        json={
            "run_id": run["id"],
            "career_id": top_career_id,
            "rating": 5,
            "feedback_text": "Helpful baseline breakdown",
        },
    )
    assert fb_ok.status_code == 200
    assert fb_ok.json()["data"]["rating"] == 5

    # Other student cannot submit feedback on another student's run
    fb_forbidden = client.post(
        "/api/v1/recommendations/feedback",
        headers=headers_other,
        json={"run_id": run["id"], "career_id": top_career_id, "rating": 1},
    )
    assert fb_forbidden.status_code == 403


def test_experimental_ml_pipeline_evaluates_cleanly() -> None:
    df = build_synthetic_benchmark_dataset(samples_per_class=20, seed=42)
    metrics = evaluate_experimental_classifier(df, cv_folds=5)
    assert metrics.cv_folds == 5
    assert metrics.sample_count == 120
    assert metrics.mean_accuracy >= 0.85
    assert metrics.mean_f1_macro >= 0.85
