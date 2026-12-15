import re
import uuid
from functools import lru_cache
from pathlib import Path

import spacy
from fastapi import HTTPException, status
from spacy.matcher import PhraseMatcher
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.integrations.jobs.normalizer import extract_required_skills
from app.integrations.llm.registry import request_gemini_json
from app.integrations.storage.s3 import PrivateObjectStorage
from app.models.ai import ResumeAnalysis
from app.models.auth import User
from app.models.career import Career, CareerSkill
from app.models.profile import Skill
from app.schemas.ai import (
    BulletUpgradeSuggestion,
    MissingSkillRecommendation,
    ResumeAnalysisRead,
    ResumeProReport,
    ResumeSectionDiagnostic,
    ResumeTailorRequest,
    TailoredResumeData,
    TailoredResumeExperience,
    TailoredResumeProject,
    TailoredSkillCategory,
)
from app.schemas.profile import (
    ExperienceEntry,
    ProjectEntry,
    ResumeAutofillData,
    ResumeAutofillPreviewData,
)
from app.services import profile_service
from app.services.career_seed import ensure_default_careers
from app.services.resume_autofill_parser import (
    enhance_autofill_with_gemini,
    extract_resume_text,
    parse_autofill_from_text,
    validate_is_resume_document,
)

_EDU_LINE_RE = re.compile(
    r"\b(b\.?tech|b\.?e\.?|b\.?sc|m\.?tech|m\.?sc|bca|mca|diploma|bachelor|master|"
    r"university|institute|college|class\s*12|class\s*10|high school|cgpa|gpa|polytechnic)\b",
    re.IGNORECASE,
)

_SECTION_STOP_RE = re.compile(
    r"^(education|skills|technical skills|experience|work experience|certifications|"
    r"achievements|languages|summary|objective)\b[:\s]*$",
    re.IGNORECASE,
)


@lru_cache
def _get_spacy_nlp() -> spacy.language.Language:
    return spacy.blank("en")


def _extract_skills_with_spacy(text: str, known_skills: list[str]) -> list[str]:
    """Use spaCy PhraseMatcher + canonical normalizer to extract skills cleanly."""
    nlp = _get_spacy_nlp()
    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    patterns = [nlp.make_doc(skill) for skill in known_skills if skill.strip()]
    if patterns:
        matcher.add("CANONICAL_SKILLS", patterns)

    doc = nlp(text[:40000])
    matched_by_spacy: list[str] = []
    seen_lower: set[str] = set()
    for _match_id, start, end in matcher(doc):
        span_text = doc[start:end].text.strip()
        lowered = span_text.lower()
        if lowered not in seen_lower:
            canonical = next((s for s in known_skills if s.lower() == lowered), span_text)
            matched_by_spacy.append(canonical)
            seen_lower.add(lowered)

    extra = extract_required_skills("Resume", text, [], known_skills)
    for sk in extra:
        if sk.lower() not in seen_lower:
            matched_by_spacy.append(sk)
            seen_lower.add(sk.lower())

    return matched_by_spacy[:25]


def _extract_education_and_projects(text: str) -> tuple[list[str], list[str]]:
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines() if line.strip()]
    education: list[str] = []
    projects: list[str] = []

    in_projects = False
    for line in lines:
        lowered = line.lower().rstrip(":")
        if lowered in {"projects", "academic projects", "personal projects", "key projects"}:
            in_projects = True
            continue
        if in_projects and _SECTION_STOP_RE.match(lowered):
            in_projects = False

        if _EDU_LINE_RE.search(line) and line not in education and len(education) < 6:
            education.append(line[:180])

        if in_projects and len(line) >= 8 and len(projects) < 8:
            cleaned = line.lstrip("•-* ").strip()
            if cleaned and cleaned not in projects:
                projects.append(cleaned[:180])

    if not projects:
        for line in lines:
            if any(
                kw in line.lower()
                for kw in ("built ", "developed ", "designed ", "github.com", "project:")
            ):
                cleaned = line.lstrip("•-* ").strip()
                if cleaned not in projects and len(projects) < 6:
                    projects.append(cleaned[:180])

    return education, projects


def _resolve_target_career(db: Session, identifier: str | None) -> Career | None:
    if not identifier or not identifier.strip():
        return None
    ensure_default_careers(db)
    raw = identifier.strip()
    try:
        cid = uuid.UUID(raw)
        career = db.scalar(
            select(Career)
            .options(joinedload(Career.skills).joinedload(CareerSkill.skill))
            .where(Career.id == cid, Career.is_active.is_(True))
        )
    except ValueError:
        career = db.scalar(
            select(Career)
            .options(joinedload(Career.skills).joinedload(CareerSkill.skill))
            .where(Career.slug == raw.lower(), Career.is_active.is_(True))
        )
    if career is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target career not found")
    return career


