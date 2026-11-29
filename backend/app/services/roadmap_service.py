import math
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.assessment import Assessment, AssessmentResult
from app.models.auth import User
from app.models.career import Career, CareerSkill
from app.models.prep import StudentProject
from app.models.profile import StudentProfile, StudentSkill
from app.models.roadmap import (
    Roadmap,
    RoadmapMilestone,
    RoadmapTask,
    SkillProgressLog,
)
from app.schemas.roadmap import (
    CareerSkillGapSummaryOut,
    ProgressSummaryOut,
    RoadmapMilestoneOut,
    RoadmapOut,
    RoadmapTaskOut,
    SkillGapAnalysisPayload,
    SkillGapItemOut,
    SkillProgressEntryOut,
)
from app.services.career_seed import ensure_default_careers

PROFICIENCY_RANK: dict[str, int] = {
    "beginner": 1,
    "intermediate": 2,
    "advanced": 3,
}


def _resolve_career(db: Session, identifier: str) -> Career:
    ensure_default_careers(db)
    query = select(Career).options(selectinload(Career.skills).selectinload(CareerSkill.skill))
    career: Career | None = None
    try:
        uid = uuid.UUID(identifier)
        career = db.scalar(query.where(Career.id == uid, Career.is_active.is_(True)))
    except ValueError:
        career = db.scalar(query.where(Career.slug == identifier, Career.is_active.is_(True)))
    if career is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Career '{identifier}' not found",
        )
    return career


def _get_student_skill_map(db: Session, user: User) -> tuple[StudentProfile | None, dict[str, str]]:
    profile = db.scalar(
        select(StudentProfile)
        .options(selectinload(StudentProfile.skills).selectinload(StudentSkill.skill))
        .where(StudentProfile.user_id == user.id)
    )
    skill_map: dict[str, str] = {}
    if profile is not None:
        for link in profile.skills:
            if link.skill is not None:
                skill_map[link.skill.slug] = link.proficiency
    return profile, skill_map


def analyze_skill_gaps(
    db: Session, user: User, career_identifiers: list[str]
) -> SkillGapAnalysisPayload:
    """Compare student skills against 1 to 3 selected careers."""
    if not career_identifiers:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide at least one career_id to compare",
        )
    if len(career_identifiers) > 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Compare at most 3 careers at once",
        )

    _, student_skills = _get_student_skill_map(db, user)
    summaries: list[CareerSkillGapSummaryOut] = []
    missing_counts_across_careers: dict[str, int] = {}

    for ident in dict.fromkeys(career_identifiers):
        career = _resolve_career(db, ident)
        matched: list[SkillGapItemOut] = []
        developing: list[SkillGapItemOut] = []
        missing: list[SkillGapItemOut] = []
        all_items: list[SkillGapItemOut] = []

        sorted_reqs = sorted(
            career.skills,
            key=lambda cs: (
                0 if cs.requirement_type == "required" else 1,
                -cs.weight,
                cs.skill.slug if cs.skill else "",
            ),
        )

        earned_pts = 0.0
        max_pts = 0.0
        for cs in sorted_reqs:
            if cs.skill is None:
                continue
            weight = cs.weight * (1.0 if cs.requirement_type == "required" else 0.5)
            max_pts += weight
            target_rank = PROFICIENCY_RANK.get(cs.target_proficiency, 2)
            stu_prof = student_skills.get(cs.skill.slug)
            stu_rank = PROFICIENCY_RANK.get(stu_prof, 0) if stu_prof else 0

            if stu_rank >= target_rank:
                item_status = "matched"
                priority = "maintained"
                earned_pts += weight
            elif stu_rank > 0:
                item_status = "developing"
                priority = "medium" if cs.requirement_type == "required" else "low"
                earned_pts += weight * (stu_rank / target_rank)
            else:
                item_status = "missing"
                priority = "high" if cs.requirement_type == "required" else "medium"
                missing_counts_across_careers[cs.skill.name] = (
                    missing_counts_across_careers.get(cs.skill.name, 0) + 1
                )

            item = SkillGapItemOut(
                skill_slug=cs.skill.slug,
                skill_name=cs.skill.name,
                requirement_type=cs.requirement_type,
                student_proficiency=stu_prof,
                recommended_proficiency=cs.target_proficiency,
                status=item_status,  # type: ignore[arg-type]
                priority=priority,  # type: ignore[arg-type]
            )
            all_items.append(item)
            if item_status == "matched":
                matched.append(item)
            elif item_status == "developing":
                developing.append(item)
            else:
                missing.append(item)

        readiness = round((earned_pts / max_pts) * 100.0, 1) if max_pts > 0 else 0.0
        summaries.append(
            CareerSkillGapSummaryOut(
                career_id=career.id,
                career_slug=career.slug,
                career_title=career.title,
                readiness_pct=readiness,
                matched_count=len(matched),
                developing_count=len(developing),
                missing_count=len(missing),
                existing_skills=matched + developing,
                matched_skills=matched,
                developing_skills=developing,
                missing_skills=missing,
                all_items=all_items,
            )
        )

    shared_missing = sorted(
        name
        for name, count in missing_counts_across_careers.items()
        if count >= min(2, len(summaries))
    )
    return SkillGapAnalysisPayload(
        careers=summaries,
        shared_missing_skills=shared_missing,
        student_skill_count=len(student_skills),
    )


