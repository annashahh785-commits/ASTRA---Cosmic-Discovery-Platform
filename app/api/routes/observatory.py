"""Public, rate-bounded astronomy endpoints for the observatory."""
import logging
import math
import time
from threading import Lock
from functools import lru_cache

import requests
from fastapi import APIRouter, HTTPException, Query

from app.modules.observatory.astronomy import moon_snapshot

router = APIRouter(prefix="/observatory", tags=["observatory"])
logger = logging.getLogger(__name__)
_iss_lock = Lock()
_iss_cache = {"expires": 0.0, "payload": None}


@lru_cache(maxsize=128)
def _cached_moon_snapshot(latitude: float, longitude: float, timezone_name: str, minute_bucket: int):
    return moon_snapshot(latitude, longitude, timezone_name)


@router.get("/moon")
def moon(
    latitude: float = Query(default=34.0151, ge=-90, le=90),
    longitude: float = Query(default=71.5249, ge=-180, le=180),
    timezone_name: str = Query(default="Asia/Karachi", alias="timezone", min_length=1, max_length=64),
):
    if not all(math.isfinite(value) for value in (latitude, longitude)):
        raise HTTPException(status_code=422, detail="Coordinates must be finite numbers.")
    try:
        return _cached_moon_snapshot(round(latitude, 4), round(longitude, 4), timezone_name, int(time.time() // 60))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Moon calculation failed")
        raise HTTPException(status_code=503, detail="Astronomical calculations are temporarily unavailable.") from exc


@router.get("/iss")
def iss_position():
    """Return a cached ISS position from the public Where the ISS API."""
    now = time.monotonic()
    with _iss_lock:
        if _iss_cache["payload"] is not None and now < _iss_cache["expires"]:
            return {**_iss_cache["payload"], "cached": True}
    try:
        response = requests.get(
            "https://api.wheretheiss.at/v1/satellites/25544",
            headers={"Accept": "application/json", "User-Agent": "ASTRA-Observatory/1.0"},
            timeout=(2, 5),
        )
        response.raise_for_status()
        data = response.json()
        latitude = float(data["latitude"])
        longitude = float(data["longitude"])
        altitude = float(data["altitude"])
        velocity = float(data["velocity"])
        if not all(math.isfinite(value) for value in (latitude, longitude, altitude, velocity)):
            raise ValueError("ISS provider returned non-finite coordinates.")
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("ISS coordinates are outside valid ranges.")
        payload = {
            "latitude": latitude,
            "longitude": longitude,
            "altitude_km": altitude,
            "velocity_kmh": velocity,
            "observed_at": data.get("timestamp"),
            "source": "Where the ISS at",
            "source_url": "https://wheretheiss.at/",
            "cached": False,
        }
        with _iss_lock:
            _iss_cache["payload"] = payload
            _iss_cache["expires"] = time.monotonic() + 15
        return payload
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        logger.warning("ISS provider unavailable (%s)", type(exc).__name__)
        with _iss_lock:
            if _iss_cache["payload"] is not None:
                return {**_iss_cache["payload"], "cached": True, "stale": True}
        raise HTTPException(status_code=503, detail="The live ISS position is temporarily unavailable.") from exc
