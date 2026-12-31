import logging

from fastapi import APIRouter, Query, HTTPException

from app.modules.discovery.service import (
    get_discoveries,
    DiscoveryUnavailableError,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/discover")
def discover(
    limit: int = Query(default=5, ge=1, le=25),
    source: str = Query(default="all", pattern="^(all|NASA|ESA)$"),
):
    try:
        return get_discoveries(limit, source)
    except DiscoveryUnavailableError as exc:
        logger.error(
            "ASTRA discovery feed unavailable; error_type=%s",
            type(exc.__cause__ or exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Astronomical discoveries are temporarily unavailable.",
        ) from exc