def _format_duration_label(estimated_hours: int, weekly_hours: int) -> str:
    weeks = max(1, math.ceil(estimated_hours / max(1, weekly_hours)))
    return f"~{weeks} wk{'s' if weeks > 1 else ''} ({estimated_hours} hrs)"


def to_roadmap_out(roadmap: Roadmap) -> RoadmapOut:
    return RoadmapOut(
        id=roadmap.id,
        career_id=roadmap.career_id,
        career_slug=roadmap.career.slug,
        career_title=roadmap.career.title,
        title=roadmap.title,
        weekly_hours=roadmap.weekly_hours,
        completion_pct=roadmap.completion_pct,
        status=roadmap.status,
        created_at=roadmap.created_at,
        updated_at=roadmap.updated_at,
        milestones=[
            RoadmapMilestoneOut(
                id=m.id,
                order_index=m.order_index,
                title=m.title,
                description=m.description,
                skills_covered=list(m.skills_covered or []),
                estimated_hours=m.estimated_hours,
                estimated_duration_label=_format_duration_label(
                    m.estimated_hours, roadmap.weekly_hours
                ),
                status=m.status,
                tasks=[
                    RoadmapTaskOut(
                        id=t.id,
                        order_index=t.order_index,
                        title=t.title,
                        task_type=t.task_type,  # type: ignore[arg-type]
                        resource_urls=list(t.resource_urls or []),
                        is_completed=t.is_completed,
                        completed_at=t.completed_at,
                    )
                    for t in m.tasks
                ],
            )
            for m in roadmap.milestones
        ],
    )


