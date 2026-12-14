from fastapi import APIRouter, Query, HTTPException

from app.modules.discovery.service import (
    get_discoveries,
    DiscoveryUnavailableError,
)

router = APIRouter()


@router.get("/discover")
def discover(
    limit: int = Query(default=12, ge=1, le=25),
    page: int = Query(default=1, ge=1, le=10000),
    source: str = Query(default="all", pattern="^(all|NASA|ESA)$"),
):
    try:
        return get_discoveries(limit=limit, source=source, page=page)
    except DiscoveryUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
