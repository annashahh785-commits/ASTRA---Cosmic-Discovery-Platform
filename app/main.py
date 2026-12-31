from pathlib import Path
import os
from urllib.parse import urlsplit

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.security import RequestSizeLimitMiddleware, SecurityHeadersMiddleware

from app.api.routes.discovery import router as discovery_router
from app.api.routes.chat import router as chat_router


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



# Keep local development origins available. In production the frontend
# and API are served from the same origin, so browser CORS is not required.
def _validated_cors_origin(value: str) -> str | None:
    origin = value.strip().rstrip("/")
    if not origin or origin == "*":
        return None
    try:
        parsed = urlsplit(origin)
        if (
            parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or not parsed.hostname
        ):
            return None
        if parsed.scheme == "https":
            return f"https://{parsed.netloc}".lower()
        if parsed.scheme == "http" and parsed.hostname.lower() in {"localhost", "127.0.0.1"}:
            return f"http://{parsed.netloc}".lower()
    except ValueError:
        return None
    return None


def get_allowed_origins() -> list[str]:
    """Build a strict CORS allowlist from configured and Vercel deployment origins."""
    local_origins = [] if os.getenv("VERCEL") else [
        "http://127.0.0.1:5501",
        "http://localhost:5501",
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    ]
    configured = os.getenv("ASTRA_ALLOWED_ORIGINS", ",".join(local_origins))
    allowed = [
        validated
        for origin in configured.split(",")
        if (validated := _validated_cors_origin(origin)) is not None
    ]
    vercel_url = os.getenv("VERCEL_URL", "").strip()
    if vercel_url:
        deployment_origin = _validated_cors_origin(f"https://{vercel_url}")
        if deployment_origin and deployment_origin not in allowed:
            allowed.append(deployment_origin)
    return allowed

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
    max_age=600,
)
app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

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
# Live astronomy calendar feed. The upstream ICS calendar is refreshed regularly;
# this endpoint caches successful responses briefly to avoid repeated requests.
import re
import time
from urllib.parse import urlsplit
from datetime import date, datetime, timezone

import requests

_events_cache = {"expires": 0, "items": []}
_EVENTS_ICS_URL = "https://astrovents.com/api/v1/calendar.ics?filter=featured&lang=en"


@app.get("/events")
def upcoming_events(refresh: bool = False):
    now = datetime.now(timezone.utc)
    if not refresh and _events_cache["expires"] > time.monotonic():
        return {"events": _events_cache["items"], "updated_at": now.isoformat(), "source": "Astrovents"}

    try:
        response = requests.get(
            _EVENTS_ICS_URL,
            headers={"User-Agent": "ASTRA-Cosmic-Discovery/1.0", "Accept": "text/calendar"},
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

            raw_start = fields.get("DTSTART", "")
            start_value = raw_start
            try:
                if re.fullmatch(r"\d{8}T\d{6}Z", start_value):
                    starts = datetime.strptime(start_value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
                elif re.fullmatch(r"\d{8}T\d{6}", start_value):
                    starts = datetime.strptime(start_value, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
                elif re.fullmatch(r"\d{8}", start_value):
                    starts = datetime.strptime(start_value, "%Y%m%d").replace(tzinfo=timezone.utc)
                else:
                    continue
            except ValueError:
                continue

            if starts.date() < now.date():
                continue

            summary = fields.get("SUMMARY", "Astronomical event")
            description = fields.get("DESCRIPTION", "")
            description = description.replace("\\n", " ").replace("\\,", ",").replace("\\;", ";")
            description = re.sub(r"<[^>]+>", "", description).strip()
            candidate_url = fields.get("URL", "https://astrovents.com/en/calendar?filter=featured&when=upcoming")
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

            items.append({
                "name": summary,
                "date": display_date,
                "starts_at": starts.isoformat(),
                "type": event_type,
                "description": description or "Open the event guide for observing details and location-specific visibility.",
                "url": event_url,
            })

        items.sort(key=lambda item: item["starts_at"])
        _events_cache["items"] = items
        _events_cache["expires"] = time.monotonic() + 21600
        return {"events": items, "updated_at": now.isoformat(), "source": "Astrovents"}
    except requests.RequestException as exc:
        if _events_cache["items"]:
            return {"events": _events_cache["items"], "updated_at": now.isoformat(), "source": "Astrovents", "stale": True}
        raise HTTPException(status_code=502, detail="The live astronomy calendar is temporarily unavailable.") from exc


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")