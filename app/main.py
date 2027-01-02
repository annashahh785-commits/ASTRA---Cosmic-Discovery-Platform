import hashlib
import logging
import os
import re
import time
from urllib.parse import urlsplit
from datetime import datetime, timezone
from pathlib import Path

import requests
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.deployment import assert_backend_host_supported

# This backend is intentionally unsupported on Vercel/serverless runtimes.
# Run the API on an approved external ASGI service instead.
assert_backend_host_supported()

from app.api.routes.chat import router as chat_router
from app.api.routes.discovery import router as discovery_router
from app.api.routes.auth import router as auth_router
from app.api.routes.account_data import router as account_data_router
from app.auth.dependencies import allowed_origins, get_current_user
from app.security import RequestSizeLimitMiddleware, SecurityHeadersMiddleware
from app.database.session import get_optional_storage_db
from app.models.platform import AstronomyEvent, DataSyncRun

logger = logging.getLogger(__name__)


app = FastAPI(title="ASTRA - Cosmic Mystery Lab")

@app.exception_handler(RequestValidationError)
async def safe_validation_error_handler(request, exc):
    """Never echo submitted field values (especially passwords) in 422 responses."""
    safe_errors = [
        {
            "loc": list(error.get("loc", ())),
            "msg": error.get("msg", "Invalid request value."),
            "type": error.get("type", "value_error"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": safe_errors})



# Allow local development and explicitly configured production frontend origins.
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(allowed_origins()),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)

app.include_router(discovery_router)
app.include_router(chat_router)
app.include_router(auth_router)
app.include_router(account_data_router)


app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)


@app.get("/health")
def health():
    return {"status": "ok", "service": "ASTRA"}


FRONTEND_DIR = (
    Path(__file__).resolve().parents[1]
    / "frontend-claude"
    / "ASTRA_NASA_frontend"
)

def _protected_frontend_page(request: Request, filename: str, destination: str, db: Session | None):
    """Serve website entry pages only to a verified account session."""
    if db is None:
        return HTMLResponse(
            "<!doctype html><html><head><meta charset='utf-8'><title>ASTRA unavailable</title></head>"
            "<body><main><h1>ASTRA account service unavailable</h1>"
            "<p>Account storage is not configured or is temporarily unavailable. Please try again later.</p>"
            "<a href='/account.html'>Open account access</a></main></body></html>",
            status_code=503,
            headers={"Cache-Control": "no-store"},
        )
    try:
        get_current_user(request, db)
    except HTTPException as exc:
        if exc.status_code == 401:
            return RedirectResponse(
                url=f"/account.html?next={destination}",
                status_code=303,
                headers={"Cache-Control": "no-store"},
            )
        raise
    except SQLAlchemyError as exc:
        logger.error("ASTRA website session lookup failed; error_type=%s", type(exc).__name__)
        return HTMLResponse(
            "<!doctype html><html><head><meta charset='utf-8'><title>ASTRA unavailable</title></head>"
            "<body><main><h1>ASTRA account service temporarily unavailable</h1>"
            "<p>ASTRA could not verify your account session. Please try again later.</p>"
            "<a href='/account.html'>Open account access</a></main></body></html>",
            status_code=503,
            headers={"Cache-Control": "no-store"},
        )
    return FileResponse(FRONTEND_DIR / filename, headers={"Cache-Control": "no-store"})


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def protected_home(request: Request, db: Session | None = Depends(get_optional_storage_db)):
    return _protected_frontend_page(request, "index.html", "index.html", db)


@app.get("/game.html", include_in_schema=False)
def protected_cosmic_rush(request: Request, db: Session | None = Depends(get_optional_storage_db)):
    return _protected_frontend_page(request, "game.html", "game.html", db)


# Live astronomy calendar feed. The upstream ICS calendar is refreshed regularly;
# this endpoint caches successful responses briefly to avoid repeated requests.
_events_cache = {"expires": 0, "items": []}
_EVENTS_ICS_URL = "https://astrovents.com/api/v1/calendar.ics?filter=featured&lang=en"


@app.get("/events")
def upcoming_events(
    refresh: bool = False,
    db: Session | None = Depends(get_optional_storage_db),
):
    now = datetime.now(timezone.utc)
    if not refresh and _events_cache["expires"] > time.monotonic():
        return {
            "events": _events_cache["items"],
            "updated_at": now.isoformat(),
            "source": "Astrovents",
        }

    try:
        response = requests.get(
            _EVENTS_ICS_URL,
            headers={
                "User-Agent": "ASTRA-Cosmic-Discovery/1.0",
                "Accept": "text/calendar",
            },
            timeout=12,
        )
        response.raise_for_status()
        raw_lines = response.text.replace("\r\n ", "").replace("\n ", "").splitlines()
        blocks = []
        current = []

        for line in raw_lines:
            if line.strip() == "BEGIN:VEVENT":
                current = []
            elif line.strip() == "END:VEVENT":
                if current:
                    blocks.append(current)
                current = []
            elif current:
                current.append(line)

        items = []
        for block in blocks:
            fields = {}
            for line in block:
                if ":" not in line:
                    continue
                key, value = line.split(":", 1)
                fields[key.split(";", 1)[0].upper()] = value.strip()

            start_value = fields.get("DTSTART", "")
            try:
                if re.fullmatch(r"\d{8}T\d{6}Z", start_value):
                    starts = datetime.strptime(
                        start_value, "%Y%m%dT%H%M%SZ"
                    ).replace(tzinfo=timezone.utc)
                elif re.fullmatch(r"\d{8}T\d{6}", start_value):
                    starts = datetime.strptime(
                        start_value, "%Y%m%dT%H%M%S"
                    ).replace(tzinfo=timezone.utc)
                elif re.fullmatch(r"\d{8}", start_value):
                    starts = datetime.strptime(
                        start_value, "%Y%m%d"
                    ).replace(tzinfo=timezone.utc)
                else:
                    continue
            except ValueError:
                continue

            if starts.date() < now.date():
                continue

            summary = fields.get("SUMMARY", "Astronomical event")
            description = fields.get("DESCRIPTION", "")
            description = description.replace("\\n", " ")
            description = description.replace("\\,", ",").replace("\\;", ";")
            description = re.sub(r"<[^>]+>", "", description).strip()
            candidate_url = fields.get(
                "URL",
                "https://astrovents.com/en/calendar?filter=featured&when=upcoming",
            )
            parsed_url = urlsplit(candidate_url)
            event_url = (
                candidate_url
                if parsed_url.scheme == "https"
                and parsed_url.hostname
                and (parsed_url.hostname == "astrovents.com" or parsed_url.hostname.endswith(".astrovents.com"))
                else "https://astrovents.com/en/calendar?filter=featured&when=upcoming"
            )
            categories = fields.get("CATEGORIES", "").replace("\\,", ",")
            event_type = categories.split(",", 1)[0] if categories else "Sky event"
            display_date = starts.strftime("%d %B %Y")
            if "T" in start_value:
                display_date += " · " + starts.strftime("%H:%M UTC")

            items.append(
                {
                    "name": summary,
                    "date": display_date,
                    "starts_at": starts.isoformat(),
                    "type": event_type,
                    "description": description
                    or "Open the event guide for observing details and location-specific visibility.",
                    "url": event_url,
                }
            )

        items.sort(key=lambda item: item["starts_at"])
        if db is not None:
            try:
                run = DataSyncRun(source_key="astrovents", status="running")
                db.add(run)
                db.flush()
                for item in items:
                    external_id = hashlib.sha256(
                        f'{item["url"]}|{item["starts_at"]}|{item["name"]}'.encode("utf-8")
                    ).hexdigest()
                    record = db.scalar(select(AstronomyEvent).where(
                        AstronomyEvent.source_key == "astrovents",
                        AstronomyEvent.external_id == external_id,
                    ))
                    starts_at = datetime.fromisoformat(item["starts_at"])
                    if record is None:
                        db.add(AstronomyEvent(
                            source_key="astrovents",
                            external_id=external_id,
                            name=item["name"][:300],
                            description=item["description"],
                            event_type=item["type"][:100],
                            starts_at=starts_at,
                            source_url=item["url"],
                            metadata_json={"display_date": item["date"]},
                        ))
                        run.records_created += 1
                    else:
                        record.name = item["name"][:300]
                        record.description = item["description"]
                        record.event_type = item["type"][:100]
                        record.starts_at = starts_at
                        record.source_url = item["url"]
                        record.metadata_json = {"display_date": item["date"]}
                        run.records_updated += 1
                    run.records_seen += 1
                run.status = "succeeded"
                run.finished_at = datetime.now(timezone.utc)
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.error("Astronomy event persistence failed; error_type=%s", type(exc).__name__)
        _events_cache["items"] = items
        _events_cache["expires"] = time.monotonic() + 21600
        return {
            "events": items,
            "updated_at": now.isoformat(),
            "source": "Astrovents",
        }
    except requests.RequestException as exc:
        if _events_cache["items"]:
            return {
                "events": _events_cache["items"],
                "updated_at": now.isoformat(),
                "source": "Astrovents",
                "stale": True,
            }
        if db is not None:
            try:
                cached_rows = db.scalars(
                    select(AstronomyEvent)
                    .where(AstronomyEvent.source_key == "astrovents", AstronomyEvent.starts_at >= now)
                    .order_by(AstronomyEvent.starts_at.asc())
                    .limit(100)
                ).all()
                if cached_rows:
                    return {
                        "events": [{
                            "name": row.name,
                            "date": (row.metadata_json or {}).get("display_date", row.starts_at.strftime("%d %B %Y")),
                            "starts_at": row.starts_at.isoformat(),
                            "type": row.event_type or "Sky event",
                            "description": row.description or "",
                            "url": row.source_url,
                        } for row in cached_rows],
                        "updated_at": now.isoformat(),
                        "source": "Astrovents",
                        "stale": True,
                    }
            except Exception as db_exc:
                logger.error("Cached astronomy event read unavailable; error_type=%s", type(db_exc).__name__)

        raise HTTPException(
            status_code=502,
            detail="The live astronomy calendar is temporarily unavailable.",
        ) from exc


# Mount the website after API routes so API endpoints keep priority over the
# frontend catch-all route.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