def _serialize_analysis(row: ResumeAnalysis) -> ResumeAnalysisRead:
    if row.pdf_retained and row.storage_key:
        retention_notice = "File archived securely in private storage per your explicit opt-in."
    else:
        retention_notice = (
            "Ephemeral processing complete: uploaded resume was analyzed in memory and discarded."
        )
    autofill_obj = (
        ResumeAutofillData.model_validate(row.autofill_data) if row.autofill_data else None
    )
    pro_report_obj = ResumeProReport.model_validate(row.pro_report) if row.pro_report else None
    return ResumeAnalysisRead(
        id=row.id,
        file_name=row.file_name,
        target_career_id=row.target_career_id,
        target_career_title=row.target_career.title if row.target_career else None,
        extracted_skills=list(row.extracted_skills or []),
        extracted_education=list(row.extracted_education or []),
        extracted_projects=list(row.extracted_projects or []),
        missing_keywords=list(row.missing_keywords or []),
        suggestions=list(row.suggestions or []),
        keyword_overlap_pct=row.keyword_overlap_pct,
        pdf_retained=row.pdf_retained,
        retention_notice=retention_notice,
        autofill_preview=autofill_obj,
        pro_report=pro_report_obj,
        created_at=row.created_at,
    )


def _build_pro_report(
    *,
    extracted_text: str,
    autofill: ResumeAutofillData,
    extracted_skills: list[str],
    extracted_education: list[str],
    extracted_projects: list[str],
    missing_keywords: list[str],
    target_career: Career | None,
    overlap_pct: int,
    ai_data_consent: bool,
) -> ResumeProReport:
    words = re.findall(r"[A-Za-z0-9_+#.-]+", extracted_text)
    word_count = len(words)
    quantified_matches = re.findall(
        r"\b\d+(?:\.\d+)?\s*(?:%|\b(?:ms|s|x|k\+?|m\+?|users?|requests?|records?|hours?|days?)\b)",
        extracted_text,
        re.I,
    )
    quantified_count = len(quantified_matches)

    has_contact = bool(autofill.detected_email or autofill.phone or autofill.location)
    has_summary = bool(
        re.search(r"\b(summary|objective|profile|about me)\b", extracted_text[:1200], re.I)
    )
    has_edu = bool(extracted_education or autofill.institution or autofill.branch)
    has_skills = len(extracted_skills) >= 3
    has_projects = bool(extracted_projects or autofill.projects)
    has_exp = bool(autofill.experience)

    present_sections = sum([has_contact, has_summary, has_edu, has_skills, has_projects, has_exp])
    section_completeness_pct = min(100, round((present_sections / 6) * 100))

    impact_points = min(
        100,
        (35 if has_projects else 10)
        + (25 if has_exp else 0)
        + min(30, quantified_count * 10)
        + (10 if any(p.url for p in autofill.projects) else 0),
    )
    ats_readability_pct = min(
        100,
        (45 if 120 <= word_count <= 950 else (30 if word_count >= 35 else 15))
        + (30 if has_edu and has_skills else 15)
        + (25 if has_contact else 10),
    )

    overall_score = round(
        overlap_pct * 0.40
        + section_completeness_pct * 0.25
        + impact_points * 0.20
        + ats_readability_pct * 0.15
    )

    if overall_score >= 78:
        verdict = "Strong Role Fit — Ready for Final Polish"
    elif overall_score >= 55:
        verdict = "Solid Foundation — Close Key Role Gaps"
    else:
        verdict = "Needs Role Tailoring & Project Impact"

    diagnostics: list[ResumeSectionDiagnostic] = [
        ResumeSectionDiagnostic(
            section="Contact & Header",
            status="strong"
            if (autofill.detected_email and autofill.phone)
            else ("needs_work" if has_contact else "missing"),
            summary=(
                "Email and contact details detected cleanly."
                if (autofill.detected_email and autofill.phone)
                else "Partial header info detected."
                if has_contact
                else "No clear email or phone detected."
            ),
            recommendation=(
                "Keep email, city/region, GitHub, and LinkedIn on one clean header line."
            ),
        ),
        ResumeSectionDiagnostic(
            section="Professional Summary",
            status="strong" if has_summary else "missing",
            summary=(
                "Dedicated summary/objective section found."
                if has_summary
                else "No targeted role summary found at top."
            ),
            recommendation=(
                f"Add a crisp 2–3 line summary aligned with "
                f"{target_career.title if target_career else 'your target role'}."
            ),
        ),
        ResumeSectionDiagnostic(
            section="Education",
            status="strong"
            if (has_edu and autofill.graduation_year)
            else ("needs_work" if has_edu else "missing"),
            summary=(
                f"{len(extracted_education) or 1} academic entry detected."
                if has_edu
                else "Missing structured degree/graduation year."
            ),
            recommendation="Include degree, branch, institution, graduation year, and CGPA.",
        ),
        ResumeSectionDiagnostic(
            section="Technical Skills",
            status="strong"
            if len(extracted_skills) >= 6
            else ("needs_work" if extracted_skills else "missing"),
            summary=f"{len(extracted_skills)} canonical technical skills extracted.",
            recommendation=(
                f"Group skills cleanly by category and address missing role keywords "
                f"({', '.join(missing_keywords[:3])})."
                if missing_keywords
                else "Well-grouped canonical skills coverage."
            ),
        ),
        ResumeSectionDiagnostic(
            section="Projects & Proof",
            status="strong"
            if (len(extracted_projects) >= 2 and quantified_count >= 1)
            else ("needs_work" if has_projects else "missing"),
            summary=(
                f"{len(autofill.projects) or len(extracted_projects)} project signal(s), "
                f"{quantified_count} metric(s)."
            ),
            recommendation=(
                "Use Action + Tech + Outcome bullets with numbers (latency, accuracy, users) "
                "and GitHub links."
            ),
        ),
        ResumeSectionDiagnostic(
            section="Experience & Internships",
            status="strong" if has_exp else "needs_work",
            summary=(
                f"{len(autofill.experience)} experience entry(s) extracted."
                if has_exp
                else "No formal internship/work experience section detected yet."
            ),
            recommendation=(
                "Highlight measurable deliverables in each role, or showcase capstone/open-source "
                "team contributions."
            ),
        ),
    ]

    role_label = target_career.title if target_career else "your target role"
    missing_plan: list[MissingSkillRecommendation] = [
        MissingSkillRecommendation(
            skill=sk,
            priority="core" if idx < 4 else "recommended",
            integration_tip=(
                f"Integrate {sk} into your Technical Skills section and highlight a mini-project "
                f"or workflow demonstrating {sk} for {role_label}."
            ),
        )
        for idx, sk in enumerate(missing_keywords[:10])
    ]

    bullet_upgrades: list[BulletUpgradeSuggestion] = []
    for proj in autofill.projects[:2]:
        bullet_upgrades.append(
            BulletUpgradeSuggestion(
                original=f"{proj.title}: {proj.description}"[:180],
                improved=(
                    f"Engineered {proj.title} using "
                    f"{', '.join(extracted_skills[:3]) or 'modern stack'}, improving workflow "
                    "reliability and delivering verifiable end-to-end results."
                ),
                reason=(
                    "Leads with a strong action verb, names core technologies, and frames impact."
                ),
            )
        )
    if not bullet_upgrades and extracted_projects:
        bullet_upgrades.append(
            BulletUpgradeSuggestion(
                original=extracted_projects[0][:180],
                improved=(
                    f"Built and deployed {extracted_projects[0][:80]} with measurable validation "
                    "and clean documentation."
                ),
                reason="Turns a plain description into an achievement-focused ATS bullet.",
            )
        )

    top_skills_preview = ", ".join(extracted_skills[:4]) or "software engineering"
    summary_draft = (
        f"Motivated {autofill.branch or 'technology'} candidate targeting {role_label} roles, "
        f"with hands-on foundations in {top_skills_preview}. Proven ability to build structured "
        f"projects and rapidly bridge emerging role requirements."
    )

    if ai_data_consent and (missing_keywords or extracted_projects or autofill.projects):
        ai_report = request_gemini_json(
            ai_data_consent=True,
            system_prompt=(
                "You are a senior technical recruiter & resume strategist. Given anonymized resume "
                "metrics and target role keywords, return strict JSON: "
                '{"verdict": str, "summary_draft": str, '
                '"missing_skill_tips": {"<skill>": str}, '
                '"bullet_upgrades": [{"original": str, "improved": str, "reason": str}]}. '
                "Never invent fake employers or degrees."
            ),
            user_prompt=(
                f"Target Role: {role_label}\n"
                f"Extracted Skills: {', '.join(extracted_skills[:18]) or 'none'}\n"
                f"Missing Skills: {', '.join(missing_keywords[:8]) or 'none'}\n"
                "Sample Projects: "
                f"{[p.title + ': ' + p.description[:120] for p in autofill.projects[:3]]}\n"
                f"Project Lines: {extracted_projects[:3]}\n"
                f"Quantified metrics count: {quantified_count}"
            ),
            max_output_tokens=900,
            temperature=0.25,
        )
        if ai_report:
            if isinstance(ai_report.get("verdict"), str) and ai_report["verdict"].strip():
                verdict = ai_report["verdict"].strip()[:120]
            if (
                isinstance(ai_report.get("summary_draft"), str)
                and ai_report["summary_draft"].strip()
            ):
                summary_draft = ai_report["summary_draft"].strip()[:500]
            tips_map = ai_report.get("missing_skill_tips")
            if isinstance(tips_map, dict):
                lower_tips = {str(k).lower(): str(v).strip()[:220] for k, v in tips_map.items()}
                for rec in missing_plan:
                    if rec.skill.lower() in lower_tips and lower_tips[rec.skill.lower()]:
                        rec.integration_tip = lower_tips[rec.skill.lower()]
            raw_upgrades = ai_report.get("bullet_upgrades")
            if isinstance(raw_upgrades, list):
                ai_bullets: list[BulletUpgradeSuggestion] = []
                for item in raw_upgrades[:3]:
                    if isinstance(item, dict) and item.get("improved"):
                        ai_bullets.append(
                            BulletUpgradeSuggestion(
                                original=str(item.get("original") or "Existing project item")[:200],
                                improved=str(item["improved"]).strip()[:280],
                                reason=str(item.get("reason") or "AI ATS optimization")[:180],
                            )
                        )
                if ai_bullets:
                    bullet_upgrades = ai_bullets

    return ResumeProReport(
        document_verdict=verdict,
        overall_score=max(5, min(100, overall_score)),
        role_skill_match_pct=max(0, min(100, overlap_pct)),
        section_completeness_pct=section_completeness_pct,
        impact_strength_pct=impact_points,
        ats_readability_pct=ats_readability_pct,
        word_count=word_count,
        quantified_bullets_count=quantified_count,
        section_diagnostics=diagnostics,
        missing_skill_plan=missing_plan,
        bullet_upgrades=bullet_upgrades,
        professional_summary_draft=summary_draft,
    )


