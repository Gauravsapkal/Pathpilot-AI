import logging
import threading
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.jobs.base import JobProviderError, NormalizedJobRecord
from app.integrations.jobs.deduplicator import compute_dedup_hash
from app.integrations.jobs.normalizer import extract_required_skills
from app.integrations.jobs.registry import get_job_adapter
from app.models.job import Job, JobSource, JobSyncLog
from app.models.profile import Skill
from app.services.realtime_hub import publish_realtime_event

logger = logging.getLogger("pathpilot.jobs.sync")

_DEFAULT_SOURCES: list[dict[str, Any]] = [
    {
        "provider_key": "himalayas",
        "display_name": "Himalayas Remote Jobs",
        "is_enabled": True,
        "config": {"limit": 30, "pages": 1},
        "attribution_text": "Remote listings via Himalayas public API",
        "rate_limit_rpm": 30,
        "health_status": "healthy",
    },
    {
        "provider_key": "greenhouse",
        "display_name": "Greenhouse Job Boards",
        "is_enabled": False,
        "config": {"board_tokens": []},
        "attribution_text": "Company job boards via Greenhouse API",
        "rate_limit_rpm": 60,
        "health_status": "disabled",
    },
    {
        "provider_key": "lever",
        "display_name": "Lever Postings",
        "is_enabled": False,
        "config": {"company_slugs": []},
        "attribution_text": "Company postings via Lever API",
        "rate_limit_rpm": 60,
        "health_status": "disabled",
    },
    {
        "provider_key": "adzuna",
        "display_name": "Adzuna Job Search",
        "is_enabled": False,
        "config": {
            "country": "in",
            "query": "software developer data analyst",
            "results_per_page": 25,
            "page": 1,
        },
        "attribution_text": "Jobs powered by Adzuna API",
        "rate_limit_rpm": 20,
        "health_status": "disabled",
    },
]

_source_seed_lock = threading.Lock()


def ensure_default_job_sources(db: Session) -> list[JobSource]:
    """Ensure the 4 external job provider registry entries exist cleanly."""
    existing = list(
        db.scalars(
            select(JobSource)
            .where(JobSource.provider_key != "tpo_portal")
            .order_by(JobSource.provider_key.asc())
        ).all()
    )
    if len(existing) >= len(_DEFAULT_SOURCES):
        return existing

    with _source_seed_lock:
        existing_keys = set(db.scalars(select(JobSource.provider_key)).all())
        inserted = False
        for src in _DEFAULT_SOURCES:
            if src["provider_key"] in existing_keys:
                continue
            db.add(JobSource(**src))
            inserted = True
        if inserted:
            try:
                db.commit()
            except IntegrityError:
                db.rollback()

    return list(
        db.scalars(
            select(JobSource)
            .where(JobSource.provider_key != "tpo_portal")
            .order_by(JobSource.provider_key.asc())
        ).all()
    )


def expire_stale_jobs(db: Session) -> int:
    """Deactivate jobs past explicit expiry or staleness threshold."""
    settings = get_settings()
    now = datetime.now(UTC)
    stale_cutoff = now - timedelta(days=settings.job_expiry_days)

    active_jobs = list(db.scalars(select(Job).where(Job.is_active.is_(True))).all())
    expired_count = 0
    for job in active_jobs:
        expires_at = job.expires_at
        if expires_at and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        verified_at = job.last_verified_at
        if verified_at.tzinfo is None:
            verified_at = verified_at.replace(tzinfo=UTC)

        if job.tpo_profile_id is not None:
            if expires_at is not None and expires_at <= now:
                job.is_active = False
                job.opportunity_status = "expired"
                expired_count += 1
        elif (expires_at is not None and expires_at < now) or verified_at < stale_cutoff:
            job.is_active = False
            expired_count += 1

    if expired_count > 0:
        db.commit()
    return expired_count


