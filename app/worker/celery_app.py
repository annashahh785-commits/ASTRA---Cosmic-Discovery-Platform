"""Celery application for ASTRA's independently operated worker and scheduler."""

import os
from celery import Celery
from celery.schedules import crontab

broker_url = os.getenv("ASTRA_REDIS_URL")
if not broker_url:
    if os.getenv("ASTRA_ENVIRONMENT", "development").lower() == "production":
        raise RuntimeError("ASTRA_REDIS_URL must be configured for production worker/scheduler processes.")
    # Local development convenience only; production must use an explicitly
    # provisioned private Redis endpoint.
    broker_url = "redis://localhost:6379/0"

celery_app = Celery(
    "astra",
    broker=broker_url,
    backend=os.getenv("ASTRA_CELERY_RESULT_BACKEND", broker_url),
    include=["app.worker.tasks"],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    task_routes={"astra.discovery.sync": {"queue": "scientific-ingestion"}},
    beat_schedule={
        "astra-discovery-sync-every-six-hours": {
            "task": "astra.discovery.schedule_sync",
            "schedule": crontab(minute=17, hour="*/6"),
            "options": {"queue": "control"},
        }
    },
)
