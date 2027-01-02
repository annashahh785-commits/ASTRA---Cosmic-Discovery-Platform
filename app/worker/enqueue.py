"""PostgreSQL-backed durable job creation for ASTRA background work."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database.session import get_session_factory
from app.models.platform import BackgroundJob


def enqueue_background_job(*, job_type: str, payload: dict | None = None, dedupe_key: str | None = None) -> UUID:
    """Persist a typed durable job; uniqueness arbitrates concurrent enqueuers."""
    if not job_type or len(job_type) > 100:
        raise ValueError("job_type must contain 1 to 100 characters")
    session = get_session_factory()()
    try:
        if dedupe_key:
            existing = session.scalar(
                select(BackgroundJob).where(BackgroundJob.dedupe_key == dedupe_key)
            )
            if existing:
                return existing.id
        job_id = uuid4()
        session.add(BackgroundJob(
            id=job_id,
            job_type=job_type,
            status="queued",
            payload=payload or {},
            dedupe_key=dedupe_key,
            available_at=datetime.now(timezone.utc),
        ))
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            if dedupe_key:
                existing = session.scalar(
                    select(BackgroundJob).where(BackgroundJob.dedupe_key == dedupe_key)
                )
                if existing:
                    return existing.id
            raise
        return job_id
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def enqueue_discovery_sync(*, source: str = "all", scheduled: bool = False) -> UUID:
    """Queue NASA/ESA ingestion with six-hour scheduled deduplication."""
    if source not in {"all", "NASA", "ESA"}:
        raise ValueError("source must be all, NASA or ESA")
    dedupe_key = None
    if scheduled:
        now = datetime.now(timezone.utc)
        bucket_hour = (now.hour // 6) * 6
        dedupe_key = f"discovery:{source}:{now:%Y-%m-%d}T{bucket_hour:02d}Z"
    return enqueue_background_job(
        job_type="discovery.sync",
        payload={"source": source, "scheduled": scheduled},
        dedupe_key=dedupe_key,
    )


def enqueue_events_sync(*, scheduled: bool = False) -> UUID:
    """Queue Astrovents calendar ingestion with a six-hour dedupe window."""
    dedupe_key = None
    if scheduled:
        now = datetime.now(timezone.utc)
        bucket_hour = (now.hour // 6) * 6
        dedupe_key = f"events:astrovents:{now:%Y-%m-%d}T{bucket_hour:02d}Z"
    return enqueue_background_job(
        job_type="events.sync",
        payload={"source": "astrovents"},
        dedupe_key=dedupe_key,
    )


if __name__ == "__main__":
    print(enqueue_discovery_sync())