def analyze_resume_pdf(
    db: Session,
    user: User,
    *,
    file_bytes: bytes,
    filename: str,
    target_career_identifier: str | None = None,
    retain_pdf: bool = False,
    storage: PrivateObjectStorage | None = None,
) -> ResumeAnalysisRead:
    """Validate and extract resume text ephemerally from PDF or DOCX via PyMuPDF/XML + spaCy."""
    settings = get_settings()
    safe_filename = Path(filename or "resume.pdf").name[:200] or "resume.pdf"

    if retain_pdf and not user.ai_data_consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Enable AI & Data Consent in Settings before opting into PDF retention",
        )

    extracted_text, file_type = extract_resume_text(
        file_bytes,
        safe_filename,
        max_bytes=settings.resume_max_bytes,
        max_pages=settings.resume_max_pages,
    )

    ensure_default_careers(db)
    target_career = _resolve_target_career(db, target_career_identifier)
    known_skills = list(db.scalars(select(Skill.name)).all())

    extracted_skills = _extract_skills_with_spacy(extracted_text, known_skills)
    validate_is_resume_document(extracted_text, matched_skill_count=len(extracted_skills))
    extracted_education, extracted_projects = _extract_education_and_projects(extracted_text)
    autofill_payload = parse_autofill_from_text(
        extracted_text,
        known_skills=known_skills,
        extract_skills_fn=_extract_skills_with_spacy,
        filename=safe_filename,
        file_type=file_type,
    )
    autofill_payload = enhance_autofill_with_gemini(
        extracted_text,
        autofill_payload,
        ai_data_consent=bool(user.ai_data_consent),
    )

    extracted_lower = {s.lower() for s in extracted_skills}
    missing_keywords: list[str] = []
    if target_career is not None:
        career_skill_names = [
            cs.skill.name for cs in target_career.skills if cs.skill and cs.skill.name
        ]
        matched_count = sum(1 for name in career_skill_names if name.lower() in extracted_lower)
        missing_keywords = [
            name for name in career_skill_names if name.lower() not in extracted_lower
        ]
        overlap_pct = (
            round((matched_count / len(career_skill_names)) * 100) if career_skill_names else 50
        )
    else:
        overlap_pct = min(100, len(extracted_skills) * 14) if extracted_skills else 15

    suggestions: list[str] = []
    if missing_keywords and target_career is not None:
        missing_preview = ", ".join(missing_keywords[:4])
        suggestions.append(
            f"Add verifiable projects or coursework demonstrating {missing_preview} "
            f"for {target_career.title}."
        )
    if not extracted_education:
        suggestions.append(
            "Include a clear Education section with degree/diploma, branch, and graduation year."
        )
    if not extracted_projects:
        suggestions.append(
            "Add a dedicated Projects section detailing tools used, problem solved, and outcomes."
        )
    if len(extracted_skills) < 4:
        suggestions.append(
            "List your core technical skills explicitly in a scannable Skills section."
        )
    if not suggestions:
        suggestions.append(
            "Strong canonical coverage—quantify impact with metrics (latency, accuracy, users) "
            "on your top 2 projects."
        )

    if user.ai_data_consent:
        ai_suggestions = request_gemini_json(
            ai_data_consent=True,
            system_prompt=(
                "You are PathPilot AI Resume Coach. Return strict JSON "
                '{"suggestions": [str]} with 3 to 4 concise, actionable, '
                "student-friendly resume improvements grounded ONLY in the anonymized "
                "skills, missing keywords, and target career metadata provided."
            ),
            user_prompt=(
                f"Target Career: "
                f"{target_career.title if target_career else 'General Software/Tech'}\n"
                f"Extracted Skills ({len(extracted_skills)}): "
                f"{', '.join(extracted_skills[:20]) or 'none'}\n"
                f"Missing Target Keywords: {', '.join(missing_keywords[:12]) or 'none'}\n"
                f"Education lines detected: {len(extracted_education)}\n"
                f"Projects detected: {len(extracted_projects)}\n"
                f"Baseline overlap: {overlap_pct}%"
            ),
            max_output_tokens=500,
            temperature=0.3,
        )
        raw_suggestions = ai_suggestions.get("suggestions") if ai_suggestions else None
        if isinstance(raw_suggestions, list):
            cleaned_ai = [
                str(s).strip()[:280] for s in raw_suggestions if isinstance(s, str) and s.strip()
            ][:4]
            if cleaned_ai:
                suggestions = cleaned_ai

    storage_key: str | None = None
    pdf_retained = False
    if retain_pdf and user.ai_data_consent:
        store = storage or PrivateObjectStorage()
        storage_key = store.upload_private_pdf(user.id, file_bytes)
        pdf_retained = storage_key is not None

    pro_report = _build_pro_report(
        extracted_text=extracted_text,
        autofill=autofill_payload,
        extracted_skills=extracted_skills,
        extracted_education=extracted_education,
        extracted_projects=extracted_projects,
        missing_keywords=missing_keywords,
        target_career=target_career,
        overlap_pct=overlap_pct,
        ai_data_consent=bool(user.ai_data_consent),
    )

    row = ResumeAnalysis(
        user_id=user.id,
        target_career_id=target_career.id if target_career else None,
        file_name=safe_filename,
        storage_key=storage_key,
        extracted_skills=extracted_skills,
        extracted_education=extracted_education,
        extracted_projects=extracted_projects,
        missing_keywords=missing_keywords,
        suggestions=suggestions,
        keyword_overlap_pct=overlap_pct,
        pdf_retained=pdf_retained,
        autofill_data=autofill_payload.model_dump(),
        pro_report=pro_report.model_dump(),
    )
    db.add(row)
    db.commit()
    loaded = db.scalar(
        select(ResumeAnalysis)
        .options(joinedload(ResumeAnalysis.target_career))
        .where(ResumeAnalysis.id == row.id)
    )
    assert loaded is not None
    return _serialize_analysis(loaded)


