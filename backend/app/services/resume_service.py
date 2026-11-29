import re
import uuid
from functools import lru_cache
from pathlib import Path

import pymupdf
import spacy
from fastapi import HTTPException, status
from spacy.matcher import PhraseMatcher
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.integrations.jobs.normalizer import extract_required_skills
from app.integrations.storage.s3 import PrivateObjectStorage
from app.models.ai import ResumeAnalysis
from app.models.auth import User
from app.models.career import Career, CareerSkill
from app.models.profile import Skill
from app.schemas.ai import ResumeAnalysisRead
from app.services.career_seed import ensure_default_careers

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
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Target career not found"
        )
    return career


def _serialize_analysis(row: ResumeAnalysis) -> ResumeAnalysisRead:
    if row.pdf_retained and row.storage_key:
        retention_notice = "PDF archived securely in private storage per your explicit opt-in."
    else:
        retention_notice = (
            "Ephemeral processing complete: raw PDF was analyzed in memory and discarded."
        )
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
        created_at=row.created_at,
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
    """Validate and extract resume text ephemerally via PyMuPDF + spaCy."""
    settings = get_settings()
    safe_filename = Path(filename or "resume.pdf").name[:200] or "resume.pdf"

    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded PDF file is empty"
        )
    if len(file_bytes) > settings.resume_max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Resume PDF exceeds maximum 5 MB upload limit",
        )
    if not file_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file signature: only valid PDF files are accepted",
        )

    if retain_pdf and not user.ai_data_consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Enable AI & Data Consent in Settings before opting into PDF retention",
        )

    try:
        with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
            if doc.is_encrypted:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Password-protected or encrypted PDFs are not supported",
                )
            if len(doc) == 0 or len(doc) > settings.resume_max_pages:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Resume PDF must contain between 1 and {settings.resume_max_pages} pages"
                    ),
                )
            extracted_text = "\n".join(page.get_text("text") for page in doc).strip()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not parse PDF content; ensure the file is a valid uncorrupted PDF",
        ) from exc

    if len(extracted_text) < 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "No selectable text was found in this PDF. Upload a text-based PDF resume "
                "rather than a flat scanned image."
            ),
        )

    ensure_default_careers(db)
    target_career = _resolve_target_career(db, target_career_identifier)
    known_skills = list(db.scalars(select(Skill.name)).all())

    extracted_skills = _extract_skills_with_spacy(extracted_text, known_skills)
    extracted_education, extracted_projects = _extract_education_and_projects(extracted_text)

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
            round((matched_count / len(career_skill_names)) * 100)
            if career_skill_names
            else 50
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

    storage_key: str | None = None
    pdf_retained = False
    if retain_pdf and user.ai_data_consent:
        store = storage or PrivateObjectStorage()
        storage_key = store.upload_private_pdf(user.id, file_bytes)
        pdf_retained = storage_key is not None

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
