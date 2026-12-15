import json
import uuid as uuid_mod
from urllib.parse import parse_qs, urlparse

import httpx
import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ai import ResumeAnalysis
from app.models.auth import User
from app.services.ai_service import send_message
from app.services.career_seed import ensure_default_careers
from app.services.email_service import get_dev_outbox


def _verified_student(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Secret Student Name",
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


def _make_sample_pdf(lines: list[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 60
    for line in lines:
        page.insert_text((50, y), line, fontsize=11)
        y += 18
    pdf_bytes = doc.tobytes()
    doc.close()
    return bytes(pdf_bytes)


def test_ai_assistant_consent_gate_pii_minimization_fallback_and_ownership(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ensure_default_careers(db_session)
    headers_a = _verified_student(client, "ai_student_a@example.edu")
    headers_b = _verified_student(client, "ai_student_b@example.edu")

    # Populate profile including sensitive PII that must never leave PathPilot
    put_prof = client.put(
        "/api/v1/profiles/me",
        headers=headers_a,
        json={
            "full_name": "Secret Student Name",
            "education_level": "undergraduate",
            "institution": "Confidential Institute Name",
            "location": "123 Secret Street, Pune",
            "skills": [
                {"name": "Python", "proficiency": "intermediate"},
                {"name": "SQL", "proficiency": "beginner"},
            ],
        },
    )
    assert put_prof.status_code == 200

    # Configure fake Gemini key, but keep user ai_data_consent=False initially
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    get_settings.cache_clear()

    conv_res = client.post(
        "/api/v1/ai/conversations",
        headers=headers_a,
        json={"title": "Data Analyst Advice", "career_id": "data-analyst"},
    )
    assert conv_res.status_code == 201
    conv_id = conv_res.json()["data"]["id"]

    # Consent disabled -> uses rules_demo locally without external LLM calls
    msg_no_consent = client.post(
        f"/api/v1/ai/conversations/{conv_id}/messages",
        headers=headers_a,
        json={"content": "How should I learn the missing skills?"},
    )
    assert msg_no_consent.status_code == 200
    payload_nc = msg_no_consent.json()["data"]
    assert payload_nc["used_profile_context"] is False
    assert payload_nc["assistant_message"]["provider_used"] == "rules_demo"
    assert payload_nc["assistant_message"]["is_fallback"] is True

    # Enable explicit AI data consent
    consent_res = client.patch(
        "/api/v1/users/me/preferences",
        headers=headers_a,
        json={"ai_data_consent": True},
    )
    assert consent_res.status_code == 200
    assert consent_res.json()["data"]["ai_data_consent"] is True

    # Test consented Gemini call directly with MockTransport verifying PII stripping
    captured_bodies: list[str] = []

    def _gemini_handler(request: httpx.Request) -> httpx.Response:
        body_text = request.content.decode("utf-8")
        captured_bodies.append(body_text)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "Focus on Excel pivot tables and Statistics next."}
                            ]
                        }
                    }
                ],
                "usageMetadata": {"totalTokenCount": 42},
            },
        )

    user_a = db_session.scalar(select(User).where(User.email == "ai_student_a@example.edu"))
    assert user_a is not None

    with httpx.Client(transport=httpx.MockTransport(_gemini_handler)) as mock_client:
        res_ok = send_message(
            db_session,
            user_a,
            uuid_mod.UUID(conv_id),
            "What should I study next?",
            http_client=mock_client,
        )
    assert res_ok.assistant_message.provider_used == "gemini"
    assert res_ok.assistant_message.is_fallback is False
    assert res_ok.assistant_message.tokens_used == 42
    assert res_ok.used_profile_context is True

    sent_payload = json.dumps(captured_bodies)
    assert "Secret Student Name" not in sent_payload
    assert "Confidential Institute Name" not in sent_payload
    assert "123 Secret Street" not in sent_payload
    assert "ai_student_a@example.edu" not in sent_payload
    assert "Data Analyst" in sent_payload

    # External LLM 429 automatically degrades to rules_demo fallback
    def _failing_handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(429, json={"error": "quota"})

    with httpx.Client(transport=httpx.MockTransport(_failing_handler)) as fail_client:
        res_fb = send_message(
            db_session,
            user_a,
            uuid_mod.UUID(conv_id),
            "Help with resume bullets",
            http_client=fail_client,
        )
    assert res_fb.assistant_message.provider_used == "rules_demo"
    assert res_fb.assistant_message.is_fallback is True

    # Cross-user ownership checks
    assert (
        client.get(f"/api/v1/ai/conversations/{conv_id}/messages", headers=headers_b).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/ai/conversations/{conv_id}/messages",
            headers=headers_b,
            json={"content": "Unauthorized peek"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/ai/conversations/{conv_id}",
            headers=headers_b,
            json={"is_archived": True},
        ).status_code
        == 403
    )
    assert (
        client.delete(f"/api/v1/ai/conversations/{conv_id}", headers=headers_b).status_code == 403
    )

    # Owner archive, filter, unarchive, and delete conversation
    arch_res = client.patch(
        f"/api/v1/ai/conversations/{conv_id}",
        headers=headers_a,
        json={"is_archived": True},
    )
    assert arch_res.status_code == 200
    assert arch_res.json()["data"]["is_archived"] is True

    archived_list = client.get("/api/v1/ai/conversations?archived=true", headers=headers_a)
    assert archived_list.status_code == 200
    assert len(archived_list.json()["data"]) == 1

    active_list = client.get("/api/v1/ai/conversations?archived=false", headers=headers_a)
    assert active_list.status_code == 200
    assert len(active_list.json()["data"]) == 0

    unarch_res = client.patch(
        f"/api/v1/ai/conversations/{conv_id}",
        headers=headers_a,
        json={"is_archived": False},
    )
    assert unarch_res.status_code == 200
    assert unarch_res.json()["data"]["is_archived"] is False

    del_res = client.delete(f"/api/v1/ai/conversations/{conv_id}", headers=headers_a)
    assert del_res.status_code == 204
    assert len(client.get("/api/v1/ai/conversations", headers=headers_a).json()["data"]) == 0
    get_settings.cache_clear()


