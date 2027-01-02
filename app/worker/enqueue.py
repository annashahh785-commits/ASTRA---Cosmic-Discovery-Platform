"""Durable job creation and Celery dispatch for ASTRA ingestion."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select

from app.database.session import get_session_factory
from app.models.platform import BackgroundJob


def enqueue_discovery_sync(*, source: str = "all", scheduled: bool = False) -> UUID:
    """Persist a job before dispatching it to Redis/Celery.

    A failed broker dispatch leaves a visible queued ledger row for operations
    staff to reconcile; it never silently reports a successful enqueue.
    """
    if source not in {"all", "NASA", "ESA"}:
        raise ValueError("source must be all, NASA or ESA")

    now = datetime.now(timezone.utc)
    dedupe_key = None
    if scheduled:
        window = now.strftime("%Y-%m-%dT%H")
        dedupe_key = f"discovery:{source}:{window}"

    session = get_session_factory()()
    try:
        existing = None
        if dedupe_key:
            existing = session.scalar(
                select(BackgroundJob).where(BackgroundJob.dedupe_key == dedupe_key)
            )
        if existing:
            job_id = existing.id
            # Do not publish duplicate messages while a queued job is already
            # dispatched. Retry dispatch only when a previous broker failure
            # was recorded in the durable ledger.
            if existing.status != "queued" or existing.last_error_code != "broker_dispatch_failed":
                return job_id
            existing.last_error_code = None
            session.commit()
        else:
            job_id = uuid4()
            session.add(BackgroundJob(
                id=job_id,
                job_type="discovery.sync",
                status="queued",
                payload={"source": source, "scheduled": scheduled},
                dedupe_key=dedupe_key,
            ))
            session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    # Dispatch only after the durable ledger transaction commits.
    from app.worker.celery_app import celery_app
    try:
        celery_app.send_task("astra.discovery.sync", args=[str(job_id)], queue="scientific-ingestion")
    except Exception:
        session = get_session_factory()()
        try:
            failed = session.get(BackgroundJob, job_id)
            if failed:
                failed.last_error_code = "broker_dispatch_failed"
                session.commit()
        finally:
            session.close()
        raise
    return job_id


if __name__ == "__main__":
    print(enqueue_discovery_sync())
