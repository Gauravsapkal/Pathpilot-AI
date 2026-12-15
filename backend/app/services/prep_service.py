import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.integrations.jobs.normalizer import validate_apply_url
from app.integrations.llm.registry import request_gemini_json
from app.integrations.storage.s3 import PrivateObjectStorage
from app.models.auth import User
from app.models.career import Career, CareerSkill, RecommendationRun
from app.models.prep import (
    InterviewAnswer,
    InterviewQuestion,
    InterviewSession,
    ProjectCatalog,
    StudentProject,
)
from app.models.profile import StudentProfile, StudentSkill
from app.schemas.prep import (
    InterviewAnswerOut,
    InterviewQuestionOut,
    InterviewSessionCreateRequest,
    InterviewSessionOut,
    RecommendedProjectOut,
    StudentProjectCreateRequest,
    StudentProjectOut,
    StudentProjectUpdateRequest,
)
from app.services.prep_seed import ensure_default_prep_banks

_EVIDENCE_MAX_BYTES = 5 * 1024 * 1024


def _resolve_optional_career(db: Session, identifier: str | None) -> Career | None:
    if not identifier or not identifier.strip():
        return None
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


def _student_skills_and_goal(
    db: Session, user: User
) -> tuple[dict[str, str], uuid.UUID | None]:
    profile = db.scalar(
        select(StudentProfile)
        .options(joinedload(StudentProfile.skills).joinedload(StudentSkill.skill))
        .where(StudentProfile.user_id == user.id)
    )
    skill_map: dict[str, str] = {}
    if profile is not None:
        for entry in profile.skills:
            if entry.skill and entry.skill.name:
                skill_map[entry.skill.name.strip().lower()] = entry.proficiency

    latest_run = db.scalar(
        select(RecommendationRun)
        .options(joinedload(RecommendationRun.items))
        .where(RecommendationRun.user_id == user.id)
        .order_by(RecommendationRun.created_at.desc())
        .limit(1)
    )
    top_career_id: uuid.UUID | None = None
    if latest_run and latest_run.items:
        top_item = sorted(latest_run.items, key=lambda it: it.rank)[0]
        top_career_id = top_item.career_id
    return skill_map, top_career_id


