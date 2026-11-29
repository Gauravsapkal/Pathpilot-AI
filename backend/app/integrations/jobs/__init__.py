"""Server-side job provider adapters (Himalayas, Greenhouse, Lever, Adzuna)."""

from app.integrations.jobs.base import BaseJobAdapter, NormalizedJobRecord, ProviderFetchResult
from app.integrations.jobs.registry import get_job_adapter

__all__ = [
    "BaseJobAdapter",
    "NormalizedJobRecord",
    "ProviderFetchResult",
    "get_job_adapter",
]
