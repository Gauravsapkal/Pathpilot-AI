from datetime import UTC, datetime
from typing import Any

import httpx

from app.integrations.jobs.base import BaseJobAdapter, NormalizedJobRecord, ProviderFetchResult
from app.integrations.jobs.normalizer import (
    normalize_employment_type,
    normalize_experience_level,
    normalize_remote_type,
    sanitize_html,
    validate_apply_url,
)


def _parse_epoch_or_iso(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, int | float):
        return datetime.fromtimestamp(float(value), tz=UTC)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            dt = datetime.fromisoformat(stripped.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            return None
    return None


class HimalayasAdapter(BaseJobAdapter):
    """Adapter for the Himalayas public remote jobs REST JSON API."""

    provider_key = "himalayas"
    base_url = "https://himalayas.app/jobs/api"

    def fetch_jobs(
        self,
        config: dict[str, Any],
        *,
        client: httpx.Client | None = None,
    ) -> ProviderFetchResult:
        limit = max(1, min(int(config.get("limit", 25)), 50))
        max_pages = max(1, min(int(config.get("pages", 1)), 3))

        records: list[NormalizedJobRecord] = []
        cursor: str | None = None

        for _ in range(max_pages):
            params: dict[str, Any] = {"limit": limit}
            if cursor:
                params["cursor"] = cursor

            payload = self._get_json(self.base_url, params=params, client=client)
            items = payload.get("jobs", []) if isinstance(payload, dict) else []
            if not isinstance(items, list) or not items:
                break

            for item in items:
                if not isinstance(item, dict):
                    continue
                apply_url = validate_apply_url(item.get("applicationLink") or item.get("guid"))
                title = str(item.get("title") or "").strip()[:240]
                company = str(item.get("companyName") or "").strip()[:180]
                external_id = str(item.get("guid") or apply_url or "").strip()[:500]
                if not apply_url or not title or not company or not external_id:
                    continue

                raw_locations = item.get("locationRestrictions") or []
                locations = [str(loc).strip() for loc in raw_locations if str(loc).strip()]
                location = (
                    f"Remote ({', '.join(locations[:3])})"
                    if locations
                    else "Remote (Worldwide)"
                )[:180]
                country = locations[0][:80] if len(locations) == 1 else None

                employment_type = normalize_employment_type(item.get("employmentType"), title)
                seniority = item.get("seniority") or []
                experience_level = normalize_experience_level(seniority, title, employment_type)

                categories = [str(c).replace("-", " ") for c in (item.get("categories") or [])]
                parent_cats = [str(c) for c in (item.get("parentCategories") or [])]
                description_raw = str(item.get("description") or item.get("excerpt") or "")

                min_sal = item.get("minSalary")
                max_sal = item.get("maxSalary")
                raw_currency = item.get("currency")
                currency = str(raw_currency).strip().upper()[:10] if raw_currency else None

                records.append(
                    NormalizedJobRecord(
                        external_job_id=external_id,
                        title=title,
                        company=company,
                        location=location,
                        country=country,
                        remote_type=normalize_remote_type(location, "remote", description_raw),
                        employment_type=employment_type,
                        experience_level=experience_level,
                        description_sanitized=sanitize_html(description_raw),
                        raw_tags=[*categories, *parent_cats],
                        salary_min=float(min_sal) if isinstance(min_sal, int | float) else None,
                        salary_max=float(max_sal) if isinstance(max_sal, int | float) else None,
                        salary_currency=currency,
                        posted_at=_parse_epoch_or_iso(item.get("pubDate")),
                        apply_url=apply_url,
                        expires_at=_parse_epoch_or_iso(item.get("expiryDate")),
                    )
                )

            next_cursor = payload.get("nextCursor") if isinstance(payload, dict) else None
            if not next_cursor or next_cursor == cursor:
                break
            cursor = str(next_cursor)

        return ProviderFetchResult(jobs=records, fetched_count=len(records))
