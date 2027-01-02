"""PostgreSQL-backed durable job creation for ASTRA background work."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database.session import get_session_factory
from app.models.platform import BackgroundJob


def enqueue_discovery_sync(*, source: str = "all", scheduled: bool = False) -> UUID:
    """Persist a job; the independent worker claims it directly from PostgreSQL."""
    if source not in {"all", "NASA", "ESA"}:
        raise ValueError("source must be all, NASA or ESA")

    now = datetime.now(timezone.utc)
    # A stable six-hour UTC bucket prevents multiple API requests and worker
    # scheduler ticks from creating duplicate scheduled work.
    dedupe_key = None
    if scheduled:
        bucket_hour = (now.hour // 6) * 6
        dedupe_key = f"discovery:{source}:{now:%Y-%m-%d}T{bucket_hour:02d}Z"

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
            job_type="discovery.sync",
            status="queued",
            payload={"source": source, "scheduled": scheduled},
            dedupe_key=dedupe_key,
            available_at=now,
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


if __name__ == "__main__":
    print(enqueue_discovery_sync())