def get_recommended_projects(
    db: Session,
    user: User,
    *,
    career_identifier: str | None = None,
    difficulty: str | None = None,
) -> list[RecommendedProjectOut]:
    """Recommend catalog projects tailored to career goal, skill gaps, and proficiency."""
    ensure_default_prep_banks(db)
    target_career = _resolve_optional_career(db, career_identifier)
    student_skills, latest_top_career_id = _student_skills_and_goal(db, user)
    effective_career_id = target_career.id if target_career else latest_top_career_id

    gap_skills_lower: set[str] = set()
    if target_career is not None:
        for cs in target_career.skills:
            if cs.skill and cs.skill.name and cs.skill.name.lower() not in student_skills:
                gap_skills_lower.add(cs.skill.name.lower())
    elif effective_career_id is not None:
        eff_career = db.scalar(
            select(Career)
            .options(joinedload(Career.skills).joinedload(CareerSkill.skill))
            .where(Career.id == effective_career_id)
        )
        if eff_career is not None:
            for cs in eff_career.skills:
                if cs.skill and cs.skill.name and cs.skill.name.lower() not in student_skills:
                    gap_skills_lower.add(cs.skill.name.lower())

    catalog = list(
        db.scalars(
            select(ProjectCatalog)
            .options(joinedload(ProjectCatalog.career))
            .where(ProjectCatalog.is_active.is_(True))
        ).all()
    )
    started_map = {
        sp.project_id: sp.id
        for sp in db.scalars(
            select(StudentProject).where(
                StudentProject.user_id == user.id,
                StudentProject.project_id.is_not(None),
            )
        ).all()
        if sp.project_id is not None
    }

    preferred_difficulty = "beginner"
    adv_count = sum(1 for p in student_skills.values() if p in {"intermediate", "advanced"})
    if adv_count >= 4:
        preferred_difficulty = "intermediate"
    if adv_count >= 7:
        preferred_difficulty = "advanced"

    ranked: list[RecommendedProjectOut] = []
    for proj in catalog:
        if target_career is not None and proj.career_id != target_career.id:
            continue
        if difficulty and proj.difficulty != difficulty:
            continue

        techs = [str(t) for t in (proj.technologies or [])]
        matched = [t for t in techs if t.lower() in student_skills]
        gap_covered = [
            t for t in techs if t.lower() not in student_skills and (
                not gap_skills_lower or t.lower() in gap_skills_lower
            )
        ]

        score = 30
        if effective_career_id is not None and proj.career_id == effective_career_id:
            score += 40
        score += min(20, len(gap_covered) * 7)
        if proj.difficulty == preferred_difficulty:
            score += 10
        elif proj.difficulty == "beginner":
            score += 6
        score = max(10, min(100, score))

        reasons: list[str] = []
        if effective_career_id is not None and proj.career_id == effective_career_id:
            reasons.append(f"Directly builds portfolio proof for {proj.career.title}")
        if gap_covered:
            reasons.append(f"Addresses skill gaps in {', '.join(gap_covered[:3])}")
        if matched:
            reasons.append(f"Builds on your existing {', '.join(matched[:2])} skills")
        if not reasons:
            reasons.append(f"Structured {proj.difficulty} project ({proj.estimated_hours} hrs)")

        ranked.append(
            RecommendedProjectOut(
                id=proj.id,
                slug=proj.slug,
                career_id=proj.career_id,
                career_slug=proj.career.slug,
                career_title=proj.career.title,
                title=proj.title,
                problem_statement=proj.problem_statement,
                description=proj.description,
                technologies=techs,
                difficulty=proj.difficulty,  # type: ignore[arg-type]
                estimated_hours=proj.estimated_hours,
                milestones=list(proj.milestones or []),
                resources=list(proj.resources or []),
                relevance_score=score,
                matched_skills=matched,
                gap_skills_covered=gap_covered,
                recommendation_reason="; ".join(reasons),
                is_started=proj.id in started_map,
                student_project_id=started_map.get(proj.id),
            )
        )

    ranked.sort(key=lambda item: (item.relevance_score, -item.estimated_hours), reverse=True)
    return ranked


def _serialize_student_project(sp: StudentProject) -> StudentProjectOut:
    cat = sp.catalog_project
    catalog_milestones = list(cat.milestones or []) if cat else []
    completed = list(sp.completed_milestones or [])
    if sp.status == "completed":
        pct = 100
    elif catalog_milestones:
        pct = min(100, round((len(completed) / len(catalog_milestones)) * 100))
    else:
        pct = 50 if sp.status == "in_progress" else 0

    return StudentProjectOut(
        id=sp.id,
        project_id=sp.project_id,
        title=sp.title,
        status=sp.status,  # type: ignore[arg-type]
        github_url=sp.github_url,
        evidence_storage_key=sp.evidence_storage_key,
        catalog_milestones=catalog_milestones,
        completed_milestones=completed,
        completion_pct=pct,
        notes=sp.notes,
        is_portfolio_visible=sp.is_portfolio_visible,
        career_title=cat.career.title if cat and cat.career else None,
        technologies=list(cat.technologies or []) if cat else [],
        created_at=sp.created_at,
        updated_at=sp.updated_at,
    )


def _validate_optional_url(raw_url: str | None) -> str | None:
    if raw_url is None or not raw_url.strip():
        return None
    validated = validate_apply_url(raw_url.strip())
    if validated is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="GitHub / portfolio URL must start with http:// or https://",
        )
    return validated[:500]


