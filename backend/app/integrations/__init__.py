"""External job provider integrations, normalization, and deduplication."""

from app.integrations.jobs.registry import get_job_adapter

__all__ = ["get_job_adapter"]
