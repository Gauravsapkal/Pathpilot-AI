from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.services.email_service import get_dev_outbox


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Assessment Student",
            "email": email,
            "education_level": "undergraduate",
            "password": "StrongPass123",
            "age_confirmed": True,
        },
    )
    assert reg.status_code == 201
    messages = [m for m in get_dev_outbox() if m["to"] == email]
    token = parse_qs(urlparse(messages[-1]["action_url"]).query)["token"][0]
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


def _build_full_answers(questions: list[dict], prefer_data: bool = True) -> list[dict]:
    answers = []
    for q in questions:
        q_type = q["question_type"]
        if q_type == "single_choice":
            idx = 1 if (prefer_data and len(q["options"]) > 1) else 0
            answers.append(
                {
                    "question_id": q["id"],
                    "selected_option_ids": [q["options"][idx]["id"]],
                    "rating_value": None,
                }
            )
        elif q_type == "multi_select":
            chosen = [q["options"][1]["id"], q["options"][2]["id"]] if prefer_data else [
                q["options"][0]["id"]
            ]
            answers.append(
                {
                    "question_id": q["id"],
                    "selected_option_ids": chosen,
                    "rating_value": None,
                }
            )
        elif q_type == "rating_scale":
            if prefer_data and q["code"] in (
                "q04_data_analytics_enjoyment",
                "q05_ai_ml_enjoyment",
            ):
                rating = 5
            elif not prefer_data and q["code"] == "q03_programming_enjoyment":
                rating = 5
            else:
                rating = 2
            answers.append(
                {
                    "question_id": q["id"],
                    "selected_option_ids": [],
                    "rating_value": rating,
                }
            )
    return answers


def test_assessment_save_resume_validation_and_submit(client: TestClient) -> None:
    headers = _auth_headers(client, "assess1@example.edu")

    q_res = client.get("/api/v1/assessments/questions", headers=headers)
    assert q_res.status_code == 200
    questions = q_res.json()["data"]
    assert len(questions) == 10
    assert {q["question_type"] for q in questions} == {
        "single_choice",
        "multi_select",
        "rating_scale",
    }

    # Start assessment
    start_res = client.post("/api/v1/assessments", headers=headers)
    assert start_res.status_code == 200
    assessment_id = start_res.json()["data"]["id"]

    # Reject invalid rating value (>5)
    rating_q = next(q for q in questions if q["question_type"] == "rating_scale")
    bad_rating = client.put(
        f"/api/v1/assessments/{assessment_id}/responses",
        headers=headers,
        json={
            "current_step": 3,
            "responses": [{"question_id": rating_q["id"], "rating_value": 6}],
        },
    )
    assert bad_rating.status_code == 422

    # Reject multi_select exceeding max_selections
    multi_q = next(q for q in questions if q["question_type"] == "multi_select")
    bad_multi = client.put(
        f"/api/v1/assessments/{assessment_id}/responses",
        headers=headers,
        json={
            "current_step": 1,
            "responses": [
                {
                    "question_id": multi_q["id"],
                    "selected_option_ids": [opt["id"] for opt in multi_q["options"][:4]],
                }
            ],
        },
    )
    assert bad_multi.status_code == 422

    # Save partial progress (first 2 questions)
    all_answers = _build_full_answers(questions, prefer_data=True)
    save_partial = client.put(
        f"/api/v1/assessments/{assessment_id}/responses",
        headers=headers,
        json={"current_step": 2, "responses": all_answers[:2]},
    )
    assert save_partial.status_code == 200
    assert save_partial.json()["data"]["answered_count"] == 2

    # Resume returns exact same in-progress session & responses
    resumed = client.post("/api/v1/assessments", headers=headers)
    assert resumed.status_code == 200
    assert resumed.json()["data"]["id"] == assessment_id
    assert resumed.json()["data"]["current_step"] == 2
    assert len(resumed.json()["data"]["responses"]) == 2

    # Submitting incomplete assessment fails with 422
    incomplete_submit = client.post(
        f"/api/v1/assessments/{assessment_id}/submit", headers=headers
    )
    assert incomplete_submit.status_code == 422

    # Save remaining answers & submit
    save_rest = client.put(
        f"/api/v1/assessments/{assessment_id}/responses",
        headers=headers,
        json={"current_step": 10, "responses": all_answers[2:]},
    )
    assert save_rest.status_code == 200

    submit_res = client.post(
        f"/api/v1/assessments/{assessment_id}/submit", headers=headers
    )
    assert submit_res.status_code == 200
    submitted = submit_res.json()["data"]
    assert submitted["status"] == "submitted"
    result = submitted["result"]
    assert result["scoring_version"] == "v1.0"
    assert result["domain_scores"]["data_analytics"] > result["domain_scores"]["cybersecurity"]
    assert result["top_domains"][0]["domain"] in ("data_analytics", "ai_ml")

    # Submitted assessments cannot be edited
    mutate_after = client.put(
        f"/api/v1/assessments/{assessment_id}/responses",
        headers=headers,
        json={"current_step": 1, "responses": all_answers[:1]},
    )
    assert mutate_after.status_code == 400


def test_assessment_scoring_reproducibility_and_ownership(client: TestClient) -> None:
    headers_a = _auth_headers(client, "stu_a@example.edu")
    headers_b = _auth_headers(client, "stu_b@example.edu")

    questions = client.get("/api/v1/assessments/questions", headers=headers_a).json()["data"]
    answers = _build_full_answers(questions, prefer_data=True)

    # Run 1 for Student A
    a1_id = client.post("/api/v1/assessments", headers=headers_a).json()["data"]["id"]
    client.put(
        f"/api/v1/assessments/{a1_id}/responses",
        headers=headers_a,
        json={"current_step": 10, "responses": answers},
    )
    res1 = client.post(f"/api/v1/assessments/{a1_id}/submit", headers=headers_a).json()["data"][
        "result"
    ]

    # Run 2 for Student A with identical inputs -> identical deterministic scores
    a2_id = client.post(
        "/api/v1/assessments", headers=headers_a, json={"force_new": True}
    ).json()["data"]["id"]
    client.put(
        f"/api/v1/assessments/{a2_id}/responses",
        headers=headers_a,
        json={"current_step": 10, "responses": answers},
    )
    res2 = client.post(f"/api/v1/assessments/{a2_id}/submit", headers=headers_a).json()["data"][
        "result"
    ]

    assert res1["domain_scores"] == res2["domain_scores"]
    assert res1["top_domains"] == res2["top_domains"]

    # History contains both runs
    history = client.get("/api/v1/assessments/me", headers=headers_a)
    assert history.status_code == 200
    assert len(history.json()["data"]) == 2

    # Student B cannot view or modify Student A's assessment
    assert client.get(f"/api/v1/assessments/{a1_id}", headers=headers_b).status_code == 403
    assert (
        client.put(
            f"/api/v1/assessments/{a1_id}/responses",
            headers=headers_b,
            json={"current_step": 1, "responses": answers[:1]},
        ).status_code
        == 403
    )
