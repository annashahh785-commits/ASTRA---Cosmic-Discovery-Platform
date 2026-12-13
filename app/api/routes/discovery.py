from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.modules.discovery.feed_service import (
    FeedUnavailableError, list_feed, refresh_feed, set_like
)
from app.modules.discovery.service import DiscoveryUnavailableError, get_discoveries

router = APIRouter()


class LikeRequest(BaseModel):
    client_id: str = Field(min_length=8, max_length=64)


@router.get("/discover")
def discover(
    limit: int = Query(default=5, ge=1, le=25),
    source: str = Query(default="all", pattern="^(all|NASA|ESA)$")
):
    # Backwards-compatible endpoint retained for existing clients and tests.
    try:
        return get_discoveries(limit, source)
    except DiscoveryUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/discover/feed")
def discovery_feed(
    limit: int = Query(default=12, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    source: str = Query(default="all", pattern="^(all|NASA|ESA)$"),
    client_id: str | None = Query(default=None, min_length=8, max_length=64),
    db: Session = Depends(get_db),
):
    page = list_feed(db, limit=limit, offset=offset, source=source, client_id=client_id)
    if page["total"] == 0:
        try:
            refresh_feed(db)
        except FeedUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        page = list_feed(db, limit=limit, offset=offset, source=source, client_id=client_id)
    return page


@router.post("/discover/refresh")
def refresh_discoveries(db: Session = Depends(get_db)):
    try:
        result = refresh_feed(db)
    except FeedUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"message": "Discovery feed refreshed.", **result}


@router.put("/discover/{discovery_id}/like")
def like_discovery(
    discovery_id: str,
    request: LikeRequest,
    db: Session = Depends(get_db),
):
    try:
        return set_like(db, discovery_id, request.client_id, True)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/discover/{discovery_id}/like")
def unlike_discovery(
    discovery_id: str,
    request: LikeRequest,
    db: Session = Depends(get_db),
):
    try:
        return set_like(db, discovery_id, request.client_id, False)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
