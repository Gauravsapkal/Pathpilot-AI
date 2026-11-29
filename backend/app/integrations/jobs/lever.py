from datetime import UTC, datetime
from typing import Any

import httpx

from app.integrations.jobs.base import (
    BaseJobAdapter,
    JobProviderError,
    NormalizedJobRecord,
    ProviderFetchResult,
)
from app.integrations.jobs.normalizer import (
    normalize_employment_type,
    normalize_experience_level,
    normalize_remote_type,
    sanitize_html,
    validate_apply_url,
)


def _parse_millis(value: Any) -> datetime | None:
    if isinstance(value, int | float):
        return datetime.fromtimestamp(float(value) / 1000.0, tz=UTC)
    return None


class LeverAdapter(BaseJobAdapter):
    """Adapter for Lever public per-company postings JSON API."""

    provider_key = "lever"

    def fetch_jobs(
        self,
        config: dict[str, Any],
        *,
        client: httpx.Client | None = None,
    ) -> ProviderFetchResult:
        raw_slugs = config.get("company_slugs") or []
        company_slugs = [str(slug).strip() for slug in raw_slugs if str(slug).strip()]
        if not company_slugs:
            return ProviderFetchResult(jobs=[], fetched_count=0)

        records: list[NormalizedJobRecord] = []
        partial_errors: list[str] = []

        for slug in company_slugs:
            url = f"https://api.lever.co/v0/postings/{slug}"
            try:
                payload = self._get_json(url, params={"mode": "json"}, client=client)
            except JobProviderError as exc:
                partial_errors.append(f"{slug}: {exc}")
                continue

            if not isinstance(payload, list):
                continue

            for item in payload:
                if not isinstance(item, dict):
                    continue
                apply_url = validate_apply_url(item.get("hostedUrl") or item.get("applyUrl"))
                title = str(item.get("text") or "").strip()[:240]
                raw_id = item.get("id")
                if not apply_url or not title or not raw_id:
                    continue

                raw_cats = item.get("categories")
                cats: dict[str, Any] = raw_cats if isinstance(raw_cats, dict) else {}
                location = str(cats.get("location") or "Unspecified")[:180]
                commitment = cats.get("commitment")
                team = cats.get("team")
                department = cats.get("department")
                workplace = item.get("workplaceType")

                list_sections = "\n".join(
                    f"{sec.get('text', '')}: {sec.get('content', '')}"
                    for sec in (item.get("lists") or [])
                    if isinstance(sec, dict)
                )
                raw_desc = (
                    f"{item.get('description') or item.get('descriptionPlain') or ''}\n"
                    f"{list_sections}"
                )
                description = sanitize_html(raw_desc)
                employment_type = normalize_employment_type(
                    str(commitment) if commitment else None, title
                )
                experience_level = normalize_experience_level(None, title, employment_type)
                remote_type = normalize_remote_type(
                    location,
                    str(workplace) if workplace else None,
                    description,
                )

                tags = [str(val) for val in (team, department, commitment) if val]
                salary_range = item.get("salaryRange")
                salary_min = None
                salary_max = None
                salary_currency = None
                if isinstance(salary_range, dict):
                    salary_min = (
                        float(salary_range["min"])
                        if isinstance(salary_range.get("min"), int | float)
                        else None
                    )
                    salary_max = (
                        float(salary_range["max"])
                        if isinstance(salary_range.get("max"), int | float)
                        else None
                    )
                    if salary_range.get("currency"):
                        salary_currency = str(salary_range["currency"]).strip().upper()[:10]

                records.append(
                    NormalizedJobRecord(
                        external_job_id=f"{slug}:{raw_id}"[:500],
                        title=title,
                        company=slug.replace("-", " ").title()[:180],
                        location=location,
                        country=None,
                        remote_type=remote_type,
                        employment_type=employment_type,
                        experience_level=experience_level,
                        description_sanitized=description,
                        raw_tags=tags,
                        salary_min=salary_min,
                        salary_max=salary_max,
                        salary_currency=salary_currency,
                        posted_at=_parse_millis(item.get("createdAt")),
                        apply_url=apply_url,
                    )
                )

        if partial_errors and not records and len(partial_errors) == len(company_slugs):
            raise JobProviderError("; ".join(partial_errors))

        return ProviderFetchResult(
            jobs=records,
            fetched_count=len(records),
            partial_errors=partial_errors,
        )
