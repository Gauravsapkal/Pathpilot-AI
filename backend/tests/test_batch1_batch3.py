import io
import zipfile
from datetime import UTC, datetime, timedelta

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, seal_secret_token, unseal_secret_token
from app.models.ai import ResumeAnalysis
from app.models.auth import User
from app.models.notification import StudentNotification
from app.models.profile import Skill
from app.models.tpo import TPOProfile
from app.services import oauth_service


def _create_verified_student(db: Session, email: str, password: str = "StudentPass123!") -> User:
    user = User(
        email=email,
        password_hash=hash_password(password),
        role="student",
        is_verified=True,
        is_active=True,
        age_confirmed=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_approved_tpo(
    db: Session, email: str, password: str = "TpoPass123!", institution: str = "PICT Pune"
) -> User:
    user = User(
        email=email,
        password_hash=hash_password(password),
        role="tpo",
        is_verified=True,
        is_active=True,
        age_confirmed=True,
    )
    db.add(user)
    db.flush()
    db.add(
        TPOProfile(
            user_id=user.id,
            full_name="Dr. Placement Officer",
            official_email=email,
            institution_name=institution,
            department="Training & Placement",
            designation="TPO Head",
            contact_number="+91 98220 11223",
            approval_status="approved",
        )
    )
    db.commit()
    db.refresh(user)
    return user


def _login_headers(
    client: TestClient, email: str, password: str, *, tpo: bool = False
) -> dict[str, str]:
    path = "/api/v1/tpo/auth/login" if tpo else "/api/v1/auth/login"
    resp = client.post(path, json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_h1_h2_h3_campus_apply_roster_export_rounds_and_announcements(
    client: TestClient, db_session: Session
) -> None:
    _create_approved_tpo(db_session, "tpo_h1@college.edu")
    _create_verified_student(db_session, "student_h1@college.edu")
    _create_verified_student(db_session, "ineligible_h1@college.edu")

    tpo_headers = _login_headers(client, "tpo_h1@college.edu", "TpoPass123!", tpo=True)
    stu_headers = _login_headers(client, "student_h1@college.edu", "StudentPass123!")
    inelig_headers = _login_headers(client, "ineligible_h1@college.edu", "StudentPass123!")

    # Configure eligible & ineligible student profiles
    assert (
        client.put(
            "/api/v1/profiles/me",
            headers=stu_headers,
            json={
                "full_name": "=Aarav Kulkarni",
                "education_level": "undergraduate",
                "institution": "PICT Pune",
                "branch": "Computer Science",
                "graduation_year": 2027,
                "skills": [{"name": "Python", "proficiency": "intermediate"}],
                "career_preferences": {"cgpa": 8.9, "active_backlogs": 0},
            },
        ).status_code
        == 200
    )
    assert (
        client.put(
            "/api/v1/profiles/me",
            headers=inelig_headers,
            json={
                "full_name": "Rohan Mech",
                "education_level": "undergraduate",
                "institution": "PICT Pune",
                "branch": "Mechanical",
                "graduation_year": 2027,
                "skills": [{"name": "AutoCAD", "proficiency": "beginner"}],
            },
        ).status_code
        == 200
    )

    # TPO creates a portal-accepting placement drive WITHOUT an external apply URL
    deadline = (datetime.now(UTC) + timedelta(days=10)).isoformat()
    create_resp = client.post(
        "/api/v1/tpo/opportunities",
        headers=tpo_headers,
        json={
            "title": "Campus SDE Drive",
            "company": "CloudScale Labs",
            "opportunity_type": "placement_drive",
            "description": (
                "Full-stack backend engineering campus drive for final year CSE/IT students."
            ),
            "required_skills": ["Python", "SQL"],
            "eligibility_criteria": {
                "required_degree": "B.Tech",
                "eligible_branches": ["CSE", "IT"],
                "graduation_years": [2027],
                "min_cgpa": 7.5,
            },
            "location": "Pune, India",
            "remote_type": "hybrid",
            "deadline_at": deadline,
            "accept_portal_applications": True,
            "publish_immediately": True,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    opp_id = create_resp.json()["data"]["id"]
    assert create_resp.json()["data"]["accept_portal_applications"] is True

    # Add placement round (H3)
    round_resp = client.post(
        f"/api/v1/tpo/opportunities/{opp_id}/rounds",
        headers=tpo_headers,
        json={
            "round_number": 1,
            "round_type": "online_assessment",
            "title": "DSA & SQL Screening Test",
            "scheduled_at": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
            "venue": "Lab 204",
        },
    )
    assert round_resp.status_code == 201, round_resp.text

    # Ineligible student is rejected with 422
    bad_apply = client.post(
        f"/api/v1/jobs/{opp_id}/campus-apply",
        headers=inelig_headers,
        json={"cover_note": "Trying anyway"},
    )
    assert bad_apply.status_code == 422

    # Eligible student applies directly with PathPilot profile + contact phone
    apply_resp = client.post(
        f"/api/v1/jobs/{opp_id}/campus-apply",
        headers=stu_headers,
        json={
            "cover_note": "Built 2 FastAPI microservices.",
            "contact_phone": "+91 9876543210",
        },
    )
    assert apply_resp.status_code == 201, apply_resp.text
    app_id = apply_resp.json()["data"]["id"]
    assert apply_resp.json()["data"]["status"] == "applied"

    # Duplicate apply blocked with 409
    assert (
        client.post(f"/api/v1/jobs/{opp_id}/campus-apply", headers=stu_headers, json={}).status_code
        == 409
    )

    # Job detail shows round timeline + campus_application_status
    detail = client.get(f"/api/v1/jobs/{opp_id}", headers=stu_headers)
    assert detail.status_code == 200
    assert detail.json()["data"]["campus_application_status"] == "applied"
    assert len(detail.json()["data"]["placement_rounds"]) == 1

    # TPO views applicant roster (H2), filters by min_cgpa, exports Excel (.xlsx) & formula-safe CSV
    roster = client.get(
        f"/api/v1/tpo/opportunities/{opp_id}/applicants?min_cgpa=8.0",
        headers=tpo_headers,
    )
    assert roster.status_code == 200
    assert len(roster.json()["data"]) == 1
    assert roster.json()["data"][0]["email"] == "student_h1@college.edu"
    assert roster.json()["data"][0]["contact_phone"] == "+91 9876543210"

    xlsx_resp = client.get(
        f"/api/v1/tpo/opportunities/{opp_id}/applicants/export",
        headers=tpo_headers,
    )
    assert xlsx_resp.status_code == 200
    assert (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        in xlsx_resp.headers["content-type"]
    )
    assert xlsx_resp.headers["content-disposition"].endswith('.xlsx"')
    with zipfile.ZipFile(io.BytesIO(xlsx_resp.content)) as zf:
        names = set(zf.namelist())
        expected_entries = {
            "[Content_Types].xml",
            "xl/workbook.xml",
            "xl/worksheets/sheet1.xml",
            "xl/worksheets/sheet2.xml",
        }
        assert expected_entries.issubset(names)
        sheet1_xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "Mobile No." in sheet1_xml
        assert "=Aarav Kulkarni" in sheet1_xml
        assert "student_h1@college.edu" in sheet1_xml
        assert "+91 9876543210" in sheet1_xml
        sheet2_xml = zf.read("xl/worksheets/sheet2.xml").decode("utf-8")
        assert "Campus SDE Drive" in sheet2_xml
        assert "CloudScale Labs" in sheet2_xml

    csv_resp = client.get(
        f"/api/v1/tpo/opportunities/{opp_id}/applicants/export?format=csv",
        headers=tpo_headers,
    )
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "Mobile No." in csv_resp.text
    # Leading '=' and '+' should be formula-sanitized with leading quote in CSV
    assert "'=Aarav Kulkarni" in csv_resp.text
    assert "'+91 9876543210" in csv_resp.text

    # TPO advances applicant stage -> triggers StudentNotification
    stage_resp = client.patch(
        f"/api/v1/tpo/opportunities/{opp_id}/applicants/{app_id}/status",
        headers=tpo_headers,
        json={"status": "shortlisted", "tpo_notes": "Cleared CGPA cutoff"},
    )
    assert stage_resp.status_code == 200
    assert stage_resp.json()["data"]["status"] == "shortlisted"

    # TPO broadcasts announcement
    ann_resp = client.post(
        f"/api/v1/tpo/opportunities/{opp_id}/announce",
        headers=tpo_headers,
        json={
            "audience": "shortlisted_only",
            "title": "Reporting Time Update",
            "message": "Please report at Lab 204 by 9:30 AM.",
            "send_email": False,
        },
    )
    assert ann_resp.status_code == 200
    assert ann_resp.json()["data"]["recipients_notified"] == 1

    notifs = list(db_session.scalars(select(StudentNotification)).all())
    assert len(notifs) >= 2


def test_tpo_applicant_phone_fallback_from_resume_analysis(
    client: TestClient, db_session: Session
) -> None:
    _create_approved_tpo(db_session, "tpo_phone@college.edu")
    student = _create_verified_student(db_session, "student_phone@college.edu")

    tpo_headers = _login_headers(client, "tpo_phone@college.edu", "TpoPass123!", tpo=True)
    stu_headers = _login_headers(client, "student_phone@college.edu", "StudentPass123!")

    # Student profile has no manual contact_phone yet, but uploaded resume extracted a phone number
    prof_resp = client.put(
        "/api/v1/profiles/me",
        headers=stu_headers,
        json={
            "full_name": "Riya Deshmukh",
            "education_level": "undergraduate",
            "institution": "PICT Pune",
            "branch": "IT",
            "graduation_year": 2026,
            "skills": [],
            "interests": [],
            "projects": [],
            "experience": [],
            "career_preferences": {"cgpa": 8.4, "active_backlogs": 0},
        },
    )
    assert prof_resp.status_code == 200, prof_resp.text

    db_session.add(
        ResumeAnalysis(
            user_id=student.id,
            file_name="riya_cv.pdf",
            extracted_skills=["Python"],
            missing_keywords=[],
            autofill_data={"phone": "+91 9123456789"},
        )
    )
    db_session.commit()

    opp_resp = client.post(
        "/api/v1/tpo/opportunities",
        headers=tpo_headers,
        json={
            "title": "Graduate Trainee",
            "company": "Acme Corp",
            "opportunity_type": "graduate_trainee",
            "location": "Pune",
            "remote_type": "hybrid",
            "description": "Backend engineering role for fresh graduates.",
            "accept_portal_applications": True,
            "publish_immediately": True,
            "deadline_at": (datetime.now(UTC) + timedelta(days=5)).isoformat(),
        },
    )
    assert opp_resp.status_code == 201, opp_resp.text
    opp_id = opp_resp.json()["data"]["id"]

    apply_resp = client.post(
        f"/api/v1/jobs/{opp_id}/campus-apply",
        headers=stu_headers,
        json={"cover_note": "Interested in backend systems."},
    )
    assert apply_resp.status_code == 201

    roster = client.get(f"/api/v1/tpo/opportunities/{opp_id}/applicants", headers=tpo_headers)
    assert roster.status_code == 200
    assert roster.json()["data"][0]["contact_phone"] == "+91 9123456789"

    xlsx_resp = client.get(
        f"/api/v1/tpo/opportunities/{opp_id}/applicants/export?format=xlsx",
        headers=tpo_headers,
    )
    assert xlsx_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(xlsx_resp.content)) as zf:
        sheet1 = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "Riya Deshmukh" in sheet1
        assert "+91 9123456789" in sheet1


def test_h4_h5_public_portfolio_and_skill_verification_quiz(
    client: TestClient, db_session: Session
) -> None:
    _create_verified_student(db_session, "student_h45@college.edu")
    headers = _login_headers(client, "student_h45@college.edu", "StudentPass123!")

    # Ensure Python canonical skill exists
    if not db_session.scalar(select(Skill).where(Skill.slug == "python")):
        db_session.add(Skill(slug="python", name="Python", category="technical", aliases=[]))
        db_session.commit()

    # Claim portfolio slug & verify reserved slug rejection
    reserved = client.patch(
        "/api/v1/profiles/me/portfolio-slug",
        headers=headers,
        json={"portfolio_slug": "admin"},
    )
    assert reserved.status_code == 422

    slug_ok = client.patch(
        "/api/v1/profiles/me/portfolio-slug",
        headers=headers,
        json={"portfolio_slug": "kavya-backend-dev"},
    )
    assert slug_ok.status_code == 200
    assert slug_ok.json()["data"]["portfolio_slug"] == "kavya-backend-dev"

    # Add visible tracker project
    proj_resp = client.post(
        "/api/v1/projects/student",
        headers=headers,
        json={
            "title": "FastAPI Placement Analytics",
            "status": "completed",
            "github_url": "https://github.com/kavya/placement-analytics",
            "is_portfolio_visible": True,
        },
    )
    assert proj_resp.status_code == 201

    # Take Python verification quiz & pass (and verify quiz overview endpoint)
    overview_resp = client.get("/api/v1/skills/quizzes", headers=headers)
    assert overview_resp.status_code == 200
    assert len(overview_resp.json()["data"]) >= 1
    quiz_resp = client.get("/api/v1/skills/python/quiz", headers=headers)
    assert quiz_resp.status_code == 200
    questions = quiz_resp.json()["data"]["questions"]
    assert len(questions) >= 5
    # Verify correct_index is NOT exposed to quiz taker
    assert "correct_index" not in questions[0]

    # Seed bank for python has answers [1, 2, 1, 2, 0]
    expected_ans = [1, 2, 1, 2, 0]
    answers = {q["id"]: expected_ans[idx] for idx, q in enumerate(questions[:5])}
    submit_resp = client.post(
        "/api/v1/skills/python/quiz/submit",
        headers=headers,
        json={"answers": answers},
    )
    assert submit_resp.status_code == 200
    assert submit_resp.json()["data"]["passed"] is True
    assert submit_resp.json()["data"]["skill_verified"] is True

    # Profile update preserves verified status
    put_resp = client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "full_name": "Kavya Nair",
            "education_level": "undergraduate",
            "institution": "COEP Tech",
            "branch": "Computer Engineering",
            "graduation_year": 2026,
            "skills": [{"name": "Python", "proficiency": "advanced"}],
        },
    )
    assert put_resp.status_code == 200
    py_skill = [s for s in put_resp.json()["data"]["skills"] if s["slug"] == "python"][0]
    assert py_skill["is_verified"] is True

    # Unauthenticated public portfolio lookup succeeds and strips email/PII
    public_resp = client.get("/api/v1/portfolio/kavya-backend-dev")
    assert public_resp.status_code == 200
    body = public_resp.json()["data"]
    assert "email" not in body
    assert body["full_name"] == "Kavya Nair"
    assert body["verified_skills_count"] == 1
    assert body["projects"][0]["title"] == "FastAPI Placement Analytics"


def test_h6_ai_sse_streaming_endpoint(client: TestClient, db_session: Session) -> None:
    _create_verified_student(db_session, "student_h6@college.edu")
    headers = _login_headers(client, "student_h6@college.edu", "StudentPass123!")

    conv_resp = client.post(
        "/api/v1/ai/conversations",
        headers=headers,
        json={"title": "Streaming Test"},
    )
    assert conv_resp.status_code == 201
    conv_id = conv_resp.json()["data"]["id"]

    with client.stream(
        "POST",
        f"/api/v1/ai/conversations/{conv_id}/messages/stream",
        headers=headers,
        json={"content": "How should I prepare for SQL interviews?"},
    ) as stream_resp:
        assert stream_resp.status_code == 200
        assert "text/event-stream" in stream_resp.headers["content-type"]
        raw_text = "".join(stream_resp.iter_text())
        assert '"type": "chunk"' in raw_text
        assert '"type": "done"' in raw_text


def test_h7_oauth_flow_token_sealing_and_github_import(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    # Verify token sealing roundtrip
    sealed = seal_secret_token("gho_secret_sample_token_123")
    assert sealed is not None
    assert "gho_secret_sample_token_123" not in sealed
    assert unseal_secret_token(sealed) == "gho_secret_sample_token_123"

    settings = get_settings()
    monkeypatch.setattr(settings, "github_client_id", "test_gh_client")
    monkeypatch.setattr(settings, "github_client_secret", "test_gh_secret")

    auth_url_resp = client.get(
        "/api/v1/auth/oauth/github?redirect_uri=http://localhost:5173/auth/oauth/callback?provider=github"
    )
    assert auth_url_resp.status_code == 200
    state = auth_url_resp.json()["data"]["state"]
    assert "github.com/login/oauth/authorize" in auth_url_resp.json()["data"]["authorize_url"]

    def _mock_transport(request: httpx.Request) -> httpx.Response:
        if request.url.host == "github.com":
            return httpx.Response(200, json={"access_token": "gho_live_mock_999"})
        if request.url.path == "/user":
            return httpx.Response(
                200,
                json={
                    "id": 424242,
                    "login": "aarav-dev",
                    "email": "aarav.oauth@example.edu",
                    "name": "Aarav OAuth",
                },
            )
        return httpx.Response(200, json=[])

    mock_http = httpx.Client(transport=httpx.MockTransport(_mock_transport))
    user = oauth_service.exchange_oauth_code(
        db_session,
        "github",
        code="code123",
        state=state,
        http_client=mock_http,
    )
    assert user.email == "aarav.oauth@example.edu"
    assert user.is_verified is True

    # Sign in cleanly on a verified test account for import endpoint check
    stu = _create_verified_student(db_session, "student_gh_import@college.edu")
    headers = _login_headers(client, stu.email, "StudentPass123!")

    import_resp = client.post(
        "/api/v1/projects/import-github",
        headers=headers,
        json={
            "repos": [
                {
                    "name": "pathpilot-demo",
                    "html_url": "https://github.com/aarav/pathpilot-demo",
                    "description": "Career analytics API",
                    "language": "Python",
                }
            ]
        },
    )
    assert import_resp.status_code == 201
    assert len(import_resp.json()["data"]) == 1
    assert import_resp.json()["data"][0]["is_portfolio_visible"] is True

    # Re-importing the same repo URL deduplicates cleanly
    dup_resp = client.post(
        "/api/v1/projects/import-github",
        headers=headers,
        json={
            "repos": [
                {
                    "name": "pathpilot-demo",
                    "html_url": "https://github.com/aarav/pathpilot-demo",
                }
            ]
        },
    )
    assert dup_resp.status_code == 201
    assert dup_resp.json()["data"] == []
