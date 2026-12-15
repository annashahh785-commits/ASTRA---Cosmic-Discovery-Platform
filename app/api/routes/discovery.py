from fastapi import APIRouter, Query, HTTPException

from app.modules.discovery.service import (
    get_discoveries,
    get_featured_discoveries,
    DiscoveryUnavailableError,
)

router = APIRouter()


@router.get("/discover")
def discover(
    limit: int = Query(default=5, ge=1, le=25),
    page: int = Query(default=1, ge=1, le=10000),
    source: str = Query(default="all", pattern="^(all|NASA|ESA)$"),
    feed: bool = Query(default=False),
    interests: str = Query(default="", max_length=160),
):
    selected_interests = [item.strip() for item in interests.split(",") if item.strip()]
    try:
        if feed:
            return get_discoveries(
                limit=limit,
                source=source,
                page=page,
                interests=selected_interests,
            )
        return get_featured_discoveries(limit=limit, source=source)
    except DiscoveryUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
