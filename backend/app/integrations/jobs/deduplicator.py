import hashlib
import re

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def normalize_key_part(value: str | None) -> str:
    """Normalize text fragment into a compact lowercase alphanumeric token."""
    if not value:
        return ""
    return _NON_ALNUM_RE.sub(" ", value.lower()).strip()


def compute_dedup_hash(title: str, company: str, location: str) -> str:
    """Compute secondary cross-source deduplication fingerprint."""
    normalized = "|".join(
        [
            normalize_key_part(title),
            normalize_key_part(company),
            normalize_key_part(location),
        ]
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
