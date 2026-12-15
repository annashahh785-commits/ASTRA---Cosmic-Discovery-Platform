from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes.discovery import router as discovery_router
from app.api.routes.chat import router as chat_router


app = FastAPI(title="ASTRA - Cosmic Mystery Lab")

# Keep local development origins available. In production the frontend
# and API are served from the same origin, so browser CORS is not required.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5501",
        "http://localhost:5501",
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(discovery_router)
app.include_router(chat_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "ASTRA"}


FRONTEND_DIR = (
    Path(__file__).resolve().parents[1]
    / "frontend-claude"
    / "ASTRA_NASA_frontend"
)

# Mount the website after API routes so /discover, /chat, and /health
# remain API endpoints while the root serves the ASTRA frontend.
# Live astronomical events are read from AstraPixels' computed calendar.
# The previous Astrovents ICS endpoint began returning a Cloudflare challenge
# page with HTTP 200; parsing that HTML as an empty calendar hid all events.
import json
import re
import time
from datetime import datetime, timezone

import requests

_events_cache = {"expires": 0, "items": []}
_EVENTS_URL = "https://astrapixels.com/events"


@app.get("/events")
def upcoming_events(refresh: bool = False):
    now = datetime.now(timezone.utc)
    if not refresh and _events_cache["expires"] > time.monotonic():
        return {
            "events": _events_cache["items"],
            "updated_at": now.isoformat(),
            "source": "AstraPixels astronomical calendar",
        }

    try:
        response = requests.get(
            _EVENTS_URL,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; ASTRA-Astronomy/1.0)",
                "Accept": "text/html,application/xhtml+xml",
            },
            timeout=15,
        )
        response.raise_for_status()

        # The calendar publishes its upcoming computed events as Schema.org
        # JSON-LD. Read that structured data instead of scraping presentation HTML.
        documents = re.findall(
            r'<script[^>]*type=["\\']application/ld\\+json["\\'][^>]*>(.*?)</script>',
            response.text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        event_list = None
        for document in documents:
            try:
                data = json.loads(document)
            except (TypeError, ValueError):
                continue
            main = data.get("mainEntity", {}) if isinstance(data, dict) else {}
            if main.get("@type") == "ItemList":
                event_list = main.get("itemListElement", [])
                break

        if event_list is None:
            raise ValueError("The astronomy calendar did not contain a readable event list.")

        items = []
        for entry in event_list:
            label = str(entry.get("name", "")).strip()
            if ", " not in label:
                continue
            name, raw_date = label.rsplit(", ", 1)
            try:
                starts = datetime.strptime(raw_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if starts.date() < now.date():
                continue

            lowered = name.lower()
            if "meteor" in lowered or "peak" in lowered:
                event_type = "Meteor shower"
            elif "eclipse" in lowered:
                event_type = "Eclipse"
            elif "opposition" in lowered:
                event_type = "Planetary opposition"
            elif "conjunction" in lowered:
                event_type = "Planetary conjunction"
            elif "perihelion" in lowered or "aphelion" in lowered:
                event_type = "Orbital event"
            else:
                event_type = "Astronomical event"

            items.append({
                "name": name,
                "date": starts.strftime("%d %B %Y"),
                "starts_at": starts.isoformat(),
                "type": event_type,
                "description": (
                    "Computed astronomical event. Dates are listed in UTC; "
                    "visibility depends on your location, horizon and observing conditions."
                ),
                "url": _EVENTS_URL,
            })

        items.sort(key=lambda item: item["starts_at"])
        if not items:
            raise ValueError("The calendar returned no upcoming events in its published window.")

        _events_cache["items"] = items
        _events_cache["expires"] = time.monotonic() + 21600
        return {
            "events": items,
            "updated_at": now.isoformat(),
            "source": "AstraPixels astronomical calendar",
        }
    except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
        if _events_cache["items"]:
            return {
                "events": _events_cache["items"],
                "updated_at": now.isoformat(),
                "source": "AstraPixels astronomical calendar",
                "stale": True,
            }
        raise HTTPException(
            status_code=502,
            detail="The astronomical calendar is temporarily unavailable. Please try again shortly.",
        ) from exc


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")