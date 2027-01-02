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
        dedupe_key = f"discovery:{source}:{window[:11]}"

    session = get_session_factory()()
    try:
        if dedupe_key:
            existing = session.scalar(
                select(BackgroundJob).where(BackgroundJob.dedupe_key == dedupe_key)
            )
            if existing:
                return existing.id

        job_id = uuid4()
        job = BackgroundJob(
            id=job_id,
            job_type="discovery.sync",
            status="queued",
            payload={"source": source, "scheduled": scheduled},
            dedupe_key=dedupe_key,
        )
        session.add(job)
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
        # Preserve the ledger row for operator reconciliation and surface the
        # failure to the invoking scheduler/CLI.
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
