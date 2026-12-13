import hashlib
import logging
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.discovery.models import Discovery, DiscoveryLike
from app.modules.discovery.nasa_client import get_apod_data
from app.modules.discovery.esa_client import get_esa_data
from app.modules.discovery.service import normalize_discovery, normalize_esa_discovery
from app.schemas.discovery import DiscoverySource

logger = logging.getLogger(__name__)


class FeedUnavailableError(Exception):
    """Raised when no source can provide data and the feed has no cache."""


def _stable_id(item: Any) -> str:
    identity = item.source_url or f"{item.source.value}:{item.title}:{item.date or ''}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def refresh_feed(db: Session) -> dict[str, int]:
    """Fetch source data and upsert it; never delete existing discoveries."""
    normalized = []
    failures = 0

    try:
        normalized.extend(normalize_discovery(item) for item in get_apod_data())
    except Exception as exc:  # One provider failing must not block the other.
        failures += 1
        logger.warning("NASA feed refresh failed: %s", exc)

    try:
        normalized.extend(normalize_esa_discovery(item) for item in get_esa_data())
    except Exception as exc:
        failures += 1
        logger.warning("ESA feed refresh failed: %s", exc)

    if failures == 2 and not normalized:
        existing = db.scalar(select(func.count()).select_from(Discovery)) or 0
        if not existing:
            raise FeedUnavailableError("Astronomical discoveries are temporarily unavailable.")

    inserted = 0
    updated = 0
    for item in normalized:
        discovery_id = _stable_id(item)
        record = db.get(Discovery, discovery_id)
        values = {
            "title": item.title,
            "description": item.description,
            "image_url": item.image_url,
            "source": item.source.value,
            "published_date": item.date,
            "source_url": item.source_url,
            "image_credit": item.image_credit,
        }
        if record is None:
            db.add(Discovery(id=discovery_id, **values))
            inserted += 1
        else:
            for key, value in values.items():
                setattr(record, key, value)
            updated += 1

    db.commit()
    return {"fetched": len(normalized), "inserted": inserted, "updated": updated}


def list_feed(
    db: Session,
    *,
    limit: int,
    offset: int,
    source: str,
    client_id: str | None,
) -> dict[str, Any]:
    query = select(Discovery)
    count_query = select(func.count()).select_from(Discovery)
    if source != "all":
        query = query.where(Discovery.source == source)
        count_query = count_query.where(Discovery.source == source)

    total = db.scalar(count_query) or 0
    records = db.scalars(
        query.order_by(Discovery.published_date.desc().nullslast(), Discovery.id)
        .offset(offset).limit(limit)
    ).all()

    items = []
    for record in records:
        likes = db.scalar(
            select(func.count()).select_from(DiscoveryLike)
            .where(DiscoveryLike.discovery_id == record.id)
        ) or 0
        liked = False
        if client_id:
            liked = db.scalar(
                select(DiscoveryLike.id).where(
                    DiscoveryLike.discovery_id == record.id,
                    DiscoveryLike.client_id == client_id,
                ).limit(1)
            ) is not None
        items.append({
            "id": record.id,
            "title": record.title,
            "description": record.description,
            "image_url": record.image_url,
            "source": record.source,
            "date": record.published_date.isoformat() if record.published_date else None,
            "source_url": record.source_url,
            "image_credit": record.image_credit,
            "like_count": likes,
            "liked": liked,
        })

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(items) < total,
    }


def set_like(db: Session, discovery_id: str, client_id: str, liked: bool) -> dict[str, Any]:
    record = db.get(Discovery, discovery_id)
    if record is None:
        raise LookupError("Discovery not found.")

    existing = db.scalar(
        select(DiscoveryLike).where(
            DiscoveryLike.discovery_id == discovery_id,
            DiscoveryLike.client_id == client_id,
        )
    )
    if liked and existing is None:
        db.add(DiscoveryLike(discovery_id=discovery_id, client_id=client_id))
    elif not liked and existing is not None:
        db.delete(existing)
    db.commit()

    count = db.scalar(
        select(func.count()).select_from(DiscoveryLike)
        .where(DiscoveryLike.discovery_id == discovery_id)
    ) or 0
    return {"discovery_id": discovery_id, "liked": liked, "like_count": count}
