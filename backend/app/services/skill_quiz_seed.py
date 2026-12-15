from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.prep import SkillQuiz, SkillQuizQuestion
from app.models.profile import Skill


class _SeedQuestion(TypedDict):
    q: str
    opts: list[str]
    ans: int
    diff: str
    exp: str


# Seeded question banks for core technical skills (plus deterministic builder for any skill).
_QUESTION_BANKS: dict[str, list[_SeedQuestion]] = {
    "python": [
        {
            "q": (
                "Which built-in Python data structure preserves insertion order and "
                "offers O(1) average key lookup?"
            ),
            "opts": ["set", "dict", "tuple", "deque"],
            "ans": 1,
            "diff": "beginner",
            "exp": (
                "Python dicts preserve insertion order (guaranteed since Python 3.7) "
                "with O(1) average hash-table lookup."
            ),
        },
        {
            "q": (
                "What does a Python generator function use instead of `return` "
                "to yield values lazily?"
            ),
            "opts": ["await", "emit", "yield", "async"],
            "ans": 2,
            "diff": "beginner",
            "exp": "Using `yield` pauses execution and produces items lazily on iteration.",
        },
        {
            "q": (
                "Why should mutable objects like `[]` never be used as default "
                "function parameter values?"
            ),
            "opts": [
                "Python raises a SyntaxError at import time",
                "The default list is created once at definition and shared across calls",
                "Default lists become immutable tuples automatically",
                "They bypass garbage collection permanently",
            ],
            "ans": 1,
            "diff": "intermediate",
            "exp": (
                "Default argument expressions evaluate once when `def` runs, "
                "so mutations persist across calls."
            ),
        },
        {
            "q": "Which module provides context managers using decorators like `@contextmanager`?",
            "opts": ["functools", "itertools", "contextlib", "typing"],
            "ans": 2,
            "diff": "intermediate",
            "exp": (
                "`contextlib.contextmanager` turns a generator function into a "
                "`with`-statement context manager."
            ),
        },
        {
            "q": (
                "In FastAPI / Pydantic v2, which method converts a BaseModel instance "
                "to a Python dictionary?"
            ),
            "opts": ["model_dump()", "to_json()", "as_dict()", "serialize()"],
            "ans": 0,
            "diff": "beginner",
            "exp": "Pydantic v2 uses `model_dump()` (replacing v1's `.dict()`).",
        },
    ],
    "sql": [
        {
            "q": "Which SQL clause filters groups *after* aggregation (`GROUP BY`)?",
            "opts": ["WHERE", "HAVING", "ORDER BY", "DISTINCT"],
            "ans": 1,
            "diff": "beginner",
            "exp": "`WHERE` filters rows before grouping; `HAVING` filters grouped aggregates.",
        },
        {
            "q": "What does `LEFT JOIN` return when there is no matching row in the right table?",
            "opts": [
                "Drops the left row completely",
                "Returns the left row with NULL values for right-table columns",
                "Raises a foreign key error",
                "Duplicates the previous matched row",
            ],
            "ans": 1,
            "diff": "beginner",
            "exp": (
                "`LEFT JOIN` keeps every row from the left table and fills unmatched "
                "right columns with NULL."
            ),
        },
        {
            "q": (
                "Which SQL window function assigns consecutive ranks with NO gaps "
                "when ties occur?"
            ),
            "opts": ["ROW_NUMBER()", "RANK()", "DENSE_RANK()", "NTILE()"],
            "ans": 2,
            "diff": "intermediate",
            "exp": (
                "`DENSE_RANK()` shares rank on ties without skipping subsequent rank integers."
            ),
        },
        {
            "q": "Why do parameterized queries (`$1`, `:param`) protect against SQL injection?",
            "opts": [
                "They encrypt database rows automatically",
                "They bind values separately so input cannot alter SQL syntax",
                "They disable SELECT statements",
                "They force read-only transactions",
            ],
            "ans": 1,
            "diff": "beginner",
            "exp": "Bound parameters are never parsed as SQL keywords or syntax.",
        },
        {
            "q": (
                "Which index property is MOST helpful when frequently querying "
                "`(user_id, created_at DESC)`?"
            ),
            "opts": [
                "A composite B-tree index on `(user_id, created_at)`",
                "Hashing only `created_at`",
                "Removing primary keys",
                "A GIN index on integers",
            ],
            "ans": 0,
            "diff": "intermediate",
            "exp": (
                "A composite B-tree index matching leading `user_id` equality and "
                "`created_at` sort avoids full table scans."
            ),
        },
    ],
    "react": [
        {
            "q": (
                "Why should React list items use stable unique `key` props instead "
                "of array indices when reordering?"
            ),
            "opts": [
                "Keys control CSS grid columns",
                "Stable keys let React match DOM nodes and preserve component state",
                "Array indices cause TypeScript build errors",
                "Keys automatically memoize child props",
            ],
            "ans": 1,
            "diff": "beginner",
            "exp": (
                "Using unstable index keys during insertions or reordering can bind "
                "component state to the wrong item."
            ),
        },
        {
            "q": "What happens when a `useEffect` cleanup function is returned?",
            "opts": [
                "It runs before the next effect execution and on component unmount",
                "It runs only if an error is thrown",
                "It blocks initial rendering synchronously",
                "It clears React Router history",
            ],
            "ans": 0,
            "diff": "beginner",
            "exp": "Cleanup functions tear down subscriptions before re-running or unmounting.",
        },
        {
            "q": (
                "In TanStack React Query, what does "
                "`queryClient.invalidateQueries({ queryKey })` trigger?"
            ),
            "opts": [
                "Logs the user out",
                "Marks matching cached queries stale and refetches active ones",
                "Clears browser localStorage",
                "Forces a full page reload",
            ],
            "ans": 1,
            "diff": "intermediate",
            "exp": "Invalidation marks cache entries stale and triggers background refetches.",
        },
        {
            "q": (
                "Which hook persists a mutable value across renders WITHOUT "
                "triggering re-renders when updated?"
            ),
            "opts": ["useState", "useReducer", "useRef", "useMemo"],
            "ans": 2,
            "diff": "beginner",
            "exp": "Mutating `ref.current` does not schedule a React component re-render.",
        },
        {
            "q": "Why must React Hooks never be called conditionally inside `if` blocks?",
            "opts": [
                "Hooks rely on consistent call order across renders for internal state slots",
                "JavaScript forbids functions inside `if` statements",
                "Vite strips conditional calls during minification",
                "It disables CSS modules",
            ],
            "ans": 0,
            "diff": "intermediate",
            "exp": "React maps hook state by call order on every component render.",
        },
    ],
    "git": [
        {
            "q": (
                "Which command creates a new commit that cleanly undoes an "
                "already-pushed commit without rewriting history?"
            ),
            "opts": ["git reset --hard", "git revert <commit>", "git clean -fd", "git rebase -f"],
            "ans": 1,
            "diff": "beginner",
            "exp": "`git revert` appends an inverse commit cleanly without rewriting history.",
        },
        {
            "q": "What does `git stash` do?",
            "opts": [
                "Deletes untracked files permanently",
                "Temporarily shelves uncommitted working tree changes onto a stack",
                "Pushes local tags to origin",
                "Merges main into current branch",
            ],
            "ans": 1,
            "diff": "beginner",
            "exp": "`git stash` shelves dirty edits cleanly so you can switch branches safely.",
        },
        {
            "q": "What is the main difference between `git fetch` and `git pull`?",
            "opts": [
                "`git fetch` downloads updates without merging into your working branch",
                "`git pull` works offline only",
                "`git fetch` deletes local branches",
                "There is no difference",
            ],
            "ans": 0,
            "diff": "beginner",
            "exp": "`git pull` performs `git fetch` followed by `git merge` (or rebase).",
        },
        {
            "q": "Which file defines patterns of files that Git should not track?",
            "opts": [".gitconfig", ".gitignore", ".gitattributes", ".gitmodules"],
            "ans": 1,
            "diff": "beginner",
            "exp": "`.gitignore` keeps secrets and artifacts (`.env`, `node_modules`) untracked.",
        },
        {
            "q": "How do you create and switch to `feat/auth` in a single Git command?",
            "opts": [
                "git switch -c feat/auth",
                "git init feat/auth",
                "git branch --push feat/auth",
                "git commit -b feat/auth",
            ],
            "ans": 0,
            "diff": "beginner",
            "exp": "`git switch -c <branch>` creates and checks out the new branch.",
        },
    ],
    "docker": [
        {
            "q": (
                "Why place `COPY package*.json ./` and `RUN npm ci` BEFORE `COPY . .` "
                "in a Dockerfile?"
            ),
            "opts": [
                "Docker ignores later COPY instructions otherwise",
                "Docker layer caching reuses installed dependencies on source edits",
                "It shrinks base OS kernels automatically",
                "Containers fail DNS lookups without it",
            ],
            "ans": 1,
            "diff": "intermediate",
            "exp": "Ordering dependencies before source maximizes Docker build layer caching.",
        },
        {
            "q": (
                "Which Compose directive waits until Postgres passes health checks "
                "before starting backend?"
            ),
            "opts": [
                "`depends_on: postgres: condition: service_healthy`",
                "`ports: 5432:5432`",
                "`restart: always`",
                "`volumes: pgdata`",
            ],
            "ans": 0,
            "diff": "intermediate",
            "exp": "`condition: service_healthy` waits for Postgres readiness before boot.",
        },
        {
            "q": "What is the difference between a Docker image and a container?",
            "opts": [
                "An image is an immutable template; a container is a running/stopped instance",
                "Containers only run on Windows",
                "Images cannot contain environment variables",
                "They are identical terms",
            ],
            "ans": 0,
            "diff": "beginner",
            "exp": "Containers run an isolated writable layer on top of a read-only image.",
        },
        {
            "q": "Which file excludes `.venv`, `node_modules`, and `.git` from Docker builds?",
            "opts": [".gitignore", ".dockerignore", "Dockerfile.exclude", "compose.ignore"],
            "ans": 1,
            "diff": "beginner",
            "exp": "`.dockerignore` keeps unnecessary local files out of the build context.",
        },
        {
            "q": "Why should production Dockerfiles run app processes as `USER appuser`?",
            "opts": [
                "To increase network bandwidth",
                "Principle of least privilege to limit container breakout blast radius",
                "Python requires non-root users for uvicorn",
                "Docker prohibits root users",
            ],
            "ans": 1,
            "diff": "intermediate",
            "exp": "Running non-root limits potential privilege escalation impact.",
        },
    ],
}


