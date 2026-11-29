from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "pathpilot_workers",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "sync-enabled-job-sources": {
            "task": "app.workers.tasks.sync_enabled_job_sources",
            "schedule": float(settings.job_sync_interval_minutes * 60),
        },
        "expire-stale-jobs": {
            "task": "app.workers.tasks.expire_stale_jobs_task",
            "schedule": 86400.0,
        },
    },
)
