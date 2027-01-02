"""Transactional persistence for normalized public Discovery feed records."""
import hashlib
import logging
from datetime import datetime, time, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.platform import ContentItem, ContentSource, DataSyncRun
from app.schemas.discovery import DiscoverySchema

logger = logging.getLogger(__name__)


def _external_id(item: DiscoverySchema) -> str:
    identity = item.source_url or f"{item.title}|{item.date.isoformat() if item.date else ''}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def persist_discoveries(db: Session, items: list[DiscoverySchema]) -> None:
    """Upsert a provider batch atomically; failures roll back the whole batch."""
    sources = {"NASA": ("nasa", "NASA"), "ESA": ("esa-hubble", "ESA/Hubble")}
    run_by_source: dict[str, DataSyncRun] = {}
    try:
        for key, (source_key, display_name) in sources.items():
            if not any(item.source.value == key for item in items):
                continue
            source = db.scalar(select(ContentSource).where(ContentSource.source_key == source_key))
            if source is None:
                source = ContentSource(source_key=source_key, display_name=display_name, status="active")
                db.add(source)
                db.flush()
            run = DataSyncRun(source_key=source_key, status="running")
            db.add(run)
            db.flush()
            run_by_source[key] = run

        source_rows = {
            row.source_key: row
            for row in db.scalars(select(ContentSource).where(
                ContentSource.source_key.in_([sources[key][0] for key in run_by_source])
            )).all()
        }
        for item in items:
            source_key = sources[item.source.value][0]
            source = source_rows[source_key]
            external_id = _external_id(item)
            record = db.scalar(select(ContentItem).where(
                ContentItem.source_id == source.id,
                ContentItem.external_id == external_id,
            ))
            published_at = datetime.combine(item.date, time.min, tzinfo=timezone.utc) if item.date else None
            metadata = {"description": item.description, "image_credit": item.image_credit}
            if record is None:
                db.add(ContentItem(
                    source_id=source.id,
                    external_id=external_id,
                    canonical_url=item.source_url or f"urn:astra:discovery:{item.source.value.lower()}:{external_id}",
                    title=item.title,
                    summary=item.description,
                    category="astronomy",
                    image_url=item.image_url,
                    media_type="image" if item.image_url else "article",
                    published_at=published_at,
                    content_status="published",
                    metadata_json=metadata,
                ))
                run_by_source[item.source.value].records_created += 1
            else:
                record.title = item.title
                record.summary = item.description
                record.image_url = item.image_url
                record.published_at = published_at
                record.metadata_json = metadata
                run_by_source[item.source.value].records_updated += 1
            run_by_source[item.source.value].records_seen += 1

        now = datetime.now(timezone.utc)
        for source_key, run in run_by_source.items():
            run.status = "succeeded"
            run.finished_at = now
            source_rows[sources[source_key][0]].last_synced_at = now
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error("Discovery persistence failed; error_type=%s", type(exc).__name__)
        raise


def load_cached_discoveries(db: Session, limit: int, source_filter: str = "all") -> list[DiscoverySchema]:
    """Read recent provider records when upstream feeds are temporarily unavailable."""
    query = (
        select(ContentItem, ContentSource)
        .join(ContentSource, ContentItem.source_id == ContentSource.id)
        .where(ContentItem.content_status == "published")
    )
    if source_filter in {"NASA", "ESA"}:
        key = "nasa" if source_filter == "NASA" else "esa-hubble"
        query = query.where(ContentSource.source_key == key)
    rows = db.execute(
        query.order_by(ContentItem.published_at.desc().nullslast(), ContentItem.first_seen_at.desc())
        .limit(limit)
    ).all()
    results = []
    for item, source in rows:
        source_name = "NASA" if source.source_key == "nasa" else "ESA"
        metadata = item.metadata_json or {}
        results.append(DiscoverySchema(
            title=item.title,
            description=item.summary or metadata.get("description", ""),
            image_url=item.image_url,
            source=source_name,
            date=item.published_at.date() if item.published_at else None,
            source_url=item.canonical_url if item.canonical_url.startswith("https://") else None,
            image_credit=metadata.get("image_credit"),
        ))
    return results