def list_resume_analyses(db: Session, user: User) -> list[ResumeAnalysisRead]:
    """List resume analysis summaries owned strictly by the authenticated student."""
    rows = list(
        db.scalars(
            select(ResumeAnalysis)
            .options(joinedload(ResumeAnalysis.target_career))
            .where(ResumeAnalysis.user_id == user.id)
            .order_by(ResumeAnalysis.created_at.desc())
        ).all()
    )
    return [_serialize_analysis(r) for r in rows]


def delete_resume_analysis(
    db: Session,
    user: User,
    analysis_id: uuid.UUID,
    *,
    storage: PrivateObjectStorage | None = None,
) -> None:
    """Delete an owned resume analysis and any retained private S3 object."""
    row = db.get(ResumeAnalysis, analysis_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Resume analysis not found"
        )
    if row.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this resume analysis",
        )
    if row.storage_key:
        store = storage or PrivateObjectStorage()
        store.delete_object(row.storage_key)

    db.delete(row)
    db.commit()


def preview_resume_autofill(
    db: Session,
    user: User,
    *,
    file_bytes: bytes | None = None,
    filename: str | None = None,
    analysis_id: uuid.UUID | None = None,
) -> ResumeAutofillPreviewData:
    """Extract structured profile candidates from PDF/DOCX or saved analysis without mutating DB."""
    if analysis_id is not None:
        row = db.get(ResumeAnalysis, analysis_id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Resume analysis not found"
            )
        if row.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resume analysis",
            )
        extracted = (
            ResumeAutofillData.model_validate(row.autofill_data)
            if row.autofill_data
            else ResumeAutofillData(source_file_name=row.file_name)
        )
    elif file_bytes is not None:
        settings = get_settings()
        safe_name = Path(filename or "resume.pdf").name[:200] or "resume.pdf"
        text, file_type = extract_resume_text(
            file_bytes,
            safe_name,
            max_bytes=settings.resume_max_bytes,
            max_pages=settings.resume_max_pages,
        )
        ensure_default_careers(db)
        known_skills = list(db.scalars(select(Skill.name)).all())
        pre_skills = _extract_skills_with_spacy(text, known_skills)
        validate_is_resume_document(text, matched_skill_count=len(pre_skills))
        extracted = parse_autofill_from_text(
            text,
            known_skills=known_skills,
            extract_skills_fn=_extract_skills_with_spacy,
            filename=safe_name,
            file_type=file_type,
        )
        extracted = enhance_autofill_with_gemini(
            text,
            extracted,
            ai_data_consent=bool(user.ai_data_consent),
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either a PDF/DOCX resume upload or a saved analysis_id",
        )

    profile = profile_service.get_or_create_profile(db, user)
    existing_non_empty: list[str] = []
    will_update: list[str] = []

    has_custom_name = bool(profile.full_name and profile.full_name != user.email.split("@")[0])
    field_checks: list[tuple[str, bool, bool]] = [
        ("full_name", bool(extracted.full_name), has_custom_name),
        ("institution", bool(extracted.institution), bool(profile.institution)),
        ("branch", bool(extracted.branch), bool(profile.branch)),
        (
            "graduation_year",
            extracted.graduation_year is not None,
            profile.graduation_year is not None,
        ),
        ("location", bool(extracted.location), bool(profile.location)),
        ("skills", bool(extracted.skills), bool(profile.skills)),
        ("projects", bool(extracted.projects), bool(profile.projects)),
        ("experience", bool(extracted.experience), bool(profile.experience)),
    ]
    for name, has_new, has_existing in field_checks:
        if has_existing:
            existing_non_empty.append(name)
        if has_new:
            will_update.append(name)

    return ResumeAutofillPreviewData(
        extracted=extracted,
        will_update_fields=will_update,
        existing_non_empty_fields=existing_non_empty,
    )


