import hashlib
import logging
from typing import Any, Callable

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


def _normalise_batch(
    source_name: str,
    fetcher: Callable[[], list[dict]],
    normalizer: Callable[[dict], Any],
) -> tuple[list[Any], bool]:
    """Normalise records independently so one malformed item cannot drop a batch."""
    try:
        raw_items = fetcher()
        if not isinstance(raw_items, list):
            raise ValueError("Provider response must be a list.")
    except Exception as exc:
        logger.warning("%s feed refresh failed: %s", source_name, exc)
        return [], True

    normalized = []
    for index, raw in enumerate(raw_items):
        try:
            normalized.append(normalizer(raw))
        except Exception as exc:
            logger.warning("%s item %s was skipped: %s", source_name, index, exc)
    return normalized, False


def refresh_feed(db: Session) -> dict[str, int]:
    """Fetch providers independently and upsert a deduplicated batch."""
    nasa_items, nasa_failed = _normalise_batch("NASA", get_apod_data, normalize_discovery)
    esa_items, esa_failed = _normalise_batch("ESA/Hubble", get_esa_data, normalize_esa_discovery)
    by_id = {_stable_id(item): item for item in [*nasa_items, *esa_items]}
    normalized = list(by_id.values())

    if nasa_failed and esa_failed and not normalized:
        existing = db.scalar(select(func.count()).select_from(Discovery)) or 0
        if not existing:
            raise FeedUnavailableError(
                "Astronomical discoveries are temporarily unavailable."
            )

    inserted = 0
    updated = 0
    try:
        for discovery_id, item in by_id.items():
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
    except Exception:
        db.rollback()
        raise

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

    record_ids = [record.id for record in records]
    like_counts: dict[str, int] = {}
    liked_ids: set[str] = set()
    if record_ids:
        count_rows = db.execute(
            select(DiscoveryLike.discovery_id, func.count(DiscoveryLike.id))
            .where(DiscoveryLike.discovery_id.in_(record_ids))
            .group_by(DiscoveryLike.discovery_id)
        ).all()
        like_counts = {discovery_id: count for discovery_id, count in count_rows}
        if client_id:
            liked_ids = set(db.scalars(
                select(DiscoveryLike.discovery_id).where(
                    DiscoveryLike.discovery_id.in_(record_ids),
                    DiscoveryLike.client_id == client_id,
                )
            ).all())

    items = [{
        "id": record.id,
        "title": record.title,
        "description": record.description,
        "image_url": record.image_url,
        "source": record.source,
        "date": record.published_date.isoformat() if record.published_date else None,
        "source_url": record.source_url,
        "image_credit": record.image_credit,
        "like_count": like_counts.get(record.id, 0),
        "liked": record.id in liked_ids,
    } for record in records]

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(items) < total,
    }


def set_like(db: Session, discovery_id: str, client_id: str, liked: bool) -> dict[str, Any]:
    """Idempotently set one anonymous browser's like state."""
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
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    count = db.scalar(
        select(func.count()).select_from(DiscoveryLike)
        .where(DiscoveryLike.discovery_id == discovery_id)
    ) or 0
    return {"discovery_id": discovery_id, "liked": liked, "like_count": count}
