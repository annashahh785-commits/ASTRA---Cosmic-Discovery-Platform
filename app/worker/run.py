"""Independent PostgreSQL-polling worker for ASTRA background jobs.

No external broker is required. PostgreSQL row locks and expiring worker
leases coordinate concurrent worker processes safely.
"""

import logging
import os
import socket
import time
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import or_, select, update

from app.database.session import get_session_factory
from app.models.platform import BackgroundJob
from app.modules.discovery.service import get_discoveries, DiscoveryUnavailableError
from app.modules.discovery.persistence import persist_discoveries
from app.modules.events.service import EventsUnavailableError, fetch_events, persist_events
from app.worker.enqueue import enqueue_discovery_sync, enqueue_events_sync

logger = logging.getLogger("astra.worker")
MAX_ATTEMPTS = 5


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def verify_database_connection() -> None:
    """Fail startup immediately when the durable job store is unavailable."""
    session = get_session_factory()()
    try:
        session.execute(select(1))
    finally:
        session.close()


def enqueue_due_schedule() -> None:
    """Create at most one Discovery sync job per six-hour UTC window."""
    enqueue_discovery_sync(source="all", scheduled=True)
    enqueue_events_sync(scheduled=True)


def claim_one_job(worker_id: str, lease_seconds: int = 300) -> dict | None:
    """Atomically claim one available job using SKIP LOCKED and a unique lease token."""
    now = _utcnow()
    session = get_session_factory()()
    try:
        # A process that repeatedly crashes must not keep reviving an exhausted
        # job forever. Expired final-attempt leases are terminally recorded.
        session.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.status == "running",
                BackgroundJob.locked_until.is_not(None),
                BackgroundJob.locked_until < now,
                BackgroundJob.attempts >= MAX_ATTEMPTS,
            )
            .values(
                status="failed",
                last_error_code="worker_lease_exhausted",
                locked_by=None,
                locked_until=None,
                finished_at=now,
            )
        )
        # Commit the terminal reaper independently: the later no-job path
        # rolls back its read transaction and must not undo this transition.
        session.commit()
        statement = (
            select(BackgroundJob)
            .where(
                BackgroundJob.available_at <= now,
                BackgroundJob.attempts < MAX_ATTEMPTS,
                or_(
                    BackgroundJob.status == "queued",
                    (BackgroundJob.status == "running")
                    & (BackgroundJob.locked_until.is_not(None))
                    & (BackgroundJob.locked_until < now),
                ),
            )
            .order_by(BackgroundJob.created_at.asc())
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        job = session.scalar(statement)
        if job is None:
            session.rollback()
            return None

        job.status = "running"
        job.attempts = int(job.attempts or 0) + 1
        job.started_at = now
        job.finished_at = None
        # A unique token prevents an old execution from finalizing a job after
        # its lease expired and another process reclaimed it.
        lease_token = f"{worker_id}:{UUID(str(uuid4()))}"
        job.locked_by = lease_token
        job.locked_until = now + timedelta(seconds=lease_seconds)
        session.commit()
        return {
            "id": job.id,
            "attempts": job.attempts,
            "payload": dict(job.payload or {}),
            "job_type": job.job_type,
            "lease_token": lease_token,
        }
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _finish_job(job_id: UUID, worker_id: str, *, status: str,
                error_code: str | None = None, retry_delay: int | None = None) -> None:
    now = _utcnow()
    session = get_session_factory()()
    try:
        job = session.get(BackgroundJob, job_id)
        lease_until = job.locked_until if job is not None else None
        if lease_until is not None and lease_until.tzinfo is None:
            lease_until = lease_until.replace(tzinfo=timezone.utc)
        if (
            job is None
            or job.status != "running"
            or job.locked_by != worker_id
            or lease_until is None
            or lease_until <= now
        ):
            return
        job.status = status
        job.last_error_code = error_code
        job.locked_by = None
        job.locked_until = None
        if status in {"succeeded", "failed"}:
            job.finished_at = now
        else:
            job.finished_at = None
        if retry_delay is not None:
            job.available_at = now + timedelta(seconds=retry_delay)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def process_job(job: dict, worker_id: str) -> None:
    """Dispatch durable jobs through explicit typed handlers."""
    job_id = job["id"]
    attempt = job["attempts"]
    lease_token = job["lease_token"]
    job_type = job.get("job_type", "discovery.sync")
    try:
        if job_type == "discovery.sync":
            source = job["payload"].get("source", "all")
            items = get_discoveries(limit=25, source=source)
            session = get_session_factory()()
            try:
                persist_discoveries(session, items)
            finally:
                session.close()
            record_count = len(items)
        elif job_type == "events.sync":
            items = fetch_events()
            session = get_session_factory()()
            try:
                persist_events(session, items)
            finally:
                session.close()
            record_count = len(items)
        else:
            raise ValueError("unsupported_job_type")

        _finish_job(job_id, lease_token, status="succeeded")
        logger.info("Background job completed id=%s type=%s records=%s", job_id, job_type, record_count)
    except Exception as exc:
        if isinstance(exc, DiscoveryUnavailableError):
            error_code = "discovery_unavailable"
        elif isinstance(exc, EventsUnavailableError):
            error_code = "events_provider_unavailable"
        elif isinstance(exc, ValueError) and str(exc) == "unsupported_job_type":
            error_code = "unsupported_job_type"
        else:
            error_code = "ingestion_error"
        if attempt < MAX_ATTEMPTS and error_code != "unsupported_job_type":
            delay = min(30 * (2 ** (attempt - 1)), 900)
            _finish_job(
                job_id, lease_token, status="queued",
                error_code=error_code, retry_delay=delay,
            )
            logger.warning(
                "Background job scheduled for retry id=%s type=%s attempt=%s code=%s",
                job_id, job_type, attempt, error_code,
            )
        else:
            _finish_job(
                job_id, lease_token, status="failed",
                error_code=error_code,
            )
            logger.exception(
                "Background job exhausted or rejected id=%s type=%s code=%s",
                job_id, job_type, error_code,
            )


def run_worker() -> None:
    worker_id = os.getenv(
        "ASTRA_WORKER_ID",
        f"{socket.gethostname()}-{os.getpid()}",
    )[:120]
    poll_seconds = max(1, int(os.getenv("ASTRA_WORKER_POLL_SECONDS", "3")))
    lease_seconds = max(30, int(os.getenv("ASTRA_WORKER_LEASE_SECONDS", "300")))
    schedule_check_at = 0.0

    # Do not let a broken worker appear healthy to its process supervisor.
    verify_database_connection()
    logger.info("ASTRA PostgreSQL worker started id=%s", worker_id)
    while True:
        try:
            now_monotonic = time.monotonic()
            if now_monotonic >= schedule_check_at:
                enqueue_due_schedule()
                schedule_check_at = now_monotonic + 60

            job = claim_one_job(worker_id, lease_seconds=lease_seconds)
            if job is None:
                time.sleep(poll_seconds)
                continue
            process_job(job, worker_id)
        except KeyboardInterrupt:
            logger.info("ASTRA worker stopping id=%s", worker_id)
            return
        except Exception:
            logger.exception("ASTRA worker loop error")
            time.sleep(poll_seconds)


if __name__ == "__main__":
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    run_worker()