def create_student_project(
    db: Session, user: User, payload: StudentProjectCreateRequest
) -> StudentProjectOut:
    """Save or start a catalog or custom portfolio project for the student."""
    ensure_default_prep_banks(db)
    clean_url = _validate_optional_url(payload.github_url)

    catalog: ProjectCatalog | None = None
    if payload.project_id is not None:
        catalog = db.scalar(
            select(ProjectCatalog)
            .options(joinedload(ProjectCatalog.career))
            .where(ProjectCatalog.id == payload.project_id, ProjectCatalog.is_active.is_(True))
        )
        if catalog is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Catalog project not found"
            )
        existing = db.scalar(
            select(StudentProject)
            .options(joinedload(StudentProject.catalog_project).joinedload(ProjectCatalog.career))
            .where(
                StudentProject.user_id == user.id,
                StudentProject.project_id == catalog.id,
            )
        )
        if existing is not None:
            return _serialize_student_project(existing)

    title = (catalog.title if catalog else (payload.title or "").strip())
    if len(title) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Project title is required when starting a custom project",
        )

    sp = StudentProject(
        user_id=user.id,
        project_id=catalog.id if catalog else None,
        title=title[:200],
        status=payload.status,
        github_url=clean_url,
        completed_milestones=[],
        notes=payload.notes.strip() if payload.notes else None,
        is_portfolio_visible=payload.is_portfolio_visible,
    )
    db.add(sp)
    db.commit()
    loaded = db.scalar(
        select(StudentProject)
        .options(joinedload(StudentProject.catalog_project).joinedload(ProjectCatalog.career))
        .where(StudentProject.id == sp.id)
    )
    assert loaded is not None
    return _serialize_student_project(loaded)


def list_student_projects(db: Session, user: User) -> list[StudentProjectOut]:
    """List portfolio projects owned by the authenticated student."""
    rows = list(
        db.scalars(
            select(StudentProject)
            .options(joinedload(StudentProject.catalog_project).joinedload(ProjectCatalog.career))
            .where(StudentProject.user_id == user.id)
            .order_by(StudentProject.updated_at.desc())
        ).all()
    )
    return [_serialize_student_project(r) for r in rows]


def _get_owned_student_project(
    db: Session, user: User, student_project_id: uuid.UUID
) -> StudentProject:
    sp = db.scalar(
        select(StudentProject)
        .options(joinedload(StudentProject.catalog_project).joinedload(ProjectCatalog.career))
        .where(StudentProject.id == student_project_id)
    )
    if sp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Student project not found"
        )
    if sp.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this project",
        )
    return sp


def update_student_project(
    db: Session,
    user: User,
    student_project_id: uuid.UUID,
    payload: StudentProjectUpdateRequest,
) -> StudentProjectOut:
    """Update status, GitHub URL, completed milestones, or visibility of an owned project."""
    sp = _get_owned_student_project(db, user, student_project_id)

    if payload.status is not None:
        sp.status = payload.status
    if payload.github_url is not None:
        sp.github_url = _validate_optional_url(payload.github_url)
    if payload.completed_milestones is not None:
        sp.completed_milestones = [
            m.strip()[:200] for m in payload.completed_milestones if m.strip()
        ]
        if (
            sp.catalog_project
            and sp.catalog_project.milestones
            and len(sp.completed_milestones) >= len(sp.catalog_project.milestones)
            and payload.status is None
        ):
            sp.status = "completed"
    if payload.notes is not None:
        sp.notes = payload.notes.strip() or None
    if payload.is_portfolio_visible is not None:
        sp.is_portfolio_visible = payload.is_portfolio_visible

    db.commit()
    db.refresh(sp)
    return _serialize_student_project(sp)


