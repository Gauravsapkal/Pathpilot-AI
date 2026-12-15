import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.auth import User
from app.models.prep import SkillQuiz, SkillQuizAttempt, SkillQuizQuestion
from app.models.profile import Skill, StudentSkill
from app.schemas.skill_quiz import (
    SkillQuizAttemptSummary,
    SkillQuizDetail,
    SkillQuizOverviewItem,
    SkillQuizQuestionFeedback,
    SkillQuizQuestionPublic,
    SkillQuizResultPayload,
    SkillQuizSubmitRequest,
)
from app.services.profile_service import calculate_completion_pct, get_or_create_profile
from app.services.skill_quiz_seed import ensure_skill_quizzes


def list_skill_quizzes(db: Session, user: User) -> list[SkillQuizOverviewItem]:
    """List verification quizzes for all active canonical skills along with user status."""
    ensure_skill_quizzes(db)
    profile = get_or_create_profile(db, user)
    verified_slugs = {
        link.skill.slug
        for link in profile.skills
        if link.skill is not None and link.is_verified
    }

    attempts = list(
        db.scalars(
            select(SkillQuizAttempt).where(SkillQuizAttempt.user_id == user.id)
        ).all()
    )
    best_by_quiz: dict[uuid.UUID, int] = {}
    for att in attempts:
        prev = best_by_quiz.get(att.quiz_id)
        if prev is None or att.score_pct > prev:
            best_by_quiz[att.quiz_id] = att.score_pct

    quizzes = list(
        db.scalars(
            select(SkillQuiz)
            .options(joinedload(SkillQuiz.skill), selectinload(SkillQuiz.questions))
            .where(SkillQuiz.is_active.is_(True))
        ).all()
    )
    items = [
        SkillQuizOverviewItem(
            skill_slug=q.skill.slug,
            skill_name=q.skill.name,
            quiz_id=q.id,
            title=q.title,
            question_count=len(q.questions),
            time_limit_seconds=q.time_limit_seconds,
            pass_threshold_pct=q.pass_threshold_pct,
            is_verified=q.skill.slug in verified_slugs,
            best_score_pct=best_by_quiz.get(q.id),
        )
        for q in quizzes
        if q.skill is not None
    ]
    items.sort(key=lambda i: (not i.is_verified, i.skill_name.lower()))
    return items


def _resolve_quiz_by_slug(db: Session, slug: str) -> SkillQuiz:
    ensure_skill_quizzes(db)
    cleaned = slug.strip().lower()
    skill = db.scalar(select(Skill).where(Skill.slug == cleaned))
    if skill is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Skill '{slug}' not found",
        )
    quiz = db.scalar(
        select(SkillQuiz)
        .options(joinedload(SkillQuiz.skill), selectinload(SkillQuiz.questions))
        .where(SkillQuiz.skill_id == skill.id, SkillQuiz.is_active.is_(True))
    )
    if quiz is None:
        ensure_skill_quizzes(db)
        quiz = db.scalar(
            select(SkillQuiz)
            .options(joinedload(SkillQuiz.skill), selectinload(SkillQuiz.questions))
            .where(SkillQuiz.skill_id == skill.id)
        )
    if quiz is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verification quiz not available for this skill",
        )
    return quiz


def get_skill_quiz(db: Session, user: User, skill_slug: str) -> SkillQuizDetail:
    """Return timed MCQ verification questions without leaking answer keys."""
    quiz = _resolve_quiz_by_slug(db, skill_slug)
    profile = get_or_create_profile(db, user)
    is_verified = any(
        link.skill_id == quiz.skill_id and link.is_verified for link in profile.skills
    )
    questions = sorted(quiz.questions, key=lambda q: q.order_index)
    return SkillQuizDetail(
        quiz_id=quiz.id,
        skill_slug=quiz.skill.slug,
        skill_name=quiz.skill.name,
        title=quiz.title,
        time_limit_seconds=quiz.time_limit_seconds,
        pass_threshold_pct=quiz.pass_threshold_pct,
        is_verified=is_verified,
        questions=[
            SkillQuizQuestionPublic(
                id=q.id,
                question_text=q.question_text,
                options=list(q.options or []),
                difficulty=q.difficulty,
                order_index=q.order_index,
            )
            for q in questions
        ],
    )


