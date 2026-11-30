import io
import re
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable
from typing import Literal

import pymupdf
from fastapi import HTTPException, status

from app.schemas.auth import EducationLevel
from app.schemas.profile import (
    ExperienceEntry,
    ProjectEntry,
    ResumeAutofillData,
    SkillItemInput,
)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-()]{7,18}\d)")
_URL_RE = re.compile(r"https?://[^\s)>]+", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(20[0-3]\d)\b")

_IGNORE_NAME_TOKENS = {
    "resume",
    "curriculum vitae",
    "cv",
    "profile",
    "summary",
    "objective",
    "education",
    "skills",
    "projects",
    "experience",
    "contact",
}

_BRANCH_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(computer science|cse|cs&e|cs)\b", re.I), "Computer Science (CSE)"),
    (re.compile(r"\b(information technology|i\.?t\.?)\b", re.I), "Information Technology"),
    (
        re.compile(r"\b(artificial intelligence|ai\s*&\s*ml|aiml|data science)\b", re.I),
        "AI & Data Science",
    ),
    (re.compile(r"\b(electronics\s*(?:&|and)?\s*telecommunication|ece|entc)\b", re.I), "ECE"),
    (re.compile(r"\b(electrical engineering|eee)\b", re.I), "Electrical Engineering"),
    (re.compile(r"\b(mechanical engineering|mech)\b", re.I), "Mechanical Engineering"),
    (re.compile(r"\b(civil engineering)\b", re.I), "Civil Engineering"),
]

_ROLE_KEYWORDS = [
    "Software Engineer",
    "Backend Developer",
    "Frontend Developer",
    "Full Stack Developer",
    "Data Analyst",
    "Data Scientist",
    "Machine Learning Engineer",
    "Cloud Engineer",
    "DevOps Engineer",
    "Cybersecurity Analyst",
]

_SECTION_HEADERS = {
    "education": {"education", "academic background", "academics", "qualifications"},
    "skills": {"skills", "technical skills", "core competencies", "technologies"},
    "projects": {"projects", "academic projects", "personal projects", "key projects"},
    "experience": {
        "experience",
        "work experience",
        "internships",
        "internship experience",
        "employment",
    },
    "other": {
        "summary",
        "objective",
        "career objective",
        "certifications",
        "achievements",
        "awards",
        "languages",
        "interests",
        "publications",
    },
}


def _classify_header(line: str) -> str | None:
    cleaned = re.sub(r"[:\-–—\s]+$", "", line.strip().lower())
    for section, names in _SECTION_HEADERS.items():
        if cleaned in names:
            return section
    return None


def extract_resume_text(
    file_bytes: bytes,
    filename: str,
    *,
    max_bytes: int,
    max_pages: int,
) -> tuple[str, Literal["pdf", "docx"]]:
    """Validate signature/size and extract text safely from PDF or DOCX resumes."""
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded resume file is empty"
        )
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Resume file exceeds maximum 5 MB upload limit",
        )

    lower_name = (filename or "").lower()
    if file_bytes.startswith(b"%PDF-"):
        try:
            with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
                if doc.is_encrypted:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Password-protected or encrypted PDFs are not supported",
                    )
                if len(doc) == 0 or len(doc) > max_pages:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Resume PDF must contain between 1 and {max_pages} pages",
                    )
                text = "\n".join(page.get_text("text") for page in doc).strip()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Could not parse PDF content; ensure the file is a valid uncorrupted PDF",
            ) from exc

        if len(text) < 20:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "No selectable text was found in this PDF. Upload a text-based PDF resume "
                    "rather than a flat scanned image."
                ),
            )
        return text, "pdf"

    if lower_name.endswith(".docx") or file_bytes.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Invalid DOCX document structure",
                    )
                raw_xml = archive.read("word/document.xml")[:2_000_000]
            root = ET.fromstring(raw_xml)
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            paragraphs: list[str] = []
            for para in root.iter(f"{ns}p"):
                runs = [node.text for node in para.iter(f"{ns}t") if node.text]
                joined = "".join(runs).strip()
                if joined:
                    paragraphs.append(joined)
            text = "\n".join(paragraphs)[:250_000].strip()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Could not parse DOCX file; ensure it is a valid Word (.docx) document",
            ) from exc

        if len(text) < 20:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded DOCX resume contains insufficient readable text",
            )
        return text, "docx"

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid file signature: only valid PDF (.pdf) or Word (.docx) resumes are accepted",
    )


def _detect_education_level(text: str) -> EducationLevel | None:
    lowered = text.lower()
    if any(tok in lowered for tok in ("m.tech", "mtech", "m.e.", "mca", "mba", "m.sc", "master")):
        return "postgraduate"
    if any(tok in lowered for tok in ("b.tech", "btech", "b.e.", "b.sc", "bca", "bba", "bachelor")):
        return "undergraduate"
    if any(tok in lowered for tok in ("diploma", "polytechnic")):
        return "diploma"
    return None


def _detect_name(lines: list[str]) -> str | None:
    for line in lines[:6]:
        if _EMAIL_RE.search(line) or _URL_RE.search(line) or _PHONE_RE.search(line):
            continue
        cleaned = re.sub(r"[^A-Za-z.\s\-']", " ", line).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        if cleaned.lower() in _IGNORE_NAME_TOKENS:
            continue
        words = cleaned.split()
        if 2 <= len(words) <= 5 and 4 <= len(cleaned) <= 80:
            return cleaned
    return None


