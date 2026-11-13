from fastapi import APIRouter, Query, HTTPException

from app.modules.discovery.service import (
    get_discoveries,
    DiscoveryUnavailableError
)

router = APIRouter()


@router.get("/discover")
def discover(
    limit: int = Query(default=5, ge=1, le=25),
    source: str = Query(default="all", pattern="^(all|NASA|ESA)$")
):
    try:
        return get_discoveries(limit, source)

    except DiscoveryUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc)
        ) from exc