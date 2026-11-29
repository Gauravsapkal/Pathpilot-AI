from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.config import get_settings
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


class AdzunaAdapter(BaseJobAdapter):
    """Adapter for Adzuna REST Search API (disabled until licensed keys are configured)."""

    provider_key = "adzuna"

    def fetch_jobs(
        self,
        config: dict[str, Any],
        *,
        client: httpx.Client | None = None,
    ) -> ProviderFetchResult:
        settings = get_settings()
        if not settings.adzuna_app_id or not settings.adzuna_app_key:
            raise JobProviderError(
                "Adzuna adapter requires ADZUNA_APP_ID and ADZUNA_APP_KEY credentials"
            )

        country = str(config.get("country") or settings.adzuna_country or "in").lower()
        currency = "INR" if country == "in" else "USD"
        query = str(config.get("query") or "software developer analyst")
        results_per_page = max(1, min(int(config.get("results_per_page", 20)), 50))
        page = max(1, int(config.get("page", 1)))

        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
        payload = self._get_json(
            url,
            params={
                "app_id": settings.adzuna_app_id,
                "app_key": settings.adzuna_app_key,
                "what": query,
                "results_per_page": results_per_page,
                "content-type": "application/json",
            },
            client=client,
        )
        items = payload.get("results", []) if isinstance(payload, dict) else []
        if not isinstance(items, list):
            return ProviderFetchResult()

        records: list[NormalizedJobRecord] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            apply_url = validate_apply_url(item.get("redirect_url"))
            title = str(item.get("title") or "").strip()[:240]
            raw_id = item.get("id")
            if not apply_url or not title or raw_id is None:
                continue

            raw_company = item.get("company")
            company_obj: dict[str, Any] = raw_company if isinstance(raw_company, dict) else {}
            raw_loc = item.get("location")
            loc_obj: dict[str, Any] = raw_loc if isinstance(raw_loc, dict) else {}
            raw_cat = item.get("category")
            cat_obj: dict[str, Any] = raw_cat if isinstance(raw_cat, dict) else {}

            company = str(company_obj.get("display_name") or "Employer")[:180]
            location = str(loc_obj.get("display_name") or country.upper())[:180]
            description = sanitize_html(item.get("description"))
            employment_type = normalize_employment_type(item.get("contract_time"), title)
            experience_level = normalize_experience_level(None, title, employment_type)
            remote_type = normalize_remote_type(location, None, description)
            tags = [str(cat_obj["label"])] if cat_obj.get("label") else []

            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")

            records.append(
                NormalizedJobRecord(
                    external_job_id=f"{country}:{raw_id}"[:500],
                    title=title,
                    company=company,
                    location=location,
                    country=country.upper(),
                    remote_type=remote_type,
                    employment_type=employment_type,
                    experience_level=experience_level,
                    description_sanitized=description,
                    raw_tags=tags,
                    salary_min=float(salary_min) if isinstance(salary_min, int | float) else None,
                    salary_max=float(salary_max) if isinstance(salary_max, int | float) else None,
                    salary_currency=currency if (salary_min or salary_max) else None,
                    posted_at=_parse_iso(item.get("created")),
                    apply_url=apply_url,
                )
            )

        return ProviderFetchResult(jobs=records, fetched_count=len(records))
