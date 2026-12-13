from datetime import date
from email.utils import parsedate_to_datetime
import logging
import re

from bs4 import BeautifulSoup

from app.modules.discovery.nasa_client import get_apod_data
from app.modules.discovery.esa_client import get_esa_data
from app.schemas.discovery import DiscoverySchema, DiscoverySource

logger = logging.getLogger(__name__)


def clean_description(value: str | None) -> str:
    """Convert provider HTML fragments into readable plain text."""
    text = BeautifulSoup(value or "", "html.parser").get_text(" ", strip=True)
    text = re.sub(r"\\s+([.,!?;:])", r"\\1", text)
    return re.sub(r"\\s+", " ", text).strip()


def normalize_discovery(item: dict) -> DiscoverySchema:
    """Normalize one NASA APOD Basic item.

    NASA's 'url' is the article permalink, not the image. Use hdurl/imageUrl
    for the image and retain url/permalink as the source link.
    """
    if not isinstance(item, dict):
        raise ValueError("NASA discovery item must be an object.")

    return DiscoverySchema(
        title=item.get("title") or "Untitled discovery",
        description=clean_description(item.get("explanation")),
        image_url=item.get("hdurl") or item.get("imageUrl"),
        source=DiscoverySource.NASA,
        date=item.get("date"),
        source_url=item.get("url") or item.get("permalink"),
        image_credit=item.get("copyright") or item.get("credit"),
    )


def normalize_esa_discovery(item: dict) -> DiscoverySchema:
    """Normalize one ESA/Hubble RSS item."""
    if not isinstance(item, dict):
        raise ValueError("ESA discovery item must be an object.")

    raw_date = item.get("pubDate")
    published_date = None
    if raw_date:
        try:
            published_date = parsedate_to_datetime(raw_date).date()
        except (TypeError, ValueError, OverflowError):
            logger.info("ESA item has an unparseable publication date.")

    return DiscoverySchema(
        title=item.get("title") or "Untitled discovery",
        description=clean_description(item.get("description")),
        image_url=item.get("image_url"),
        source=DiscoverySource.ESA,
        date=published_date,
        source_url=item.get("link"),
        image_credit=item.get("image_credit"),
    )


class DiscoveryUnavailableError(Exception):
    """Raised when discovery data cannot be retrieved."""


def get_discoveries(limit: int = 5, source: str = "all"):
    """Backwards-compatible live endpoint; providers fail independently."""
    discoveries = []

    try:
        discoveries.extend(normalize_discovery(item) for item in get_apod_data())
    except (RuntimeError, ValueError, TypeError) as exc:
        logger.warning("NASA discovery retrieval failed: %s", exc)

    try:
        discoveries.extend(normalize_esa_discovery(item) for item in get_esa_data())
    except (RuntimeError, ValueError, TypeError) as exc:
        logger.warning("ESA discovery retrieval failed: %s", exc)

    if source == "NASA":
        discoveries = [item for item in discoveries if item.source == DiscoverySource.NASA]
    elif source == "ESA":
        discoveries = [item for item in discoveries if item.source == DiscoverySource.ESA]

    if not discoveries:
        raise DiscoveryUnavailableError(
            "Astronomical discoveries are temporarily unavailable."
        )

    discoveries.sort(key=lambda item: item.date or date.min, reverse=True)
    return discoveries[:limit]
