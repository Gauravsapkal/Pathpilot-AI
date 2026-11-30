from typing import Any

from app.models.job import Job
from app.models.profile import StudentProfile

_DEGREE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "undergraduate": (
        "b.tech",
        "btech",
        "b.e",
        "be ",
        "bachelor",
        "b.sc",
        "bca",
        "bba",
        "b.com",
        "ug",
    ),
    "postgraduate": ("m.tech", "mtech", "m.e", "master", "m.sc", "mca", "mba", "pg"),
    "diploma": ("diploma", "polytechnic"),
    "graduate_fresher": ("b.tech", "btech", "b.e", "bachelor", "graduate", "fresher", "any"),
}

_BRANCH_ALIASES: dict[str, tuple[str, ...]] = {
    "cse": ("cse", "computer science", "computer engineering", "cs"),
    "it": ("it", "information technology"),
    "ece": ("ece", "electronics", "communication engineering"),
    "eee": ("eee", "electrical"),
    "mech": ("mech", "mechanical"),
    "civil": ("civil",),
    "ai": ("ai", "artificial intelligence", "data science", "aiml", "ml"),
}


def _match_branch(student_branch: str, allowed_branches: list[str]) -> bool:
    norm_student = student_branch.strip().lower()
    if not norm_student:
        return False
    for allowed in allowed_branches:
        norm_allowed = allowed.strip().lower()
        if not norm_allowed:
            continue
        if norm_allowed == "all" or norm_allowed == "any":
            return True
        if norm_allowed in norm_student or norm_student in norm_allowed:
            return True
        for aliases in _BRANCH_ALIASES.values():
            if any(a in norm_allowed for a in aliases) and any(a in norm_student for a in aliases):
                return True
    return False


def _match_degree(education_level: str, required_degree: str) -> bool:
    req = required_degree.strip().lower()
    if not req or "any" in req or "all" in req:
        return True
    tokens = _DEGREE_KEYWORDS.get(education_level, ())
    if any(tok in req for tok in tokens):
        return True
    return education_level == "postgraduate" and "b.tech" in req


def evaluate_student_eligibility(
    job: Job,
    profile: StudentProfile | None,
) -> tuple[bool | None, list[str]]:
    """Evaluate student academic eligibility against a job's TPO eligibility criteria."""
    criteria: dict[str, Any] = dict(job.eligibility_criteria or {})
    if job.tpo_profile_id is None and not criteria:
        return None, []

    req_degree = str(criteria.get("required_degree") or "").strip()
    branches = [str(b).strip() for b in (criteria.get("eligible_branches") or []) if str(b).strip()]
    grad_years = [int(y) for y in (criteria.get("graduation_years") or []) if y is not None]
    min_cgpa = criteria.get("min_cgpa")
    min_pct = criteria.get("min_percentage")
    max_backlogs = criteria.get("max_backlogs")

    has_constraints = any(
        [
            req_degree,
            branches,
            grad_years,
            min_cgpa is not None,
            min_pct is not None,
            max_backlogs is not None,
        ]
    )
    if not has_constraints:
        return True, ["Open to all branches and graduation years"]

    if profile is None:
        return False, ["Complete your student profile to verify campus eligibility"]

    reasons: list[str] = []
    eligible = True

    if req_degree:
        if _match_degree(profile.education_level, req_degree):
            reasons.append(f"Education matches {req_degree}")
        else:
            eligible = False
            reasons.append(f"Requires degree: {req_degree}")

    if branches:
        if profile.branch and _match_branch(profile.branch, branches):
            reasons.append(f"Branch {profile.branch} eligible")
        elif profile.branch:
            eligible = False
            reasons.append(f"Requires branch in: {', '.join(branches)}")
        else:
            eligible = False
            reasons.append(f"Set branch in profile (eligible: {', '.join(branches)})")

    if grad_years:
        if profile.graduation_year in grad_years:
            reasons.append(f"Graduation year {profile.graduation_year} eligible")
        elif profile.graduation_year is not None:
            eligible = False
            reasons.append(f"Target batch: {', '.join(str(y) for y in grad_years)}")
        else:
            eligible = False
            reasons.append(
                f"Set graduation year in profile (target: {', '.join(str(y) for y in grad_years)})"
            )

    prefs = dict(profile.career_preferences or {})
    if min_cgpa is not None and prefs.get("cgpa") is not None:
        try:
            student_cgpa = float(prefs["cgpa"])
            if student_cgpa < float(min_cgpa):
                eligible = False
                reasons.append(f"Minimum CGPA {min_cgpa} required")
            else:
                reasons.append(f"Meets minimum CGPA {min_cgpa}")
        except (TypeError, ValueError):
            pass

    if min_pct is not None and prefs.get("percentage") is not None:
        try:
            student_pct = float(prefs["percentage"])
            if student_pct < float(min_pct):
                eligible = False
                reasons.append(f"Minimum {min_pct}% required")
            else:
                reasons.append(f"Meets minimum {min_pct}%")
        except (TypeError, ValueError):
            pass

    if max_backlogs is not None and prefs.get("active_backlogs") is not None:
        try:
            backlogs = int(prefs["active_backlogs"])
            if backlogs > int(max_backlogs):
                eligible = False
                reasons.append(f"Max {max_backlogs} active backlogs allowed")
        except (TypeError, ValueError):
            pass

    return eligible, reasons[:4]