def tailor_resume(
    db: Session,
    user: User,
    payload: ResumeTailorRequest,
) -> TailoredResumeData:
    """Create a role-tailored, ATS-ready resume integrating selected missing skills."""
    ensure_default_careers(db)
    profile = profile_service.get_or_create_profile(db, user)

    analysis_row: ResumeAnalysis | None = None
    if payload.analysis_id is not None:
        analysis_row = db.get(ResumeAnalysis, payload.analysis_id)
        if analysis_row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Resume analysis not found"
            )
        if analysis_row.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to tailor from this analysis",
            )

    target_career = _resolve_target_career(
        db,
        payload.target_career_id
        or (
            str(analysis_row.target_career_id)
            if analysis_row and analysis_row.target_career_id
            else None
        ),
    )
    role_title = target_career.title if target_career else "Software & Technology Candidate"

    af_data = (
        ResumeAutofillData.model_validate(analysis_row.autofill_data)
        if analysis_row and analysis_row.autofill_data
        else None
    )

    full_name = (
        (payload.full_name or "").strip()
        or (af_data.full_name if af_data else None)
        or profile.full_name
        or user.email.split("@")[0].title()
    )
    email = (
        (payload.email or "").strip() or (af_data.detected_email if af_data else None) or user.email
    )
    phone = (payload.phone or "").strip() or (af_data.phone if af_data else None) or ""
    location = (
        (payload.location or "").strip()
        or (af_data.location if af_data else None)
        or profile.location
        or ""
    )
    contact_parts = [
        p
        for p in (location, email, phone, payload.linkedin_url, payload.github_url)
        if p and p.strip()
    ]
    contact_line = " · ".join(contact_parts)

    base_skills: list[str] = []
    seen_skills: set[str] = set()
    for s in [
        *[item.name for item in payload.existing_skills],
        *(analysis_row.extracted_skills if analysis_row else []),
        *[link.skill.name for link in profile.skills if link.skill],
    ]:
        clean = s.strip()
        if clean and clean.lower() not in seen_skills:
            base_skills.append(clean)
            seen_skills.add(clean.lower())

    integrated: list[str] = []
    for sk in payload.skills_to_integrate:
        clean = sk.strip()[:60]
        if clean and clean.lower() not in seen_skills:
            integrated.append(clean)
            seen_skills.add(clean.lower())

    education_lines = [line.strip() for line in payload.education_lines if line.strip()]
    if not education_lines and analysis_row and analysis_row.extracted_education:
        education_lines = list(analysis_row.extracted_education)
    if not education_lines and (profile.institution or profile.branch):
        edu_str = " · ".join(
            part
            for part in (
                profile.education_level.replace("_", " ").title(),
                profile.branch,
                profile.institution,
                str(profile.graduation_year) if profile.graduation_year else None,
            )
            if part
        )
        if edu_str:
            education_lines = [edu_str]

    raw_projects: list[ProjectEntry] = list(payload.projects)
    if not raw_projects and af_data and af_data.projects:
        raw_projects = list(af_data.projects)
    if not raw_projects and profile.projects:
        for pr in profile.projects[:6]:
            if isinstance(pr, dict) and pr.get("title"):
                raw_projects.append(
                    ProjectEntry(
                        title=str(pr["title"])[:150],
                        description=str(pr.get("description") or pr["title"])[:600],
                        url=str(pr["url"])[:300] if pr.get("url") else None,
                    )
                )

    raw_experience: list[ExperienceEntry] = list(payload.experience)
    if not raw_experience and af_data and af_data.experience:
        raw_experience = list(af_data.experience)
    if not raw_experience and profile.experience:
        for ex in profile.experience[:6]:
            if isinstance(ex, dict) and ex.get("role"):
                raw_experience.append(
                    ExperienceEntry(
                        role=str(ex["role"])[:120],
                        organization=str(ex.get("organization") or "Organization")[:150],
                        duration=str(ex.get("duration") or "")[:80],
                    )
                )

    # Deterministic baseline tailored output
    top_stack = base_skills[:4]
    integrated_phrase = (
        f", actively expanding into {', '.join(integrated[:3])}" if integrated else ""
    )
    summary = (payload.summary_override or "").strip() or (
        f"Detail-oriented {role_title} candidate with hands-on proficiency in "
        f"{', '.join(top_stack) or 'modern engineering tools'}{integrated_phrase}. "
        f"Demonstrated track record delivering structured technical projects with clean "
        f"architecture and measurable impact."
    )
    headline_skills = (base_skills + integrated)[:4]
    headline = f"{role_title} | {' · '.join(headline_skills)}" if headline_skills else role_title

    skill_categories: list[TailoredSkillCategory] = []
    if base_skills:
        skill_categories.append(
            TailoredSkillCategory(category="Core Technical Skills", skills=base_skills[:14])
        )
    if integrated:
        skill_categories.append(
            TailoredSkillCategory(
                category="Target Role Skills (Integrated / In-Progress)",
                skills=integrated[:12],
            )
        )

    upgraded_projects: list[TailoredResumeProject] = [
        TailoredResumeProject(
            title=pr.title,
            tech_stack=(base_skills[:3] + integrated[:1])[:4],
            bullets=[
                f"Engineered {pr.title}: {pr.description.rstrip('.')}.",
                (
                    "Applied "
                    f"{', '.join((base_skills[:2] + integrated[:1]) or ['clean engineering'])}"
                    " to ensure reproducible quality and maintainable execution."
                ),
            ],
            url=pr.url,
        )
        for pr in raw_projects[:5]
    ]

    upgraded_experience: list[TailoredResumeExperience] = [
        TailoredResumeExperience(
            role=ex.role,
            organization=ex.organization,
            duration=ex.duration,
            bullets=[
                f"Contributed as {ex.role} at {ex.organization}, "
                "collaborating on core technical deliverables.",
                "Documented workflows, tested edge cases, and delivered iterative improvements.",
            ],
        )
        for ex in raw_experience[:5]
    ]

    generation_mode: str = "rules_builder"
    if user.ai_data_consent:
        ai_tailored = request_gemini_json(
            ai_data_consent=True,
            system_prompt=(
                "You are an expert ATS Resume Writer. Rewrite and organize the candidate's real "
                "projects, skills, and experience for the target role, naturally integrating the "
                "selected target role skills cleanly. Never invent fake employers, degrees, or "
                "false dates. Return strict JSON: "
                '{"headline": str, "professional_summary": str, '
                '"skill_categories": [{"category": str, "skills": [str]}], '
                '"upgraded_projects": [{"title": str, "tech_stack": [str], "bullets": [str]}], '
                '"upgraded_experience": '
                '[{"role": str, "organization": str, "duration": str, "bullets": [str]}]}.'
            ),
            user_prompt=(
                f"Target Role: {role_title} (Tone: {payload.tone})\n"
                f"Existing Skills: {base_skills[:18]}\n"
                f"Selected Role Skills to Integrate: {integrated[:12]}\n"
                f"Summary Override: {payload.summary_override or 'none'}\n"
                f"Projects: {[p.model_dump() for p in raw_projects[:5]]}\n"
                f"Experience: {[e.model_dump() for e in raw_experience[:5]]}\n"
                f"Education: {education_lines[:4]}"
            ),
            max_output_tokens=1400,
            temperature=0.3,
        )
        if ai_tailored:
            generation_mode = "gemini_ai"
            if isinstance(ai_tailored.get("headline"), str) and ai_tailored["headline"].strip():
                headline = ai_tailored["headline"].strip()[:160]
            if (
                isinstance(ai_tailored.get("professional_summary"), str)
                and ai_tailored["professional_summary"].strip()
                and not (payload.summary_override or "").strip()
            ):
                summary = ai_tailored["professional_summary"].strip()[:700]

            raw_cats = ai_tailored.get("skill_categories")
            if isinstance(raw_cats, list):
                parsed_cats = [
                    TailoredSkillCategory(
                        category=str(c.get("category") or "Skills")[:60],
                        skills=[
                            str(s).strip()[:50] for s in (c.get("skills") or []) if str(s).strip()
                        ][:15],
                    )
                    for c in raw_cats
                    if isinstance(c, dict) and isinstance(c.get("skills"), list)
                ]
                if parsed_cats:
                    skill_categories = parsed_cats

            raw_ai_proj = ai_tailored.get("upgraded_projects")
            if isinstance(raw_ai_proj, list):
                url_by_title = {p.title.lower(): p.url for p in raw_projects}
                parsed_proj = [
                    TailoredResumeProject(
                        title=str(p.get("title") or "Project")[:150],
                        tech_stack=[
                            str(t).strip()[:40]
                            for t in (p.get("tech_stack") or [])
                            if str(t).strip()
                        ][:6],
                        bullets=[
                            str(b).strip()[:260] for b in (p.get("bullets") or []) if str(b).strip()
                        ][:4],
                        url=url_by_title.get(str(p.get("title") or "").lower()),
                    )
                    for p in raw_ai_proj
                    if isinstance(p, dict) and p.get("title")
                ]
                if parsed_proj:
                    upgraded_projects = parsed_proj

            raw_ai_exp = ai_tailored.get("upgraded_experience")
            if isinstance(raw_ai_exp, list):
                parsed_exp = [
                    TailoredResumeExperience(
                        role=str(ex.get("role") or "Role")[:120],
                        organization=str(ex.get("organization") or "Organization")[:150],
                        duration=str(ex.get("duration") or "")[:80],
                        bullets=[
                            str(b).strip()[:260]
                            for b in (ex.get("bullets") or [])
                            if str(b).strip()
                        ][:4],
                    )
                    for ex in raw_ai_exp
                    if isinstance(ex, dict) and ex.get("role")
                ]
                if parsed_exp:
                    upgraded_experience = parsed_exp

    return TailoredResumeData(
        full_name=full_name,
        headline=headline,
        contact_line=contact_line,
        target_role_title=role_title,
        professional_summary=summary,
        skill_categories=skill_categories,
        upgraded_projects=upgraded_projects,
        upgraded_experience=upgraded_experience,
        education=education_lines,
        certifications=[c.strip() for c in payload.certifications if c.strip()],
        integrated_skills=integrated,
        generation_mode=generation_mode,  # type: ignore[arg-type]
    )
