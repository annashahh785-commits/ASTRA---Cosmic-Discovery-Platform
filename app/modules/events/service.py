"""Astronomy-event ingestion, normalization and persistence.

The API and worker share these functions so upstream parsing and database
writes have one implementation and one transaction boundary.
"""
import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.platform import AstronomyEvent, DataSyncRun

EVENTS_ICS_URL = "https://astrovents.com/api/v1/calendar.ics?filter=featured&lang=en"
FALLBACK_EVENT_URL = "https://astrovents.com/en/calendar?filter=featured&when=upcoming"


class EventsUnavailableError(RuntimeError):
    """Raised when the astronomy calendar provider cannot be reached."""


def _parse_start(value: str) -> datetime | None:
    formats = (
        ("%Y%m%dT%H%M%SZ", True),
        ("%Y%m%dT%H%M%S", True),
        ("%Y%m%d", False),
    )
    for pattern, has_time in formats:
        if re.fullmatch(pattern.replace("%Y", r"\d{4}").replace("%m", r"\d{2}").replace("%d", r"\d{2}").replace("T", "T").replace("%H", r"\d{2}").replace("%M", r"\d{2}").replace("%S", r"\d{2}").replace("Z", "Z"), value):
            try:
                parsed = datetime.strptime(value, pattern)
                if pattern.endswith("Z"):
                    return parsed.replace(tzinfo=timezone.utc)
                return parsed.replace(tzinfo=timezone.utc)
            except ValueError:
                return None
    return None


def parse_ics_calendar(payload: str, *, now: datetime | None = None) -> list[dict]:
    """Parse supported VEVENT fields and reject unsafe external event URLs."""
    now = now or datetime.now(timezone.utc)
    unfolded = payload.replace("\r\n ", "").replace("\n ", "")
    blocks: list[list[str]] = []
    current: list[str] | None = None
    for line in unfolded.splitlines():
        marker = line.strip()
        if marker == "BEGIN:VEVENT":
            current = []
        elif marker == "END:VEVENT":
            if current:
                blocks.append(current)
            current = None
        elif current is not None:
            current.append(line)

    events = []
    for block in blocks:
        fields = {}
        for line in block:
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.split(";", 1)[0].upper()] = value.strip()
        start_value = fields.get("DTSTART", "")
        starts = _parse_start(start_value)
        if starts is None or starts.date() < now.date():
            continue
        summary = fields.get("SUMMARY", "Astronomical event")[:300]
        description = fields.get("DESCRIPTION", "")
        description = description.replace("\\n", " ").replace("\\,", ",").replace("\\;", ";")
        description = re.sub(r"<[^>]+>", "", description).strip()
        candidate = fields.get("URL", FALLBACK_EVENT_URL)
        parsed = urlsplit(candidate)
        safe_url = candidate if (
            parsed.scheme == "https" and parsed.hostname
            and (parsed.hostname == "astrovents.com" or parsed.hostname.endswith(".astrovents.com"))
        ) else FALLBACK_EVENT_URL
        categories = fields.get("CATEGORIES", "").replace("\\,", ",")
        display_date = starts.strftime("%d %B %Y")
        if "T" in start_value:
            display_date += " · " + starts.strftime("%H:%M UTC")
        events.append({
            "name": summary,
            "date": display_date,
            "starts_at": starts.isoformat(),
            "type": (categories.split(",", 1)[0] if categories else "Sky event")[:100],
            "description": description or "Open the event guide for observing details and location-specific visibility.",
            "url": safe_url,
        })
    return sorted(events, key=lambda item: item["starts_at"])


def fetch_events() -> list[dict]:
    try:
        response = requests.get(
            EVENTS_ICS_URL,
            headers={"User-Agent": "ASTRA-Cosmic-Discovery/1.0", "Accept": "text/calendar"},
            timeout=12,
        )
        response.raise_for_status()
        return parse_ics_calendar(response.text)
    except requests.RequestException as exc:
        raise EventsUnavailableError("Astronomy calendar provider unavailable") from exc


def persist_events(db: Session, items: list[dict]) -> None:
    """Persist one normalized event batch and its sync result atomically."""
    run = DataSyncRun(source_key="astrovents", status="running")
    db.add(run)
    try:
        db.flush()
        for item in items:
            external_id = hashlib.sha256(
                f'{item["url"]}|{item["starts_at"]}|{item["name"]}'.encode("utf-8")
            ).hexdigest()
            record = db.scalar(select(AstronomyEvent).where(
                AstronomyEvent.source_key == "astrovents",
                AstronomyEvent.external_id == external_id,
            ))
            values = {
                "name": item["name"][:300],
                "description": item["description"],
                "event_type": item["type"][:100],
                "starts_at": datetime.fromisoformat(item["starts_at"]),
                "source_url": item["url"],
                "metadata_json": {"display_date": item["date"]},
            }
            if record is None:
                db.add(AstronomyEvent(
                    source_key="astrovents", external_id=external_id, **values
                ))
                run.records_created += 1
            else:
                for key, value in values.items():
                    setattr(record, key, value)
                run.records_updated += 1
            run.records_seen += 1
        run.status = "succeeded"
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
    except Exception:
        db.rollback()
        raise


def load_cached_events(db: Session, *, limit: int = 100) -> list[dict]:
    now = datetime.now(timezone.utc)
    rows = db.scalars(
        select(AstronomyEvent)
        .where(AstronomyEvent.source_key == "astrovents", AstronomyEvent.starts_at >= now)
        .order_by(AstronomyEvent.starts_at.asc())
        .limit(limit)
    ).all()
    return [{
        "name": row.name,
        "date": (row.metadata_json or {}).get("display_date", row.starts_at.strftime("%d %B %Y")),
        "starts_at": row.starts_at.isoformat(),
        "type": row.event_type or "Sky event",
        "description": row.description or "",
        "url": row.source_url or FALLBACK_EVENT_URL,
    } for row in rows]
