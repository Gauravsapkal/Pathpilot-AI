from celery.signals import worker_ready
from redis import Redis

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.campus_placement_service import send_upcoming_round_reminders
from app.services.job_sync_service import (
    expire_stale_jobs,
    sync_all_enabled_sources,
    sync_job_source,
)
from app.services.tpo_opportunity_service import expire_overdue_tpo_opportunities
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.sync_enabled_job_sources")
def sync_enabled_job_sources() -> dict[str, int]:
    """Synchronize all enabled external job providers into PostgreSQL."""
    with SessionLocal() as db:
        logs = sync_all_enabled_sources(db)
        return {
            "sources_run": len(logs),
            "inserted": sum(log.inserted_count for log in logs),
            "updated": sum(log.updated_count for log in logs),
        }


@celery_app.task(name="app.workers.tasks.sync_single_job_source")
def sync_single_job_source(provider_key: str, force: bool = False) -> dict[str, str | int]:
    """Synchronize one specified job provider key."""
    with SessionLocal() as db:
        log = sync_job_source(db, provider_key, force=force)
        return {
            "provider": provider_key,
            "status": log.status,
            "inserted": log.inserted_count,
            "updated": log.updated_count,
        }


@celery_app.task(name="app.workers.tasks.expire_stale_jobs_task")
def expire_stale_jobs_task() -> dict[str, int]:
    """Mark expired or stale job listings inactive."""
    with SessionLocal() as db:
        return {"expired_count": expire_stale_jobs(db)}


@celery_app.task(name="app.workers.tasks.expire_tpo_opportunities_task")
def expire_tpo_opportunities_task() -> dict[str, int]:
    """Mark overdue published TPO opportunities as expired."""
    with SessionLocal() as db:
        return {"expired_tpo_count": expire_overdue_tpo_opportunities(db)}


@celery_app.task(name="app.workers.tasks.send_round_reminder_task")
def send_round_reminder_task() -> dict[str, int]:
    """Send 24h reminders to active applicants before scheduled placement rounds."""
    with SessionLocal() as db:
        return {"reminders_sent": send_upcoming_round_reminders(db)}


@worker_ready.connect
def _trigger_initial_job_sync(**_kwargs: object) -> None:
    """Enqueue an initial real-job sync once per 6-hour window when a worker boots."""
    settings = get_settings()
    if settings.app_env == "test":
        return
    client: Redis | None = None
    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=1.5, socket_timeout=1.5)
        if client.set("pathpilot:initial_job_sync", "1", nx=True, ex=21600):
            sync_enabled_job_sources.delay()
    except Exception:
        pass
    finally:
        if client is not None:
            client.close()
