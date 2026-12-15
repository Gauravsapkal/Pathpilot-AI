import ssl

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "pathpilot_workers",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

_celery_conf: dict[str, object] = {
    "timezone": "UTC",
    "enable_utc": True,
    "task_serializer": "json",
    "result_serializer": "json",
    "accept_content": ["json"],
    "task_acks_late": True,
    "worker_prefetch_multiplier": 1,
    "beat_schedule": {
        "sync-enabled-job-sources": {
            "task": "app.workers.tasks.sync_enabled_job_sources",
            "schedule": float(settings.job_sync_interval_minutes * 60),
        },
        "expire-stale-jobs": {
            "task": "app.workers.tasks.expire_stale_jobs_task",
            "schedule": 86400.0,
        },
        "expire-tpo-opportunities": {
            "task": "app.workers.tasks.expire_tpo_opportunities_task",
            "schedule": 900.0,
        },
        "send-round-reminders": {
            "task": "app.workers.tasks.send_round_reminder_task",
            "schedule": 3600.0,
        },
    },
}

if settings.celery_broker_url.startswith("rediss://"):
    _celery_conf["broker_use_ssl"] = {"ssl_cert_reqs": ssl.CERT_REQUIRED}
if settings.celery_result_backend.startswith("rediss://"):
    _celery_conf["redis_backend_use_ssl"] = {"ssl_cert_reqs": ssl.CERT_REQUIRED}

celery_app.conf.update(**_celery_conf)