def _detect_location(lines: list[str]) -> str | None:
    for line in lines[:12]:
        m = re.search(r"(?:location|address|city)\s*[:\-]\s*([^|\n]{3,80})", line, re.I)
        if m:
            return m.group(1).strip()
        if "|" in line or "," in line:
            parts = [p.strip() for p in re.split(r"[|•]", line)]
            for part in parts:
                if (
                    "," in part
                    and not _EMAIL_RE.search(part)
                    and not _PHONE_RE.search(part)
                    and 4 <= len(part) <= 60
                    and re.search(r"[A-Za-z]{3,},\s*[A-Za-z]{2,}", part)
                ):
                    return part
    return None


def _parse_projects(project_lines: list[str]) -> list[ProjectEntry]:
    entries: list[ProjectEntry] = []
    for raw in project_lines:
        cleaned = raw.lstrip("•-* ").strip()
        if len(cleaned) < 6:
            continue
        url_match = _URL_RE.search(cleaned)
        url = url_match.group(0)[:300] if url_match else None
        text_no_url = _URL_RE.sub("", cleaned).strip(" -|•")
        if ":" in text_no_url or " - " in text_no_url or " — " in text_no_url:
            parts = re.split(r"\s*(?::| - | — )\s*", text_no_url, maxsplit=1)
            title = parts[0].strip()[:150]
            desc = parts[1].strip()[:600] if len(parts) > 1 else ""
        else:
            words = text_no_url.split()
            title = " ".join(words[:5])[:150]
            desc = text_no_url[:600]
        if title and all(e.title.lower() != title.lower() for e in entries):
            entries.append(ProjectEntry(title=title, description=desc, url=url))
        if len(entries) >= 8:
            break
    return entries


def _parse_experience(exp_lines: list[str]) -> list[ExperienceEntry]:
    entries: list[ExperienceEntry] = []
    for raw in exp_lines:
        cleaned = raw.lstrip("•-* ").strip()
        if len(cleaned) < 6:
            continue
        dur_match = re.search(
            r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)?\s*20\d{2}\s*[-–to]+\s*(?:present|current|20\d{2})|\d+\s*(?:months?|mos?|years?|yrs?))",
            cleaned,
            re.I,
        )
        duration = dur_match.group(0).strip()[:80] if dur_match else ""
        body = cleaned.replace(duration, "").strip(" ,|-–()")
        if " at " in body.lower():
            parts = re.split(r"\s+at\s+", body, maxsplit=1, flags=re.I)
            role, org = parts[0].strip()[:120], parts[1].strip()[:150]
        elif " - " in body or " | " in body or "," in body:
            parts = re.split(r"\s*(?: - | \| |,)\s*", body, maxsplit=1)
            role = parts[0].strip()[:120]
            org = parts[1].strip()[:150] if len(parts) > 1 else "Organization"
        else:
            role, org = body[:120], "Organization"
        if role:
            entries.append(
                ExperienceEntry(role=role, organization=org or "Organization", duration=duration)
            )
        if len(entries) >= 8:
            break
    return entries


def parse_autofill_from_text(
    text: str,
    *,
    known_skills: list[str],
    extract_skills_fn: Callable[[str, list[str]], list[str]],
    filename: str,
    file_type: Literal["pdf", "docx"],
) -> ResumeAutofillData:
    """Parse structured profile fields from extracted PDF/DOCX resume text."""
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines() if line.strip()]
    buckets: dict[str, list[str]] = {"education": [], "projects": [], "experience": [], "other": []}
    current_section: str | None = None
    for line in lines:
        header = _classify_header(line)
        if header:
            current_section = header
            continue
        if current_section in buckets:
            buckets[current_section].append(line)

    email_match = _EMAIL_RE.search(text)
    phone_match = _PHONE_RE.search(text[:800])

    edu_lines = buckets["education"] or [
        line
        for line in lines
        if re.search(
            r"\b(university|institute|college|b\.?tech|m\.?tech|b\.?e\.?|b\.?sc|bca|mca|diploma)\b",
            line,
            re.I,
        )
    ]
    institution: str | None = None
    for line in edu_lines:
        if re.search(r"\b(university|institute|college|school|polytechnic)\b", line, re.I):
            institution = re.split(r"[|•]", line)[0].strip()[:200]
            break

    branch: str | None = None
    edu_blob = " ".join(edu_lines) or text[:2000]
    for pattern, canonical_branch in _BRANCH_PATTERNS:
        if pattern.search(edu_blob):
            branch = canonical_branch
            break

    grad_year: int | None = None
    years = [int(y) for y in _YEAR_RE.findall(edu_blob) if 2005 <= int(y) <= 2035]
    if years:
        grad_year = max(years)

    skill_names = extract_skills_fn(text, known_skills)
    skills_out = [SkillItemInput(name=s, proficiency="intermediate") for s in skill_names]

    projects_out = _parse_projects(buckets["projects"])
    if not projects_out:
        fallback_proj = [
            line
            for line in lines
            if any(
                tok in line.lower()
                for tok in ("project:", "built ", "developed ", "github.com")
            )
        ]
        projects_out = _parse_projects(fallback_proj)

    experience_out = _parse_experience(buckets["experience"])
    target_roles = [role for role in _ROLE_KEYWORDS if role.lower() in text.lower()][:5]

    return ResumeAutofillData(
        full_name=_detect_name(lines),
        detected_email=email_match.group(0) if email_match else None,
        phone=phone_match.group(0).strip()[:40] if phone_match else None,
        education_level=_detect_education_level(edu_blob),
        institution=institution,
        branch=branch,
        graduation_year=grad_year,
        location=_detect_location(lines),
        skills=skills_out,
        interests=target_roles[:4],
        projects=projects_out,
        experience=experience_out,
        target_roles=target_roles,
        source_file_name=filename[:255],
        source_file_type=file_type,
    )
