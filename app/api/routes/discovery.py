from fastapi import APIRouter, HTTPException, Query

from app.modules.discovery.service import (
    DiscoveryUnavailableError,
    get_discoveries,
    get_discovery_page,
)

router = APIRouter()


@router.get("/discover")
def discover(
    limit: int = Query(default=12, ge=1, le=25),
    source: str = Query(default="all", min_length=1, max_length=80),
    category: str = Query(default="all", min_length=1, max_length=40),
    content_type: str = Query(default="all", alias="type", pattern="^(all|news|image|research)$"),
    q: str = Query(default="", max_length=120),
    sort: str = Query(default="newest", pattern="^(newest|oldest)$"),
    offset: int | None = Query(default=None, ge=0, le=10000),
    refresh: bool = Query(default=False),
):
    try:
        # Keep the original list response for existing clients that omit pagination.
        if offset is None and category == "all" and content_type == "all" and not q and sort == "newest" and not refresh:
            return get_discoveries(limit=limit, source=source)
        return get_discovery_page(
            limit=limit, offset=offset or 0, source=source, category=category,
            content_type=content_type, query=q, sort=sort, force_refresh=refresh,
        )
    except DiscoveryUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