def upload_project_evidence(
    db: Session,
    user: User,
    student_project_id: uuid.UUID,
    *,
    file_bytes: bytes,
    filename: str,
    storage: PrivateObjectStorage | None = None,
) -> StudentProjectOut:
    """Validate allowlisted evidence file (PDF/PNG/JPEG/WEBP <= 5 MB) and upload privately."""
    sp = _get_owned_student_project(db, user, student_project_id)
    if not file_bytes or len(file_bytes) > _EVIDENCE_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evidence file must be non-empty and at most 5 MB",
        )

    is_valid_sig = (
        file_bytes.startswith(b"%PDF-")
        or file_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        or file_bytes.startswith(b"\xff\xd8\xff")
        or (file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP")
    )
    if not is_valid_sig:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evidence must be a valid PDF, PNG, JPEG, or WEBP file",
        )

    store = storage or PrivateObjectStorage()
    key = store.upload_private_pdf(user.id, file_bytes)
    sp.evidence_storage_key = key or f"validated-ephemeral:{filename[:120]}"
    db.commit()
    db.refresh(sp)
    return _serialize_student_project(sp)


def delete_student_project(
    db: Session,
    user: User,
    student_project_id: uuid.UUID,
    *,
    storage: PrivateObjectStorage | None = None,
) -> None:
    """Delete an owned student project and any associated private storage key."""
    sp = _get_owned_student_project(db, user, student_project_id)
    if sp.evidence_storage_key and not sp.evidence_storage_key.startswith("validated-ephemeral:"):
        (storage or PrivateObjectStorage()).delete_object(sp.evidence_storage_key)
    db.delete(sp)
    db.commit()


def list_interview_questions(
    db: Session,
    *,
    career_identifier: str | None = None,
    category: str | None = None,
    difficulty: str | None = None,
) -> list[InterviewQuestionOut]:
    """Return curated technical, HR, and behavioral interview questions."""
    ensure_default_prep_banks(db)
    target_career = _resolve_optional_career(db, career_identifier)

    rows = list(
        db.scalars(
            select(InterviewQuestion)
            .options(joinedload(InterviewQuestion.career))
            .where(InterviewQuestion.is_active.is_(True))
        ).all()
    )

    results: list[InterviewQuestionOut] = []
    for row in rows:
        if target_career is not None and row.career_id not in {target_career.id, None}:
            continue
        if category and row.category != category:
            continue
        if difficulty and row.difficulty != difficulty:
            continue
        results.append(
            InterviewQuestionOut(
                id=row.id,
                career_id=row.career_id,
                career_title=row.career.title if row.career else "All Careers",
                category=row.category,  # type: ignore[arg-type]
                difficulty=row.difficulty,  # type: ignore[arg-type]
                question_text=row.question_text,
                guidance_points=list(row.guidance_points or []),
            )
        )
    return results


def _evaluate_practice_answer(answer_text: str, guidance_points: list[str]) -> str:
    lowered = answer_text.lower()
    covered = [pt for pt in guidance_points if pt.lower() in lowered]
    missed = [pt for pt in guidance_points if pt.lower() not in lowered]
    word_count = len(answer_text.split())

    parts: list[str] = []
    if guidance_points:
        parts.append(f"Covered {len(covered)} of {len(guidance_points)} key rubric concepts.")
    if missed:
        parts.append(f"Consider expanding on: {', '.join(missed[:3])}.")
    if word_count < 15:
        parts.append("Add more detail with a concrete example or measurable outcome.")
    elif not missed:
        parts.append("Strong structured response covering core evaluation checkpoints.")
    return " ".join(parts)