def submit_skill_quiz(
    db: Session, user: User, skill_slug: str, payload: SkillQuizSubmitRequest
) -> SkillQuizResultPayload:
    """Score answers, persist quiz attempt, and award Verified Skill badge when passed."""
    quiz = _resolve_quiz_by_slug(db, skill_slug)
    questions: list[SkillQuizQuestion] = sorted(quiz.questions, key=lambda q: q.order_index)
    if not questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quiz has no active questions",
        )

    correct_count = 0
    feedback: list[SkillQuizQuestionFeedback] = []
    for q in questions:
        raw_choice = payload.answers.get(str(q.id))
        selected = int(raw_choice) if raw_choice is not None else None
        is_correct = selected is not None and selected == q.correct_index
        if is_correct:
            correct_count += 1
        feedback.append(
            SkillQuizQuestionFeedback(
                question_id=q.id,
                question_text=q.question_text,
                selected_index=selected,
                correct_index=q.correct_index,
                is_correct=is_correct,
                explanation=q.explanation,
            )
        )

    total = len(questions)
    score_pct = round((correct_count / total) * 100)
    passed = score_pct >= quiz.pass_threshold_pct
    now = datetime.now(UTC)

    attempt = SkillQuizAttempt(
        user_id=user.id,
        quiz_id=quiz.id,
        score_pct=score_pct,
        correct_count=correct_count,
        total_questions=total,
        passed=passed,
        answers={str(k): int(v) for k, v in payload.answers.items()},
        started_at=payload.started_at or now,
        completed_at=now,
    )
    db.add(attempt)
    db.flush()

    profile = get_or_create_profile(db, user)
    student_skill = db.scalar(
        select(StudentSkill).where(
            StudentSkill.profile_id == profile.id,
            StudentSkill.skill_id == quiz.skill_id,
        )
    )
    if passed:
        if student_skill is None:
            student_skill = StudentSkill(
                profile_id=profile.id,
                skill_id=quiz.skill_id,
                proficiency="intermediate" if score_pct < 90 else "advanced",
                is_verified=True,
                verified_at=now,
                verification_quiz_attempt_id=attempt.id,
                is_portfolio_visible=True,
            )
            db.add(student_skill)
            db.flush()
            profile = get_or_create_profile(db, user)
            profile.completion_pct = calculate_completion_pct(
                profile, skill_count=len(profile.skills)
            )
        else:
            student_skill.is_verified = True
            student_skill.verified_at = now
            student_skill.verification_quiz_attempt_id = attempt.id
            if score_pct >= 90 and student_skill.proficiency != "advanced":
                student_skill.proficiency = "advanced"

    db.commit()
    db.refresh(attempt)

    return SkillQuizResultPayload(
        attempt_id=attempt.id,
        skill_slug=quiz.skill.slug,
        skill_name=quiz.skill.name,
        score_pct=score_pct,
        correct_count=correct_count,
        total_questions=total,
        pass_threshold_pct=quiz.pass_threshold_pct,
        passed=passed,
        skill_verified=bool(student_skill and student_skill.is_verified),
        feedback=feedback,
        completed_at=attempt.completed_at,
    )


def list_skill_quiz_attempts(
    db: Session, user: User, skill_slug: str
) -> list[SkillQuizAttemptSummary]:
    """List past verification attempts for a specific skill and student."""
    quiz = _resolve_quiz_by_slug(db, skill_slug)
    rows = list(
        db.scalars(
            select(SkillQuizAttempt)
            .where(
                SkillQuizAttempt.user_id == user.id,
                SkillQuizAttempt.quiz_id == quiz.id,
            )
            .order_by(SkillQuizAttempt.completed_at.desc())
        ).all()
    )
    return [
        SkillQuizAttemptSummary(
            id=r.id,
            score_pct=r.score_pct,
            correct_count=r.correct_count,
            total_questions=r.total_questions,
            passed=r.passed,
            completed_at=r.completed_at,
        )
        for r in rows
    ]