def generate_personalized_roadmap(
    db: Session, user: User, career_identifier: str, weekly_hours: int
) -> Roadmap:
    """Build and persist a personalized study roadmap using actual student skills."""
    career = _resolve_career(db, career_identifier)
    gap_result = analyze_skill_gaps(db, user, [str(career.id)]).careers[0]
    resources = list(career.learning_resources or [])
    project_ideas = list(career.project_ideas or [])

    roadmap = Roadmap(
        user_id=user.id,
        career_id=career.id,
        title=f"{career.title} Preparation Roadmap",
        weekly_hours=weekly_hours,
        completion_pct=0,
        status="active",
    )
    db.add(roadmap)
    db.flush()

    milestone_specs: list[dict] = []

    # Group missing required skills into foundational milestone(s)
    missing_required = [
        item for item in gap_result.missing_skills if item.requirement_type == "required"
    ]
    developing_items = gap_result.developing_skills
    missing_preferred = [
        item for item in gap_result.missing_skills if item.requirement_type == "preferred"
    ]

    if missing_required:
        chunk_size = 2
        for idx in range(0, len(missing_required), chunk_size):
            chunk = missing_required[idx : idx + chunk_size]
            skill_names = [c.skill_name for c in chunk]
            tasks = []
            for item in chunk:
                tasks.append(
                    (
                        (
                            f"Learn {item.skill_name} fundamentals to "
                            f"{item.recommended_proficiency} level"
                        ),
                        "study",
                        resources[:1],
                    )
                )
                tasks.append(
                    (
                        f"Complete 3 hands-on exercises applying {item.skill_name}",
                        "practice",
                        resources[1:2],
                    )
                )
            milestone_specs.append(
                {
                    "title": f"Core Foundations: {' & '.join(skill_names)}",
                    "description": (
                        f"Close high-priority missing required skills for {career.title}."
                    ),
                    "skills": skill_names,
                    "hours": 14 * len(chunk),
                    "tasks": tasks,
                }
            )

    if developing_items:
        dev_names = [d.skill_name for d in developing_items]
        milestone_specs.append(
            {
                "title": f"Level Up Existing Skills: {', '.join(dev_names[:3])}",
                "description": (
                    "Advance your developing skills to target production proficiency."
                ),
                "skills": dev_names,
                "hours": 10 * len(developing_items),
                "tasks": [
                    (
                        (
                            f"Upgrade {d.skill_name} from {d.student_proficiency} "
                            f"to {d.recommended_proficiency}"
                        ),
                        "practice",
                        resources[:1],
                    )
                    for d in developing_items
                ],
            }
        )

    if missing_preferred:
        pref_names = [p.skill_name for p in missing_preferred]
        milestone_specs.append(
            {
                "title": f"Role Accelerators: {', '.join(pref_names[:3])}",
                "description": (
                    f"Add preferred tooling that strengthens {career.title} applications."
                ),
                "skills": pref_names,
                "hours": 8 * len(missing_preferred),
                "tasks": [
                    (
                        f"Explore {p.skill_name} workflows and build a mini-demo",
                        "study",
                        resources[:1],
                    )
                    for p in missing_preferred
                ],
            }
        )

    if not milestone_specs:
        matched_names = [m.skill_name for m in gap_result.matched_skills[:3]]
        focus_label = ", ".join(matched_names) or career.title
        milestone_specs.append(
            {
                "title": "Skill Mastery & Applied Reinforcement",
                "description": (
                    f"You already meet core requirements for {career.title}. "
                    "Focus on depth and timed problem solving."
                ),
                "skills": matched_names,
                "hours": 12,
                "tasks": [
                    (
                        f"Solve advanced real-world scenarios using {focus_label}",
                        "practice",
                        resources[:1],
                    )
                ],
            }
        )

    # Practical Portfolio Project Milestone
    proj_tasks: list[tuple[str, str, list[dict[str, str]]]] = [
        (f"Build Portfolio Project: {idea}", "project", [])
        for idea in (project_ideas[:2] or [f"{career.title} Capstone Project"])
    ]
    milestone_specs.append(
        {
            "title": f"Practical {career.title} Portfolio Projects",
            "description": "Ship documented projects on GitHub demonstrating end-to-end skills.",
            "skills": [career.title],
            "hours": 20,
            "tasks": proj_tasks,
        }
    )

    # Resume & Interview Preparation Milestone
    milestone_specs.append(
        {
            "title": "Resume & Interview Preparation",
            "description": (
                f"Tailor your resume bullets and practice technical/HR rounds for {career.title}."
            ),
            "skills": ["Interview Prep", "Resume Readiness"],
            "hours": 10,
            "tasks": [
                (
                    f"Align resume keywords and project metrics for {career.title}",
                    "prep",
                    [],
                ),
                (
                    f"Complete 2 mock technical & behavioral Q&A sets for {career.title}",
                    "prep",
                    [],
                ),
            ],
        }
    )

    for m_idx, spec in enumerate(milestone_specs, start=1):
        milestone = RoadmapMilestone(
            roadmap_id=roadmap.id,
            order_index=m_idx,
            title=f"Phase {m_idx}: {spec['title']}",
            description=spec["description"],
            skills_covered=spec["skills"],
            estimated_hours=spec["hours"],
            status="pending",
        )
        db.add(milestone)
        db.flush()

        for t_idx, (t_title, t_type, t_res) in enumerate(spec["tasks"], start=1):
            db.add(
                RoadmapTask(
                    milestone_id=milestone.id,
                    order_index=t_idx,
                    title=t_title,
                    task_type=t_type,
                    resource_urls=t_res,
                    is_completed=False,
                )
            )

    db.commit()
    return get_owned_roadmap(db, roadmap.id, user)


def get_owned_roadmap(db: Session, roadmap_id: uuid.UUID, user: User) -> Roadmap:
    """Load roadmap tree and enforce user ownership."""
    roadmap = db.scalar(
        select(Roadmap)
        .options(
            selectinload(Roadmap.career),
            selectinload(Roadmap.milestones).selectinload(RoadmapMilestone.tasks),
        )
        .where(Roadmap.id == roadmap_id)
    )
    if roadmap is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap not found")
    if roadmap.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not permitted to access another student's roadmap",
        )
    return roadmap


