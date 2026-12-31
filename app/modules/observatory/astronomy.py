"""Astronomical calculations for ASTRA's lunar observatory.

Ephem provides local apparent positions and rise/set events. Crescent labels are
explicitly heuristic screening estimates, not a formal Yallop/Odeh prediction.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import math

import ephem


def _observer(latitude: float, longitude: float, elevation_m: float = 0.0) -> ephem.Observer:
    observer = ephem.Observer()
    observer.lat = str(latitude)
    observer.lon = str(longitude)
    observer.elevation = elevation_m
    observer.pressure = 0
    return observer


def _local_iso(value, tz: ZoneInfo) -> str | None:
    if value is None:
        return None
    return ephem.Date(value).datetime().replace(tzinfo=timezone.utc).astimezone(tz).isoformat()


def _next_relevant_sunset(
    observer: ephem.Observer,
    now: datetime,
    previous_new: ephem.Date,
    next_new: ephem.Date,
) -> ephem.Date:
    """Choose the next sunset in the current crescent window or after the next New Moon."""
    current_age_hours = (ephem.Date(now) - previous_new) * 24.0
    observer.date = now if current_age_hours <= 72 else next_new
    return observer.next_setting(ephem.Sun(), use_center=True)


def _moonset_after_sunset(observer: ephem.Observer, sunset_moon: ephem.Moon) -> ephem.Date | None:
    """Return the next moonset only when the Moon is above the horizon at sunset."""
    if float(sunset_moon.alt) <= 0:
        return None
    try:
        return observer.next_setting(ephem.Moon(), use_center=True)
    except (ephem.AlwaysUpError, ephem.NeverUpError):
        return None


def moon_snapshot(latitude: float, longitude: float, timezone_name: str = "Asia/Karachi") -> dict:
    """Return current lunar state and next local sunset crescent indicators."""
    try:
        tz = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Unknown IANA timezone.") from exc

    now = datetime.now(timezone.utc)
    observer = _observer(latitude, longitude)
    observer.date = now
    moon = ephem.Moon(observer)
    sun = ephem.Sun(observer)

    previous_new = ephem.previous_new_moon(observer.date)
    next_new = ephem.next_new_moon(observer.date)
    age_hours = (ephem.Date(observer.date) - previous_new) * 24.0
    phase = float(moon.phase)
    elongation = math.degrees(float(ephem.separation(moon, sun)))
    try:
        moonrise = observer.next_rising(ephem.Moon(), use_center=True)
    except (ephem.AlwaysUpError, ephem.NeverUpError):
        moonrise = None
    try:
        moonset = observer.next_setting(ephem.Moon(), use_center=True)
    except (ephem.AlwaysUpError, ephem.NeverUpError):
        moonset = None
    waxing = (float(moon.ra) - float(sun.ra)) % (2 * math.pi) < math.pi

    sunset = None
    moonset = None
    moon_altitude = None
    moon_elongation = None
    moon_age_at_sunset = None
    visibility = "unavailable"
    visibility_reason = "A local sunset calculation is not available for this date."

    try:
        sunset = _next_relevant_sunset(observer, now, previous_new, next_new)
        sunset_observer = _observer(latitude, longitude)
        sunset_observer.date = sunset
        sunset_moon = ephem.Moon(sunset_observer)
        sunset_sun = ephem.Sun(sunset_observer)
        moon_altitude = math.degrees(float(sunset_moon.alt))
        moon_elongation = math.degrees(float(ephem.separation(sunset_moon, sunset_sun)))
        sunset_new_moon = ephem.previous_new_moon(sunset)
        moon_age_at_sunset = (ephem.Date(sunset) - sunset_new_moon) * 24.0
        moonset = _moonset_after_sunset(sunset_observer, sunset_moon)

        # Transparent geometric screening only. It is not a formal visibility
        # model and cannot account for local haze, clouds, horizon obstruction,
        # observer acuity, or optical conditions.
        if moon_age_at_sunset > 72:
            visibility = "not a crescent window"
            visibility_reason = "The Moon is outside the first-crescent observing window after astronomical New Moon."
        elif moon_altitude <= 0 or moon_age_at_sunset < 15 or moon_elongation < 7:
            visibility = "unlikely"
            visibility_reason = "The Moon's geometry is unfavourable for a first-crescent sighting."
        elif moon_altitude < 5 or moon_elongation < 10:
            visibility = "challenging"
            visibility_reason = "The crescent may be very difficult to detect near the horizon."
        elif moon_altitude < 10 or moon_elongation < 12:
            visibility = "possible"
            visibility_reason = "Some geometric conditions are present, but visibility is uncertain."
        else:
            visibility = "favourable"
            visibility_reason = "The geometry is more favourable; actual visibility still depends on the sky and observer."
    except (ephem.AlwaysUpError, ephem.NeverUpError, ValueError, TypeError):
        pass

    return {
        "observed_at": now.isoformat(),
        "location": {"latitude": latitude, "longitude": longitude, "timezone": timezone_name},
        "moon": {
            "phase_illumination_percent": round(phase, 1),
            "phase_name": _phase_name(phase, waxing),
            "waxing": waxing,
            "age_since_new_moon_hours": round(age_hours, 1),
            "elongation_degrees": round(elongation, 2),
            "altitude_degrees": round(math.degrees(float(moon.alt)), 2),
            "azimuth_degrees": round(math.degrees(float(moon.az)), 2),
            "next_new_moon_utc": ephem.Date(next_new).datetime().replace(tzinfo=timezone.utc).isoformat(),
            "moonrise_local": _local_iso(moonrise, tz),
            "moonset_local": _local_iso(moonset, tz),
        },
        "tonight": {
            "sunset_local": _local_iso(sunset, tz),
            "moonset_local": _local_iso(moonset, tz),
            "moon_altitude_at_sunset_degrees": round(moon_altitude, 2) if moon_altitude is not None else None,
            "elongation_at_sunset_degrees": round(moon_elongation, 2) if moon_elongation is not None else None,
            "moon_age_at_sunset_hours": round(moon_age_at_sunset, 1) if moon_age_at_sunset is not None else None,
            "visibility_screening": visibility,
            "visibility_note": visibility_reason,
            "method": "Geometry-based screening estimate; not a formal Yallop/Odeh model or an official sighting.",
        },
    }


def _phase_name(illumination: float, waxing: bool) -> str:
    if illumination < 1.5:
        return "New Moon"
    if illumination > 98.5:
        return "Full Moon"
    if 48 <= illumination <= 52:
        return "First Quarter" if waxing else "Last Quarter"
    if illumination < 50:
        return "Waxing Crescent" if waxing else "Waning Crescent"
    return "Waxing Gibbous" if waxing else "Waning Gibbous"
