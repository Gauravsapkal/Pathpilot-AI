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


def _parse_iso(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


class GreenhouseAdapter(BaseJobAdapter):
    """Adapter for Greenhouse public per-company Job Board JSON endpoints."""

    provider_key = "greenhouse"

    def fetch_jobs(
        self,
        config: dict[str, Any],
        *,
        client: httpx.Client | None = None,
    ) -> ProviderFetchResult:
        raw_tokens = config.get("board_tokens") or []
        board_tokens = [str(tok).strip() for tok in raw_tokens if str(tok).strip()]
        if not board_tokens:
            return ProviderFetchResult(jobs=[], fetched_count=0)

        records: list[NormalizedJobRecord] = []
        partial_errors: list[str] = []

        for token in board_tokens:
            url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
            try:
                payload = self._get_json(url, params={"content": "true"}, client=client)
            except JobProviderError as exc:
                partial_errors.append(f"{token}: {exc}")
                continue

            jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
            if not isinstance(jobs, list):
                continue

            for item in jobs:
                if not isinstance(item, dict):
                    continue
                apply_url = validate_apply_url(item.get("absolute_url"))
                title = str(item.get("title") or "").strip()[:240]
                external_id = f"{token}:{item.get('id')}"
                if not apply_url or not title or item.get("id") is None:
                    continue

                company_raw = item.get("company_name") or token.replace("-", " ").title()
                company = str(company_raw).strip()[:180]
                loc_obj = item.get("location") or {}
                location = str(loc_obj.get("name") or "Unspecified")[:180]
                depts = [
                    str(d.get("name"))
                    for d in (item.get("departments") or [])
                    if isinstance(d, dict) and d.get("name")
                ]
                description = sanitize_html(item.get("content"))
                employment_type = normalize_employment_type(None, title)
                experience_level = normalize_experience_level(None, title, employment_type)
                remote_type = normalize_remote_type(location, None, description)

                records.append(
                    NormalizedJobRecord(
                        external_job_id=external_id[:500],
                        title=title,
                        company=company,
                        location=location,
                        country=None,
                        remote_type=remote_type,
                        employment_type=employment_type,
                        experience_level=experience_level,
                        description_sanitized=description,
                        raw_tags=depts,
                        posted_at=_parse_iso(item.get("updated_at") or item.get("first_published")),
                        apply_url=apply_url,
                    )
                )

        if partial_errors and not records and len(partial_errors) == len(board_tokens):
            raise JobProviderError("; ".join(partial_errors))

        return ProviderFetchResult(
            jobs=records,
            fetched_count=len(records),
            partial_errors=partial_errors,
        )