def _generic_questions_for_skill(skill: Skill) -> list[_SeedQuestion]:
    name = skill.name
    return [
        {
            "q": (
                f"When applying {name} on a production engineering team, "
                "which practice best ensures reliability?"
            ),
            "opts": [
                "Automated checks, clear documentation, and measurable validation",
                "Skipping version control to move faster",
                "Hardcoding credentials directly inside source files",
                "Ignoring error states and edge-case inputs",
            ],
            "ans": 0,
            "diff": "beginner",
            "exp": f"Production {name} relies on verification, repeatable tests, and hygiene.",
        },
        {
            "q": (
                f"How should you handle unexpected or malformed external inputs "
                f"in a {name} workflow?"
            ),
            "opts": [
                "Validate schemas/boundaries explicitly and fail with structured errors",
                "Silently ignore all errors with bare catch-all blocks",
                "Expose full stack traces and secrets to end users",
                "Assume client-side checks alone are sufficient",
            ],
            "ans": 0,
            "diff": "beginner",
            "exp": "Explicit validation prevents corrupted state and security bugs.",
        },
        {
            "q": (
                f"Which approach makes {name} deliverables easiest for teammates "
                "to review and maintain?"
            ),
            "opts": [
                "Small, single-responsibility modules with clear naming",
                "Duplicating large code blocks across every page",
                "Avoiding tests until after deployment",
                "Combining unrelated concerns into one giant file",
            ],
            "ans": 0,
            "diff": "intermediate",
            "exp": "Modular structure reduces duplication and lowers debugging cost.",
        },
        {
            "q": (
                f"When profiling bottlenecks in {name}-based systems, "
                "what is the right first step?"
            ),
            "opts": [
                "Measure latency/throughput to locate the real bottleneck first",
                "Rewrite the entire application from scratch immediately",
                "Disable logging permanently",
                "Cache sensitive user credentials publicly",
            ],
            "ans": 0,
            "diff": "intermediate",
            "exp": "Data-driven profiling prevents misplaced optimizations.",
        },
        {
            "q": (
                f"Before marking a {name} portfolio milestone complete, "
                "what proves competence best?"
            ),
            "opts": [
                "Working tests, clean README steps, and reproducible outcomes",
                "Only sharing screenshots without running code",
                "Committing temporary build artifacts without source files",
                "Leaving known broken paths undocumented",
            ],
            "ans": 0,
            "diff": "beginner",
            "exp": "Recruiters and TPOs value reproducible proof and verification.",
        },
    ]


def ensure_skill_quizzes(db: Session) -> None:
    """Idempotently ensure active skills in the database have verification quizzes."""
    skills = list(db.scalars(select(Skill).where(Skill.is_active.is_(True))).all())
    if not skills:
        return

    existing_skill_ids = set(db.scalars(select(SkillQuiz.skill_id)).all())
    inserted = False

    for skill in skills:
        if skill.id in existing_skill_ids:
            continue
        quiz = SkillQuiz(
            skill_id=skill.id,
            title=f"{skill.name} Skill Verification Assessment",
            time_limit_seconds=300,
            pass_threshold_pct=60,
            is_active=True,
        )
        db.add(quiz)
        db.flush()

        bank = _QUESTION_BANKS.get(skill.slug.lower()) or _generic_questions_for_skill(skill)
        for idx, item in enumerate(bank):
            db.add(
                SkillQuizQuestion(
                    quiz_id=quiz.id,
                    question_text=item["q"],
                    options=list(item["opts"]),
                    correct_index=item["ans"],
                    explanation=item["exp"],
                    difficulty=item["diff"],
                    order_index=idx + 1,
                )
            )
        inserted = True

    if inserted:
        db.commit()
