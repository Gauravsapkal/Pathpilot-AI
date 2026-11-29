import html
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

_BLOCK_TAGS = {"p", "br", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}
_IGNORED_TAGS = {"script", "style", "iframe", "object", "embed", "svg", "noscript"}

_SKILL_SYNONYMS: dict[str, list[str]] = {
    "Python": ["python", "python3"],
    "SQL": ["sql", "postgres", "postgresql", "mysql", "sqlite", "t-sql"],
    "JavaScript": ["javascript", "ecmascript", "js"],
    "TypeScript": ["typescript", "ts"],
    "React": ["react", "reactjs", "react.js", "next.js", "nextjs"],
    "FastAPI": ["fastapi"],
    "Django": ["django"],
    "Node.js": ["node.js", "nodejs", "express.js", "expressjs"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "Machine Learning": ["machine learning", "ml", "deep learning"],
    "Docker": ["docker", "containerization"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services"],
    "Linux": ["linux", "ubuntu", "bash"],
    "Git": ["git", "github", "gitlab"],
    "Excel": ["excel", "spreadsheets", "microsoft excel"],
    "Tableau": ["tableau"],
    "Power BI": ["power bi", "powerbi"],
    "Statistics": ["statistics", "statistical", "probability", "a/b testing"],
    "Data Visualization": ["data visualization", "matplotlib", "seaborn", "plotly"],
    "HTML/CSS": ["html", "css", "tailwind"],
    "REST APIs": ["rest api", "restful", "openapi", "graphql"],
    "System Design": ["system design", "distributed systems", "microservices"],
    "Cybersecurity": ["cybersecurity", "infosec", "owasp", "siem", "penetration testing"],
    "Networking": ["networking", "tcp/ip", "dns", "http"],
    "Terraform": ["terraform", "infrastructure as code", "iac"],
    "CI/CD": ["ci/cd", "github actions", "jenkins", "gitlab ci"],
    "Prompt Engineering": ["prompt engineering", "llm", "generative ai", "rag"],
    "PyTorch": ["pytorch"],
}


class _SafeTextHTMLParser(HTMLParser):
    """Strip unsafe tags and convert HTML descriptions into clean readable text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._ignore_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        lowered = tag.lower()
        if lowered in _IGNORED_TAGS:
            self._ignore_depth += 1
            return
        if self._ignore_depth == 0 and lowered in _BLOCK_TAGS:
            if lowered == "li":
                self._chunks.append("\n- ")
            else:
                self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if lowered in _IGNORED_TAGS and self._ignore_depth > 0:
            self._ignore_depth -= 1
            return
        if self._ignore_depth == 0 and lowered in _BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._ignore_depth == 0:
            self._chunks.append(data)

    def get_text(self) -> str:
        joined = "".join(self._chunks)
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in joined.splitlines()]
        cleaned: list[str] = []
        previous_blank = False
        for line in lines:
            if not line:
                if not previous_blank and cleaned:
                    cleaned.append("")
                previous_blank = True
            else:
                cleaned.append(line)
                previous_blank = False
        return "\n".join(cleaned).strip()


def sanitize_html(raw: str | None, max_length: int = 12000) -> str:
    """Convert raw HTML or text into XSS-safe, normalized plain text."""
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    parser = _SafeTextHTMLParser()
    parser.feed(unescaped)
    parser.close()
    text = parser.get_text()
    if len(text) > max_length:
        return text[: max_length - 3].rstrip() + "..."
    return text


def validate_apply_url(url: str | None) -> str | None:
    """Allow only absolute http/https apply URLs."""
    if not url:
        return None
    candidate = url.strip()
    parsed = urlsplit(candidate)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    return candidate[:1000]


def normalize_remote_type(
    location: str | None,
    explicit: str | None = None,
    description: str = "",
) -> str:
    """Classify work arrangement into remote, hybrid, or onsite."""
    combined = f"{explicit or ''} {location or ''}".lower()
    if "hybrid" in combined:
        return "hybrid"
    if any(tok in combined for tok in ("remote", "worldwide", "anywhere", "work from home", "wfh")):
        return "remote"
    if explicit and explicit.lower() in {"onsite", "on-site", "in-person", "in person", "office"}:
        return "onsite"
    if not explicit and "hybrid" in description[:500].lower():
        return "hybrid"
    if not explicit and "remote" in description[:500].lower():
        return "remote"
    return "onsite"


def normalize_employment_type(raw: str | None, title: str = "") -> str:
    """Normalize provider employment types to internship, contract, or full_time."""
    combined = f"{raw or ''} {title}".lower()
    if "intern" in combined:
        return "internship"
    if any(
        tok in combined
        for tok in ("contract", "freelance", "temporary", "part-time", "part time")
    ):
        return "contract"
    return "full_time"


def normalize_experience_level(
    raw_levels: list[str] | str | None,
    title: str = "",
    employment_type: str = "full_time",
) -> str:
    """Normalize seniority hints into internship, fresher, entry, mid, or senior."""
    if employment_type == "internship":
        return "internship"
    parts = raw_levels if isinstance(raw_levels, list) else ([raw_levels] if raw_levels else [])
    combined = f"{' '.join(str(p) for p in parts)} {title}".lower()
    if any(tok in combined for tok in ("intern", "apprentice")):
        return "internship"
    if any(tok in combined for tok in ("fresher", "new grad", "graduate", "trainee")):
        return "fresher"
    if any(tok in combined for tok in ("entry", "junior", "jr.", "associate", "level 1")):
        return "entry"
    if any(
        tok in combined for tok in ("senior", "sr.", "staff", "principal", "lead", "director", "vp")
    ):
        return "senior"
    if "mid" in combined:
        return "mid"
    return "entry"


def _contains_term(haystack: str, term: str) -> bool:
    escaped = re.escape(term.lower())
    pattern = rf"(?<![a-z0-9_]){escaped}(?![a-z0-9_])"
    return bool(re.search(pattern, haystack))


def extract_required_skills(
    title: str,
    description: str,
    tags: list[str],
    known_skills: list[str] | None = None,
) -> list[str]:
    """Extract canonical skill names present in job title, tags, or sanitized description."""
    haystack = f"{title} {' '.join(tags)} {description}".lower()
    matched: list[str] = []
    seen_lower: set[str] = set()

    for canonical, aliases in _SKILL_SYNONYMS.items():
        if any(_contains_term(haystack, alias) for alias in aliases):
            matched.append(canonical)
            seen_lower.add(canonical.lower())

    for skill in known_skills or []:
        lowered = skill.strip().lower()
        if not lowered or lowered in seen_lower:
            continue
        if len(lowered) >= 2 and _contains_term(haystack, lowered):
            matched.append(skill.strip())
            seen_lower.add(lowered)

    return matched[:15]