def create_interview_session(
    db: Session, user: User, payload: InterviewSessionCreateRequest
) -> InterviewSessionOut:
    """Persist a completed practice interview session with rubric-based feedback."""
    ensure_default_prep_banks(db)
    target_career = _resolve_optional_career(db, payload.career_id)

    question_ids = [ans.question_id for ans in payload.answers]
    q_map = {
        q.id: q
        for q in db.scalars(
            select(InterviewQuestion).where(InterviewQuestion.id.in_(question_ids))
        ).all()
    }
    if len(q_map) != len(set(question_ids)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more interview questions were not found",
        )

    now = datetime.now(UTC)
    avg_rating = round(
        sum(a.self_rating for a in payload.answers) / len(payload.answers), 2
    )
    session = InterviewSession(
        user_id=user.id,
        career_id=target_career.id if target_career else None,
        category=payload.category,
        total_questions=len(payload.answers),
        average_self_rating=avg_rating,
        status="completed",
        completed_at=now,
    )
    db.add(session)
    db.flush()

    ai_feedback_by_qid: dict[str, str] = {}
    if user.ai_data_consent:
        items_payload = [
            {
                "question_id": str(ans.question_id),
                "question": q_map[ans.question_id].question_text,
                "category": q_map[ans.question_id].category,
                "rubric_points": list(q_map[ans.question_id].guidance_points or []),
                "answer": ans.answer_text.strip()[:1200],
                "self_rating": ans.self_rating,
            }
            for ans in payload.answers
        ]
        ai_eval = request_gemini_json(
            ai_data_consent=True,
            system_prompt=(
                "You are PathPilot AI Interview Coach. Evaluate each student answer objectively "
                "against its rubric checkpoints and STAR clarity. Return strict JSON "
                "{\"feedback\": {\"<question_id>\": \"2-3 sentence constructive coaching note\"}}."
            ),
            user_prompt=(
                f"Target Career: {target_career.title if target_career else 'General Tech'}\n"
                f"Submissions: {items_payload}"
            ),
            max_output_tokens=1000,
            temperature=0.25,
        )
        raw_feedback = ai_eval.get("feedback") if ai_eval else None
        if isinstance(raw_feedback, dict):
            for qid, note in raw_feedback.items():
                if isinstance(note, str) and note.strip():
                    ai_feedback_by_qid[str(qid)] = note.strip()[:800]

    for ans in payload.answers:
        question = q_map[ans.question_id]
        feedback = ai_feedback_by_qid.get(str(question.id)) or _evaluate_practice_answer(
            ans.answer_text, list(question.guidance_points or [])
        )
        db.add(
            InterviewAnswer(
                session_id=session.id,
                question_id=question.id,
                answer_text=ans.answer_text.strip(),
                self_rating=ans.self_rating,
                feedback=feedback,
            )
        )

    db.commit()
    loaded = db.scalar(
        select(InterviewSession)
        .options(
            joinedload(InterviewSession.career),
            joinedload(InterviewSession.answers).joinedload(InterviewAnswer.question),
        )
        .where(InterviewSession.id == session.id)
    )
    assert loaded is not None
    return _serialize_session(loaded)


def _serialize_session(session: InterviewSession) -> InterviewSessionOut:
    return InterviewSessionOut(
        id=session.id,
        career_id=session.career_id,
        career_title=session.career.title if session.career else None,
        category=session.category,
        total_questions=session.total_questions,
        average_self_rating=session.average_self_rating,
        status=session.status,
        created_at=session.created_at,
        completed_at=session.completed_at,
        answers=[
            InterviewAnswerOut(
                id=ans.id,
                question_id=ans.question_id,
                question_text=ans.question.question_text if ans.question else "",
                category=ans.question.category if ans.question else "technical",  # type: ignore[arg-type]
                answer_text=ans.answer_text,
                self_rating=ans.self_rating,
                feedback=ans.feedback,
                guidance_points=list(ans.question.guidance_points or []) if ans.question else [],
            )
            for ans in session.answers
        ],
    )


def list_interview_sessions(db: Session, user: User) -> list[InterviewSessionOut]:
    """List practice interview sessions owned strictly by the authenticated student."""
    rows = list(
        db.scalars(
            select(InterviewSession)
            .options(
                joinedload(InterviewSession.career),
                joinedload(InterviewSession.answers).joinedload(InterviewAnswer.question),
            )
            .where(InterviewSession.user_id == user.id)
            .order_by(InterviewSession.created_at.desc())
        )
        .unique()
        .all()
    )
    return [_serialize_session(r) for r in rows]