def _upsert_normalized_records(
    db: Session,
    source: JobSource,
    records: list[NormalizedJobRecord],
    known_skills: list[str],
    now: datetime,
) -> tuple[int, int]:
    """Upsert normalized jobs with cross-source deduplication."""
    inserted = 0
    updated = 0

    existing_for_source = {
        job.external_job_id: job
        for job in db.scalars(select(Job).where(Job.source_id == source.id)).all()
    }
    other_active_hashes = set(
        db.scalars(
            select(Job.dedup_hash).where(
                Job.source_id != source.id,
                Job.is_active.is_(True),
            )
        ).all()
    )
    seen_external_ids: set[str] = set()

    for rec in records:
        if rec.external_job_id in seen_external_ids:
            continue
        seen_external_ids.add(rec.external_job_id)

        dedup_hash = compute_dedup_hash(rec.title, rec.company, rec.location)
        skills = extract_required_skills(
            rec.title, rec.description_sanitized, rec.raw_tags, known_skills
        )

        existing = existing_for_source.get(rec.external_job_id)
        if existing is not None:
            existing.dedup_hash = dedup_hash
            existing.title = rec.title
            existing.company = rec.company
            existing.location = rec.location
            existing.country = rec.country
            existing.remote_type = rec.remote_type
            existing.employment_type = rec.employment_type
            existing.experience_level = rec.experience_level
            existing.description_sanitized = rec.description_sanitized
            existing.required_skills = skills
            existing.salary_min = rec.salary_min
            existing.salary_max = rec.salary_max
            existing.salary_currency = rec.salary_currency
            existing.posted_at = rec.posted_at
            existing.apply_url = rec.apply_url
            existing.expires_at = rec.expires_at
            existing.last_verified_at = now
            existing.is_active = True
            updated += 1
            continue

        if dedup_hash in other_active_hashes:
            continue

        job = Job(
            source_id=source.id,
            external_job_id=rec.external_job_id,
            dedup_hash=dedup_hash,
            title=rec.title,
            company=rec.company,
            location=rec.location,
            country=rec.country,
            remote_type=rec.remote_type,
            employment_type=rec.employment_type,
            experience_level=rec.experience_level,
            description_sanitized=rec.description_sanitized,
            required_skills=skills,
            salary_min=rec.salary_min,
            salary_max=rec.salary_max,
            salary_currency=rec.salary_currency,
            posted_at=rec.posted_at,
            apply_url=rec.apply_url,
            expires_at=rec.expires_at,
            last_verified_at=now,
            is_active=True,
        )
        db.add(job)
        other_active_hashes.add(dedup_hash)
        inserted += 1

    return inserted, updated


def sync_job_source(
    db: Session,
    provider_key: str,
    *,
    client: httpx.Client | None = None,
    force: bool = False,
) -> JobSyncLog:
    """Run an idempotent, audited sync for one external job provider."""
    ensure_default_job_sources(db)
    source = db.scalar(select(JobSource).where(JobSource.provider_key == provider_key))
    if source is None:
        raise ValueError(f"Unknown job provider: {provider_key}")

    started_at = datetime.now(UTC)
    if not source.is_enabled and not force:
        log = JobSyncLog(
            source_id=source.id,
            status="failed",
            error_summary=f"Provider {provider_key} is disabled",
            started_at=started_at,
            finished_at=datetime.now(UTC),
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    circuit_until = source.circuit_open_until
    if circuit_until and circuit_until.tzinfo is None:
        circuit_until = circuit_until.replace(tzinfo=UTC)
    if circuit_until is not None and circuit_until > started_at and not force:
        log = JobSyncLog(
            source_id=source.id,
            status="failed",
            error_summary=f"Circuit breaker open until {circuit_until.isoformat()}",
            started_at=started_at,
            finished_at=datetime.now(UTC),
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    adapter = get_job_adapter(provider_key)
    known_skills = list(db.scalars(select(Skill.name)).all())

    try:
        result = adapter.fetch_jobs(source.config, client=client)
        now = datetime.now(UTC)
        inserted, updated = _upsert_normalized_records(
            db, source, result.jobs, known_skills, now
        )
        db.flush()
        expired = expire_stale_jobs(db)

        source.last_sync_at = now
        source.consecutive_failures = 0
        source.circuit_open_until = None
        source.health_status = "partial" if result.partial_errors else "healthy"

        sync_log = JobSyncLog(
            source_id=source.id,
            status="partial" if result.partial_errors else "success",
            fetched_count=result.fetched_count,
            inserted_count=inserted,
            updated_count=updated,
            expired_count=expired,
            error_summary="; ".join(result.partial_errors) if result.partial_errors else None,
            started_at=started_at,
            finished_at=datetime.now(UTC),
        )
        db.add(sync_log)
        db.commit()
        db.refresh(sync_log)

        if inserted > 0 or updated > 0:
            publish_realtime_event(
                {
                    "type": "jobs_synced",
                    "provider": provider_key,
                    "inserted_count": inserted,
                    "updated_count": updated,
                    "title": f"New jobs synced from {source.display_name}",
                    "description": f"{inserted} added, {updated} updated.",
                    "href": "/jobs",
                    "timestamp": datetime.now(UTC).isoformat(),
                }
            )
        return sync_log
    except (JobProviderError, Exception) as exc:
        logger.warning("Job sync failed for %s: %s", provider_key, exc)
        db.rollback()
        source = db.scalar(select(JobSource).where(JobSource.provider_key == provider_key))
        assert source is not None
        source.consecutive_failures += 1
        if source.consecutive_failures >= 3:
            source.health_status = "circuit_open"
            source.circuit_open_until = datetime.now(UTC) + timedelta(minutes=15)
        else:
            source.health_status = "degraded"

        fail_log = JobSyncLog(
            source_id=source.id,
            status="failed",
            error_summary=str(exc)[:1000],
            started_at=started_at,
            finished_at=datetime.now(UTC),
        )
        db.add(fail_log)
        db.commit()
        db.refresh(fail_log)
        return fail_log


def sync_all_enabled_sources(db: Session) -> list[JobSyncLog]:
    """Synchronize all enabled external job sources in order."""
    sources = ensure_default_job_sources(db)
    logs: list[JobSyncLog] = []
    for src in sources:
        if src.is_enabled:
            logs.append(sync_job_source(db, src.provider_key))
    return logs