def test_resume_pdf_validation_extraction_ephemeral_and_ownership(
    client: TestClient, db_session: Session
) -> None:
    ensure_default_careers(db_session)
    headers_a = _verified_student(client, "resume_a@example.edu")
    headers_b = _verified_student(client, "resume_b@example.edu")

    # 1. Spoofed non-PDF rejected
    bad_sig = client.post(
        "/api/v1/resumes/analyze",
        headers=headers_a,
        files={"file": ("malware.pdf", b"NOT_A_REAL_PDF", "application/pdf")},
    )
    assert bad_sig.status_code == 400

    # 2. Oversized >5 MB upload rejected with 413
    too_large_bytes = b"%PDF-1.4\n" + (b"A" * (5 * 1024 * 1024 + 32))
    oversized = client.post(
        "/api/v1/resumes/analyze",
        headers=headers_a,
        files={"file": ("big.pdf", too_large_bytes, "application/pdf")},
    )
    assert oversized.status_code == 413

    # 3. Valid PDF generated via PyMuPDF
    pdf_bytes = _make_sample_pdf(
        [
            "EDUCATION",
            "B.Tech Computer Science, 2026 - CGPA 8.7",
            "SKILLS",
            "Python, SQL, Pandas, Git, Linux",
            "PROJECTS",
            "Built a FastAPI and PostgreSQL sales analytics tracker",
            "Developed interactive Pandas cohort notebook",
        ]
    )

    # Retain=True blocked while ai_data_consent=False
    blocked_retain = client.post(
        "/api/v1/resumes/analyze",
        headers=headers_a,
        data={"target_career_id": "data-analyst", "retain_pdf": "true"},
        files={"file": ("student_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert blocked_retain.status_code == 403

    # Ephemeral default (retain_pdf=false) succeeds
    ok_res = client.post(
        "/api/v1/resumes/analyze",
        headers=headers_a,
        data={"target_career_id": "data-analyst", "retain_pdf": "false"},
        files={"file": ("student_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert ok_res.status_code == 201
    analysis = ok_res.json()["data"]
    assert "Python" in analysis["extracted_skills"]
    assert "SQL" in analysis["extracted_skills"]
    assert "Pandas" in analysis["extracted_skills"]
    assert len(analysis["extracted_education"]) >= 1
    assert len(analysis["extracted_projects"]) >= 1
    assert len(analysis["missing_keywords"]) >= 1
    assert analysis["pdf_retained"] is False

    # Verify DB storage_key is NULL
    import uuid as uuid_mod

    db_row = db_session.get(ResumeAnalysis, uuid_mod.UUID(analysis["id"]))
    assert db_row is not None
    assert db_row.storage_key is None

    # List & ownership delete check
    list_a = client.get("/api/v1/resumes/analyses", headers=headers_a)
    assert list_a.status_code == 200
    assert len(list_a.json()["data"]) == 1

    assert (
        client.delete(f"/api/v1/resumes/analyses/{analysis['id']}", headers=headers_b).status_code
        == 403
    )
    assert (
        client.delete(f"/api/v1/resumes/analyses/{analysis['id']}", headers=headers_a).status_code
        == 204
    )
    assert len(client.get("/api/v1/resumes/analyses", headers=headers_a).json()["data"]) == 0


def test_gemini_ai_status_autofill_json_and_model_fallback(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.schemas.profile import ResumeAutofillData, SkillItemInput
    from app.services.resume_autofill_parser import enhance_autofill_with_gemini

    headers = _verified_student(client, "gemini_full@example.edu")

    # 1. Without Gemini configured -> status reports rules_demo cleanly
    monkeypatch.setenv("LLM_PROVIDER", "rules_demo")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()

    status_unconfigured = client.get("/api/v1/ai/status", headers=headers)
    assert status_unconfigured.status_code == 200
    assert status_unconfigured.json()["data"]["gemini_configured"] is False
    assert status_unconfigured.json()["data"]["active_provider_mode"] == "rules_demo"

    # 2. With Gemini configured but consent disabled -> active_provider_mode stays rules_demo
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-live-key")
    get_settings.cache_clear()
    status_no_consent = client.get("/api/v1/ai/status", headers=headers)
    assert status_no_consent.status_code == 200
    assert status_no_consent.json()["data"]["gemini_configured"] is True
    assert status_no_consent.json()["data"]["active_provider_mode"] == "rules_demo"

    # Enable consent -> live gemini active across all capabilities
    assert (
        client.patch(
            "/api/v1/users/me/preferences",
            headers=headers,
            json={"ai_data_consent": True},
        ).status_code
        == 200
    )
    status_live = client.get("/api/v1/ai/status", headers=headers)
    assert status_live.status_code == 200
    assert status_live.json()["data"]["active_provider_mode"] == "gemini"
    assert "resume_autofill" in status_live.json()["data"]["enabled_capabilities"]

    # 3. Model 404 fallback + JSON extraction merge in resume autofill
    requested_urls: list[str] = []

    sample_gemini_json = {
        "full_name": "Kiran Deshmukh",
        "education_level": "undergraduate",
        "institution": "COEP Technological University",
        "branch": "Computer Science",
        "graduation_year": 2026,
        "location": "Pune, India",
        "skills": [
            {"name": "FastAPI", "proficiency": "advanced"},
            {"name": "Docker", "proficiency": "intermediate"},
        ],
        "projects": [
            {
                "title": "AI Career Copilot",
                "description": "Built FastAPI + React app",
                "url": "https://github.com/kiran/copilot",
            }
        ],
        "experience": [
            {
                "role": "Backend Intern",
                "organization": "CloudLabs",
                "duration": "May 2025 - Jul 2025",
            }
        ],
        "target_roles": ["Backend Engineer"],
    }

    def _model_fallback_handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        if "gemini-3.5-flash-lite" in str(request.url):
            return httpx.Response(404, json={"error": {"message": "not found"}})
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "internal thinking trace", "thought": True},
                                {"text": f"```json\n{json.dumps(sample_gemini_json)}\n```"},
                            ]
                        }
                    }
                ]
            },
        )

    baseline = ResumeAutofillData(
        full_name="Kiran Deshmukh",
        skills=[SkillItemInput(name="Python", proficiency="intermediate")],
        source_file_name="kiran.pdf",
        source_file_type="pdf",
    )
    # Without consent -> never calls Gemini
    unchanged = enhance_autofill_with_gemini(
        "Resume text",
        baseline,
        ai_data_consent=False,
    )
    assert unchanged.parser_mode == "rules_local"

    with httpx.Client(transport=httpx.MockTransport(_model_fallback_handler)) as mock_client:
        enhanced = enhance_autofill_with_gemini(
            "Kiran Deshmukh\nCOEP Technological University\nFastAPI Docker",
            baseline,
            ai_data_consent=True,
            http_client=mock_client,
        )

    assert len(requested_urls) == 2
    assert "gemini-3.5-flash-lite" in requested_urls[0]
    assert "gemini-3.1-flash-lite" in requested_urls[1]
    assert enhanced.parser_mode == "gemini_ai"
    assert enhanced.institution == "COEP Technological University"
    assert [s.name for s in enhanced.skills] == ["Python", "FastAPI", "Docker"]
    assert enhanced.experience[0].organization == "CloudLabs"
    get_settings.cache_clear()


