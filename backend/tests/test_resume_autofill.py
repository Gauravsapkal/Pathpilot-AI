import io
import zipfile
from urllib.parse import parse_qs, urlparse

import pymupdf
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.models.auth import User
from app.services.email_service import get_dev_outbox


def _extract_latest_token(recipient_email: str) -> str:
    matches = [
        item for item in get_dev_outbox() if item["to"].lower() == recipient_email.lower()
    ]
    assert matches, f"No email captured for {recipient_email}"
    parsed = urlparse(matches[-1]["action_url"])
    return parse_qs(parsed.query)["token"][0]


def _make_pdf_bytes(lines: list[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line, fontsize=11)
        y += 18
    buf = doc.tobytes()
    doc.close()
    return buf


def _make_docx_bytes(lines: list[str]) -> bytes:
    paras = "".join(
        f"<w:p><w:r><w:t>{line.replace('&', '&amp;').replace('<', '&lt;')}</w:t></w:r></w:p>"
        for line in lines
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{paras}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr("word/document.xml", xml)
    return buf.getvalue()


def _register_verified_student(client: TestClient, email: str, name: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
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
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


def test_pdf_and_docx_resume_extraction_preview_and_safe_merge(
    client: TestClient,
    db_session,
) -> None:
    admin = User(
        email="admin_phase_g@pathpilot.edu",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        is_verified=True,
        is_active=True,
        age_confirmed=True,
    )
    db_session.add(admin)
    db_session.commit()

    headers_a = _register_verified_student(client, "student.g1@example.edu", "Student G1")
    headers_b = _register_verified_student(client, "student.g2@example.edu", "Student G2")

    # 1. Invalid file uploads are cleanly rejected
    bad_sig = client.post(
        "/api/v1/profiles/me/autofill-preview",
        headers=headers_a,
        files={"file": ("evil.pdf", b"NOT_A_PDF_OR_DOCX_CONTENT", "application/pdf")},
    )
    assert bad_sig.status_code == 400

    # 2. DOCX resume analysis stores structured autofill preview
    docx_lines = [
        "Riya Deshmukh",
        "Pune, India | riya.resume@example.edu | +91 98220 99887",
        "Education",
        "B.Tech in Computer Science, COEP Technological University (2026)",
        "Skills",
        "Python, FastAPI, React, PostgreSQL, Docker",
        "Projects",
        "Campus Placement Portal: Built REST APIs with FastAPI and PostgreSQL https://github.com/riya/campus",
        "Experience",
        "Backend Intern at CloudMatrix Labs (May 2025 - Jul 2025)",
    ]
    docx_bytes = _make_docx_bytes(docx_lines)
    analyze_res = client.post(
        "/api/v1/resumes/analyze",
        headers=headers_a,
        files={
            "file": (
                "riya_resume.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"target_career_id": "data-analyst", "retain_pdf": "false"},
    )
    assert analyze_res.status_code == 201
    analysis = analyze_res.json()["data"]
    analysis_id = analysis["id"]
    assert analysis["autofill_preview"]["full_name"] == "Riya Deshmukh"
    assert analysis["autofill_preview"]["branch"] == "Computer Science (CSE)"
    assert analysis["autofill_preview"]["graduation_year"] == 2026
    assert "Python" in [s["name"] for s in analysis["autofill_preview"]["skills"]]
    assert len(analysis["autofill_preview"]["projects"]) >= 1
    assert len(analysis["autofill_preview"]["experience"]) >= 1

    # 3. Cross-student ownership check on saved analysis autofill preview
    other_preview = client.post(
        "/api/v1/profiles/me/autofill-preview",
        headers=headers_b,
        data={"analysis_id": analysis_id},
    )
    assert other_preview.status_code == 403

    # 4. Pre-populate Student A with existing branch + skill to confirm safe non-destructive merge
    pre_upd = client.put(
        "/api/v1/profiles/me",
        headers=headers_a,
        json={
            "full_name": "Riya A. Deshmukh",
            "education_level": "undergraduate",
            "institution": None,
            "branch": "Information Technology",
            "graduation_year": None,
            "location": None,
            "skills": [{"name": "SQL", "proficiency": "advanced"}],
            "interests": [],
            "projects": [],
            "experience": [],
            "career_preferences": {
                "target_roles": [],
                "work_modes": [],
                "preferred_locations": [],
                "weekly_study_hours": 10,
            },
        },
    )
    assert pre_upd.status_code == 200
    initial_pct = pre_upd.json()["data"]["completion_pct"]

    # Preview from PDF upload directly
    pdf_bytes = _make_pdf_bytes(docx_lines)
    preview_res = client.post(
        "/api/v1/profiles/me/autofill-preview",
        headers=headers_a,
        files={"file": ("riya_cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert preview_res.status_code == 200
    preview_data = preview_res.json()["data"]
    assert "branch" in preview_data["existing_non_empty_fields"]
    assert "institution" in preview_data["will_update_fields"]

    # 5. Apply in SAFE MERGE mode (skipping experience cleanly)
    extracted = preview_data["extracted"]
    apply_res = client.post(
        "/api/v1/profiles/me/autofill-apply",
        headers=headers_a,
        json={
            "full_name": extracted["full_name"],
            "education_level": extracted["education_level"],
            "institution": extracted["institution"],
            "branch": extracted["branch"],
            "graduation_year": extracted["graduation_year"],
            "location": extracted["location"],
            "skills": extracted["skills"],
            "interests": extracted["interests"],
            "projects": extracted["projects"],
            "experience": extracted["experience"],
            "target_roles": extracted["target_roles"],
            "apply_basic_info": True,
            "apply_education": True,
            "apply_skills": True,
            "apply_projects": True,
            "apply_experience": False,
            "merge_mode": "merge",
            "source_file_name": "riya_cv.pdf",
        },
    )
    assert apply_res.status_code == 200
    merged = apply_res.json()["data"]

    # Existing non-empty full_name & branch MUST NOT be blindly overwritten in merge mode
    assert merged["full_name"] == "Riya A. Deshmukh"
    assert merged["branch"] == "Information Technology"
    # Blank fields & lists were cleanly populated
    assert merged["graduation_year"] == 2026
    assert merged["location"] is not None
    assert "COEP" in (merged["institution"] or "")
    skill_names = {s["name"] for s in merged["skills"]}
    assert {"SQL", "Python", "FastAPI"}.issubset(skill_names)
    assert len(merged["projects"]) >= 1
    assert merged["experience"] == []  # skipped because apply_experience=False
    assert merged["completion_pct"] > initial_pct

    # Audit log recorded
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin_phase_g@pathpilot.edu", "password": "AdminPass123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['data']['access_token']}"}
    audits = client.get("/api/v1/admin/audit-logs?limit=10", headers=admin_headers).json()["data"]
    assert any(a["action"] == "profile.resume_autofill_applied" for a in audits)
