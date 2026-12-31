import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes.chat import router as chat_router
from app.api.routes.discovery import router as discovery_router
from app.api.routes.auth import router as auth_router
from app.api.routes.account_data import router as account_data_router
from app.auth.dependencies import allowed_origins


app = FastAPI(title="ASTRA - Cosmic Mystery Lab")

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


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if request.url.path.startswith("/auth/"):
        response.headers.setdefault("Cache-Control", "no-store")
    if os.getenv("ASTRA_ENVIRONMENT", "development").lower() == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response


@app.get("/health")
def health():
    return {"status": "ok", "service": "ASTRA"}


FRONTEND_DIR = (
    Path(__file__).resolve().parents[1]
    / "frontend-claude"
    / "ASTRA_NASA_frontend"
)

# Live astronomy calendar feed. The upstream ICS calendar is refreshed regularly;
# this endpoint caches successful responses briefly to avoid repeated requests.
_events_cache = {"expires": 0, "items": []}
_EVENTS_ICS_URL = "https://astrovents.com/api/v1/calendar.ics?filter=featured&lang=en"


@app.get("/events")
def upcoming_events(refresh: bool = False):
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
            event_url = fields.get(
                "URL",
                "https://astrovents.com/en/calendar?filter=featured&when=upcoming",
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

        raise HTTPException(
            status_code=502,
            detail="The live astronomy calendar is temporarily unavailable.",
        ) from exc


# Mount the website after API routes so API endpoints keep priority over the
# frontend catch-all route.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