def list_my_roadmaps(db: Session, user: User) -> list[Roadmap]:
    return list(
        db.scalars(
            select(Roadmap)
            .options(
                selectinload(Roadmap.career),
                selectinload(Roadmap.milestones).selectinload(RoadmapMilestone.tasks),
            )
            .where(Roadmap.user_id == user.id)
            .order_by(Roadmap.created_at.desc())
        ).all()
    )


def toggle_roadmap_task(
    db: Session,
    roadmap_id: uuid.UUID,
    task_id: uuid.UUID,
    is_completed: bool,
    user: User,
) -> Roadmap:
    """Toggle task completion and atomically recalculate milestone & roadmap percentages."""
    roadmap = get_owned_roadmap(db, roadmap_id, user)
    target_task: RoadmapTask | None = None
    for milestone in roadmap.milestones:
        for task in milestone.tasks:
            if task.id == task_id:
                target_task = task
                break
        if target_task is not None:
            break

    if target_task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    target_task.is_completed = is_completed
    target_task.completed_at = datetime.now(UTC) if is_completed else None

    total_tasks = 0
    done_tasks = 0
    for milestone in roadmap.milestones:
        m_total = len(milestone.tasks)
        m_done = sum(1 for t in milestone.tasks if t.is_completed)
        total_tasks += m_total
        done_tasks += m_done
        if m_done == 0:
            milestone.status = "pending"
        elif m_done < m_total:
            milestone.status = "in_progress"
        else:
            milestone.status = "completed"

    roadmap.completion_pct = round((done_tasks / total_tasks) * 100) if total_tasks > 0 else 0
    roadmap.status = "completed" if roadmap.completion_pct == 100 else "active"
    db.commit()
    return get_owned_roadmap(db, roadmap.id, user)


def get_student_progress_summary(db: Session, user: User) -> ProgressSummaryOut:
    """Aggregate real dashboard & longitudinal skill progress metrics from PostgreSQL."""
    profile, student_skills = _get_student_skill_map(db, user)
    roadmaps = list_my_roadmaps(db, user)

    total_tasks = 0
    done_tasks = 0
    completed_project_tasks = 0
    for rm in roadmaps:
        for ms in rm.milestones:
            for t in ms.tasks:
                total_tasks += 1
                if t.is_completed:
                    done_tasks += 1
                    if t.task_type == "project":
                        completed_project_tasks += 1

    avg_roadmap_pct = (
        round(sum(rm.completion_pct for rm in roadmaps) / len(roadmaps)) if roadmaps else 0
    )

    submitted_assessments = list(
        db.scalars(
            select(AssessmentResult)
            .join(Assessment, Assessment.id == AssessmentResult.assessment_id)
            .where(AssessmentResult.user_id == user.id, Assessment.status == "submitted")
            .order_by(AssessmentResult.created_at.desc())
        ).all()
    )
    top_domain = None
    if submitted_assessments and submitted_assessments[0].top_domains:
        top_domain = str(submitted_assessments[0].top_domains[0].get("label", ""))

    logs = list(
        db.scalars(
            select(SkillProgressLog)
            .options(selectinload(SkillProgressLog.skill))
            .where(SkillProgressLog.user_id == user.id)
            .order_by(SkillProgressLog.recorded_at.desc())
            .limit(20)
        ).all()
    )

    profile_projects_count = len(profile.projects or []) if profile else 0
    completed_portfolio_projects = len(
        list(
            db.scalars(
                select(StudentProject.id).where(
                    StudentProject.user_id == user.id,
                    StudentProject.status == "completed",
                )
            ).all()
        )
    )

    return ProgressSummaryOut(
        profile_completion_pct=profile.completion_pct if profile else 0,
        skill_count=len(student_skills),
        assessment_count=len(submitted_assessments),
        latest_assessment_top_domain=top_domain,
        active_roadmap_count=len(roadmaps),
        average_roadmap_completion_pct=avg_roadmap_pct,
        completed_tasks_count=done_tasks,
        total_tasks_count=total_tasks,
        completed_projects_count=(
            profile_projects_count + completed_project_tasks + completed_portfolio_projects
        ),
        skill_progress_history=[
            SkillProgressEntryOut(
                skill_name=log.skill.name if log.skill else "Skill",
                previous_proficiency=log.previous_proficiency,
                new_proficiency=log.new_proficiency,
                recorded_at=log.recorded_at,
            )
            for log in logs
        ],
    )
