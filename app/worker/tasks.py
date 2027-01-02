"""Background tasks for scientific data ingestion.

Tasks are intentionally separate from FastAPI request handling. PostgreSQL is
the durable job ledger; Redis/Celery is the execution transport.
"""

import logging
from datetime import datetime, timezone
from uuid import UUID

from celery import shared_task
from sqlalchemy import select

from app.database.session import get_session_factory
from app.models.platform import BackgroundJob
from app.modules.discovery.service import get_discoveries, DiscoveryUnavailableError
from app.modules.discovery.persistence import persist_discoveries

logger = logging.getLogger(__name__)


def _set_job_state(job_id: UUID, *, status: str, attempts: int | None = None,
                   safe_error_code: str | None = None, finished: bool = False) -> None:
    session = get_session_factory()()
    try:
        job = session.get(BackgroundJob, job_id)
        if job is None:
            return
        job.status = status
        if attempts is not None:
            job.attempts = attempts
        job.last_error_code = safe_error_code
        job.started_at = job.started_at or datetime.now(timezone.utc)
        job.finished_at = datetime.now(timezone.utc) if finished else None
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@shared_task(
    bind=True,
    name="astra.discovery.sync",
    max_retries=4,
    autoretry_for=(),
    acks_late=True,
)
def sync_discovery(self, job_id: str) -> dict:
    """Fetch bounded NASA/ESA batches and persist them with retry semantics."""
    parsed_id = UUID(job_id)
    attempt = int(self.request.retries) + 1
    _set_job_state(parsed_id, status="running", attempts=attempt)

    try:
        lookup = get_session_factory()()
        try:
            job = lookup.get(BackgroundJob, parsed_id)
            source = (job.payload or {}).get("source", "all") if job else "all"
        finally:
            lookup.close()
        items = get_discoveries(limit=25, source=source)
        session = get_session_factory()()
        try:
            persist_discoveries(session, items)
        finally:
            session.close()
        _set_job_state(parsed_id, status="succeeded", attempts=attempt, finished=True)
        return {"job_id": job_id, "records_processed": len(items), "status": "succeeded"}
    except Exception as exc:
        # Keep provider payloads, credentials and raw exception messages out of
        # the durable job ledger and logs.
        error_code = "discovery_unavailable" if isinstance(exc, DiscoveryUnavailableError) else "ingestion_error"
        logger.warning("ASTRA ingestion attempt failed; error_code=%s attempt=%s", error_code, attempt)
        if self.request.retries < self.max_retries:
            _set_job_state(parsed_id, status="queued", attempts=attempt, safe_error_code=error_code)
            raise self.retry(exc=RuntimeError(error_code), countdown=min(60 * (2 ** self.request.retries), 900))
        _set_job_state(parsed_id, status="failed", attempts=attempt, safe_error_code=error_code, finished=True)
        raise


@shared_task(name="astra.discovery.schedule_sync")
def schedule_discovery_sync() -> dict:
    """Create one durable job for the current UTC six-hour scheduling window."""
    from app.worker.enqueue import enqueue_discovery_sync

    job_id = enqueue_discovery_sync(source="all", scheduled=True)
    return {"job_id": str(job_id), "status": "queued"}
