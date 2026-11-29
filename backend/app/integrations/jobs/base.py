import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx

logger = logging.getLogger("pathpilot.jobs.adapters")


@dataclass(slots=True)
class NormalizedJobRecord:
    """Provider-agnostic normalized external job record ready for DB persistence."""

    external_job_id: str
    title: str
    company: str
    location: str
    country: str | None
    remote_type: str
    employment_type: str
    experience_level: str
    description_sanitized: str
    raw_tags: list[str] = field(default_factory=list)
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    posted_at: datetime | None = None
    apply_url: str = ""
    expires_at: datetime | None = None


@dataclass(slots=True)
class ProviderFetchResult:
    """Result envelope returned by every job provider adapter."""

    jobs: list[NormalizedJobRecord] = field(default_factory=list)
    fetched_count: int = 0
    partial_errors: list[str] = field(default_factory=list)


class JobProviderError(RuntimeError):
    """Raised when an external job provider request fails unrecoverably."""


class BaseJobAdapter(ABC):
    """Abstract base class for server-side external job provider adapters."""

    provider_key: str
    default_timeout_seconds: float = 15.0
    retry_backoff_seconds: float = 1.0

    @abstractmethod
    def fetch_jobs(
        self,
        config: dict[str, Any],
        *,
        client: httpx.Client | None = None,
    ) -> ProviderFetchResult:
        """Fetch and normalize job listings from the provider API."""

    def _get_json(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        client: httpx.Client | None = None,
        max_retries: int = 2,
    ) -> Any:
        """Execute an HTTP GET request with strict timeout and backoff on 429/5xx."""
        owns_client = client is None
        http = client or httpx.Client(
            timeout=self.default_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": "PathPilotAI/0.1 (+https://pathpilot.ai)"},
        )
        try:
            last_error: Exception | None = None
            for attempt in range(max_retries + 1):
                try:
                    response = http.get(url, params=params)
                except httpx.HTTPError as exc:
                    last_error = exc
                    if attempt < max_retries and self.retry_backoff_seconds > 0:
                        time.sleep(self.retry_backoff_seconds * (2**attempt))
                    continue

                if response.status_code == 429 or response.status_code >= 500:
                    last_error = JobProviderError(
                        f"{self.provider_key} returned HTTP {response.status_code}"
                    )
                    if attempt < max_retries:
                        retry_after = response.headers.get("Retry-After")
                        delay = self.retry_backoff_seconds * (2**attempt)
                        if retry_after and retry_after.isdigit():
                            delay = min(float(retry_after), 5.0)
                        if delay > 0:
                            time.sleep(delay)
                        continue
                    raise last_error

                if response.status_code >= 400:
                    raise JobProviderError(
                        f"{self.provider_key} rejected request with HTTP {response.status_code}"
                    )

                return response.json()

            raise JobProviderError(f"{self.provider_key} request failed: {last_error}")
        finally:
            if owns_client:
                http.close()
