import logging

from fastapi import APIRouter, Depends, HTTPException, Query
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
    try:
        # Fetch a bounded batch once; persist it before applying the display limit.
        batch = get_discoveries(limit=25, source=source)
    except DiscoveryUnavailableError as exc:
        if db is not None:
            try:
                from app.modules.discovery.persistence import load_cached_discoveries
                cached = load_cached_discoveries(db, limit, source)
                if cached:
                    return cached
            except Exception as db_exc:
                logger.error("Cached Discovery read unavailable; error_type=%s", type(db_exc).__name__)
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if db is not None:
        try:
            from app.modules.discovery.persistence import persist_discoveries
            persist_discoveries(db, batch)
        except Exception as exc:
            # The public feed remains available during a database outage. The
            # persistence failure is logged by type only, never with credentials
            # or provider payloads.
            logger.error("Discovery persistence unavailable; error_type=%s", type(exc).__name__)

    return batch[:limit]
