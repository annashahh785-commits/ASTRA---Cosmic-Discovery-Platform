from datetime import date
from email.utils import parsedate_to_datetime
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)

from app.modules.discovery.nasa_client import get_apod_data
from app.modules.discovery.esa_client import get_esa_data
from app.schemas.discovery import DiscoverySchema, DiscoverySource


def clean_description(html: str) -> str:
    """Convert HTML descriptions into clean readable text."""

    soup = BeautifulSoup(html or "", "html.parser")

    return soup.get_text(" ", strip=True)


def normalize_discovery(item: dict) -> DiscoverySchema:
    """Normalize NASA discovery data."""

    return DiscoverySchema(
        title=item.get("title") or "Untitled discovery",
        description=clean_description(
            item.get("explanation", "")
        ),
        image_url=item.get("hdurl") or item.get("url"),
        source=DiscoverySource.NASA,
        date=item.get("date"),
        source_url=item.get("url"),
        image_credit=item.get("copyright") or item.get("credit")
    )


def normalize_esa_discovery(item: dict) -> DiscoverySchema:
    """Normalize ESA discovery data."""

    raw_date = item.get("pubDate")
    published_date = None

    if raw_date:
        try:
            published_date = (
                parsedate_to_datetime(raw_date).date()
            )
        except (TypeError, ValueError):
            published_date = None

    return DiscoverySchema(
        title=item.get("title") or "Untitled discovery",
        description=item.get("description") or "",
        image_url=item.get("image_url"),
        source=DiscoverySource.ESA,
        date=published_date,
        source_url=item.get("link"),
        image_credit=None
    )


class DiscoveryUnavailableError(Exception):
    """Raised when discovery data cannot be retrieved."""

    pass


def get_discoveries(limit: int = 5, source: str = "all"):
    discoveries = []

    # Retrieve NASA data independently
    try:
        nasa_data = get_apod_data()

        discoveries.extend(
            normalize_discovery(item)
            for item in nasa_data
        )

    except RuntimeError as exc:
        logger.warning("NASA discovery retrieval failed; error_type=%s", type(exc).__name__)

    # Retrieve ESA data independently
    try:
        esa_data = get_esa_data()

        discoveries.extend(
            normalize_esa_discovery(item)
            for item in esa_data
        )

    except RuntimeError as exc:
        logger.warning("ESA discovery retrieval failed; error_type=%s", type(exc).__name__)

    if source == "NASA":
       discoveries = [
        item for item in discoveries
        if item.source == DiscoverySource.NASA
    ]

    elif source == "ESA":
       discoveries = [
        item for item in discoveries
        if item.source == DiscoverySource.ESA
    ]

    if not discoveries:
        raise DiscoveryUnavailableError(
            "Astronomical discoveries are temporarily unavailable."
        )

    # Sort by publication date, newest first
    discoveries.sort(
        key=lambda item: item.date or date.min,
        reverse=True
    )

    return discoveries[:limit]