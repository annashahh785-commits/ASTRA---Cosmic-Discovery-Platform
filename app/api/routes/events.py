"""Astronomy calendar API backed by the shared ingestion service."""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_optional_storage_db
from app.models.platform import DataSyncRun
from app.modules.events.service import EventsUnavailableError, fetch_events, load_cached_events, persist_events

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/events")
def upcoming_events(
    refresh: bool = False,
    db: Session | None = Depends(get_optional_storage_db),
):
    now = datetime.now(timezone.utc)
    if db is not None:
        try:
            cached = load_cached_events(db)
            latest = db.scalar(
                select(DataSyncRun.started_at)
                .where(DataSyncRun.source_key == "astrovents", DataSyncRun.status == "succeeded")
                .order_by(DataSyncRun.started_at.desc())
                .limit(1)
            )
            if latest is not None and latest.tzinfo is None:
                latest = latest.replace(tzinfo=timezone.utc)
            stale = latest is None or latest < now - timedelta(hours=6)
            if cached and not refresh:
                if stale:
                    try:
                        from app.worker.enqueue import enqueue_events_sync
                        enqueue_events_sync(scheduled=True)
                    except Exception as exc:
                        logger.warning("Could not queue astronomy event refresh; error_type=%s", type(exc).__name__)
                return {"events": cached, "updated_at": now.isoformat(), "source": "Astrovents", "stale": stale}
        except Exception as exc:
            logger.error("Cached astronomy events unavailable; error_type=%s", type(exc).__name__)

    try:
        items = fetch_events()
        if db is not None:
            persist_events(db, items)
        return {"events": items, "updated_at": now.isoformat(), "source": "Astrovents"}
    except EventsUnavailableError as exc:
        if db is not None:
            try:
                cached = load_cached_events(db)
                if cached:
                    return {"events": cached, "updated_at": now.isoformat(), "source": "Astrovents", "stale": True}
            except Exception as db_exc:
                logger.error("Cached astronomy event fallback failed; error_type=%s", type(db_exc).__name__)
        raise HTTPException(status_code=502, detail="The live astronomy calendar is temporarily unavailable.") from exc
