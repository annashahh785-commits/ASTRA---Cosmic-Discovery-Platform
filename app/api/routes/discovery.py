import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_optional_storage_db
from app.modules.discovery.service import get_discoveries, DiscoveryUnavailableError

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/discover")
def discover(
    limit: int = Query(default=5, ge=1, le=25),
    source: str = Query(default="all", pattern="^(all|NASA|ESA)$"),
    db: Session | None = Depends(get_optional_storage_db),
):
    # Once a durable catalogue exists, serve it immediately. Slow provider
    # synchronization is delegated to the independent worker runtime.
    if db is not None:
        try:
            from app.modules.discovery.persistence import load_cached_discoveries
            cached = load_cached_discoveries(db, limit, source)
            if cached:
                from app.models.platform import ContentSource
                source_keys = ["nasa", "esa-hubble"] if source == "all" else (
                    ["nasa"] if source == "NASA" else ["esa-hubble"]
                )
                rows = db.scalars(
                    select(ContentSource).where(ContentSource.source_key.in_(source_keys))
                ).all()
                cutoff = datetime.now(timezone.utc) - timedelta(hours=6)
                active_rows = [row for row in rows if row.status == "active"]
                expected_sources = set(source_keys)
                available_sources = {row.source_key for row in active_rows}
                is_stale = (
                    available_sources != expected_sources
                    or any(row.last_synced_at is None or row.last_synced_at < cutoff for row in active_rows)
                )
                if is_stale:
                    try:
                        from app.worker.enqueue import enqueue_discovery_sync
                        enqueue_discovery_sync(source=source, scheduled=True)
                    except Exception as queue_exc:
                        logger.error(
                            "Discovery refresh could not be queued; error_type=%s",
                            type(queue_exc).__name__,
                        )
                return cached
        except Exception as db_exc:
            logger.error("Cached Discovery read unavailable; error_type=%s", type(db_exc).__name__)

    # First boot / empty catalogue fallback: preserve the existing public feed
    # behavior. Subsequent refreshes are handled asynchronously by the worker.
    try:
        batch = get_discoveries(limit=25, source=source)
    except DiscoveryUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if db is not None:
        try:
            from app.modules.discovery.persistence import persist_discoveries
            persist_discoveries(db, batch)
        except Exception as exc:
            logger.error("Discovery persistence unavailable; error_type=%s", type(exc).__name__)

    return batch[:limit]