def test_rejects_question_paper_and_builds_pro_resume_with_tailor(
    client: TestClient,
    db_session: Session,
) -> None:
    ensure_default_careers(db_session)
    headers_a = _verified_student(client, "pro_resume_a@example.edu")
    headers_b = _verified_student(client, "pro_resume_b@example.edu")

    # 1. Question paper PDF must be rejected cleanly (422)
    question_paper_pdf = _make_sample_pdf(
        [
            "SAVITRIBAI PHULE UNIVERSITY EXAMINATION 2026",
            "Course Code: CS401   Max Marks: 70   Time Allowed: 3 Hours",
            "Instructions to the candidates: Attempt any five questions.",
            "Q1. Explain deadlock prevention vs avoidance? [14 Marks]",
            "Q2. Compare TCP and UDP congestion control? [14 Marks]",
            "Q3. Define ACID properties in database systems? [14 Marks]",
        ]
    )
    qp_res = client.post(
        "/api/v1/resumes/analyze",
        headers=headers_a,
        data={"target_career_id": "backend-developer", "retain_pdf": "false"},
        files={"file": ("cs401_question_paper.pdf", question_paper_pdf, "application/pdf")},
    )
    assert qp_res.status_code == 422
    assert "question paper" in qp_res.json()["error"]["message"].lower()

    # 2. Valid resume PDF produces full pro_report & allows tailoring missing skills
    resume_pdf = _make_sample_pdf(
        [
            "Rohan Kulkarni | rohan@example.edu | Pune, India",
            "EDUCATION",
            "B.Tech Computer Engineering, PICT Pune, 2026 - CGPA 8.9",
            "SKILLS",
            "Python, SQL, Git, Linux",
            "PROJECTS",
            "Campus Library API: Built REST backend reducing search latency by 40%",
        ]
    )
    ok_res = client.post(
        "/api/v1/resumes/analyze",
        headers=headers_a,
        data={"target_career_id": "data-analyst", "retain_pdf": "false"},
        files={"file": ("rohan_resume.pdf", resume_pdf, "application/pdf")},
    )
    assert ok_res.status_code == 201
    analysis = ok_res.json()["data"]
    assert analysis["pro_report"] is not None
    report = analysis["pro_report"]
    assert 5 <= report["overall_score"] <= 100
    assert len(report["section_diagnostics"]) == 6
    assert len(report["missing_skill_plan"]) >= 1
    assert report["quantified_bullets_count"] >= 1

    # 3. Cross-user tailoring from another user's analysis_id -> 403
    forbidden_tailor = client.post(
        "/api/v1/resumes/tailor",
        headers=headers_b,
        json={"analysis_id": analysis["id"], "skills_to_integrate": ["Statistics"]},
    )
    assert forbidden_tailor.status_code == 403

    # 4. Owner tailors resume integrating selected missing skills
    selected_gaps = analysis["missing_keywords"][:2]
    tailor_res = client.post(
        "/api/v1/resumes/tailor",
        headers=headers_a,
        json={
            "analysis_id": analysis["id"],
            "target_career_id": "data-analyst",
            "skills_to_integrate": selected_gaps,
            "tone": "ats_technical",
        },
    )
    assert tailor_res.status_code == 200
    tailored = tailor_res.json()["data"]
    assert tailored["target_role_title"] == "Data Analyst"
    assert tailored["integrated_skills"] == selected_gaps
    assert len(tailored["skill_categories"]) >= 1
    assert len(tailored["upgraded_projects"]) >= 1
