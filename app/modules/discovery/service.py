from datetime import date
from email.utils import parsedate_to_datetime
from hashlib import sha1
from bs4 import BeautifulSoup
import logging
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)

from app.modules.discovery.nasa_client import (
    get_apod_data,
    get_nasa_library_data,
    get_nasa_articles_data,
)
from app.modules.discovery.esa_client import get_esa_data
from app.schemas.discovery import DiscoverySchema, DiscoverySource


INTEREST_TERMS = {
    "galaxies": "galaxies nebulae deep space",
    "black-holes": "black holes",
    "exoplanets": "exoplanets planets",
    "stars": "stars supernovae stellar evolution",
    "solar-system": "solar system planets moon",
    "cosmology": "cosmology dark matter universe",
    "space-missions": "space exploration spacecraft missions",
    "earth": "Earth observation climate",
}


def clean_description(html: str) -> str:
    """Convert HTML descriptions into clean readable text."""
    return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)


def stable_id(source: str, value: str) -> str:
    return f"{source.lower()}-{sha1(value.encode('utf-8')).hexdigest()[:16]}"


def parse_feed_date(value):
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).date()
    except (TypeError, ValueError, OverflowError):
        try:
            return date.fromisoformat(str(value)[:10])
        except (TypeError, ValueError):
            return None


def normalize_discovery(item: dict) -> DiscoverySchema:
    source_url = item.get("url") or item.get("link") or ""
    title = item.get("title") or "Untitled discovery"
    media_type = item.get("media_type") or "image"
    return DiscoverySchema(
        id=str(item.get("id") or stable_id("nasa-apod", str(source_url or title))),
        title=title,
        description=clean_description(item.get("explanation") or item.get("description") or ""),
        image_url=item.get("thumbnail_url") or item.get("hdurl") or (item.get("url") if media_type == "image" else None),
        source=DiscoverySource.NASA,
        date=item.get("date") or parse_feed_date(item.get("pubDate")),
        source_url=source_url or None,
        image_credit=item.get("copyright") or item.get("credit"),
        media_type=media_type,
    )


def normalize_nasa_library_item(item: dict) -> DiscoverySchema:
    metadata = (item.get("data") or [{}])[0]
    links = item.get("links") or []
    thumbnail = next((link.get("href") for link in links if link.get("rel") == "preview"), None)
    nasa_id = metadata.get("nasa_id") or item.get("href") or metadata.get("title") or "asset"
    media_type = metadata.get("media_type") or "image"
    return DiscoverySchema(
        id=f"nasa-library-{nasa_id}",
        title=metadata.get("title") or "NASA observation",
        description=clean_description(metadata.get("description") or metadata.get("description_508") or ""),
        image_url=thumbnail,
        source=DiscoverySource.NASA,
        date=(metadata.get("date_created") or "")[:10] or None,
        source_url=f"https://images.nasa.gov/details/{nasa_id}",
        image_credit=metadata.get("photographer") or metadata.get("secondary_creator"),
        media_type="video" if media_type == "video" else "image",
    )


def normalize_nasa_article(item: dict) -> DiscoverySchema:
    source_url = item.get("link") or ""
    title = item.get("title") or "NASA science update"
    return DiscoverySchema(
        id=stable_id("nasa-article", str(item.get("guid") or source_url or title)),
        title=title,
        description=clean_description(item.get("description") or ""),
        image_url=item.get("image_url"),
        source=DiscoverySource.NASA,
        date=parse_feed_date(item.get("pubDate")),
        source_url=source_url or None,
        media_type="article",
    )


def normalize_esa_discovery(item: dict) -> DiscoverySchema:
    source_url = item.get("link") or ""
    return DiscoverySchema(
        id=stable_id("esa", source_url or item.get("title") or ""),
        title=item.get("title") or "ESA Hubble observation",
        description=clean_description(item.get("description") or ""),
        image_url=item.get("image_url"),
        source=DiscoverySource.ESA,
        date=parse_feed_date(item.get("pubDate")),
        source_url=source_url or None,
        image_credit=None,
        media_type="image",
    )


def _query_for_interests(interests):
    selected = [value for value in (interests or []) if value in INTEREST_TERMS]
    if not selected:
        return "astronomy"
    return " ".join(INTEREST_TERMS[value] for value in selected[:3])


def _interest_score(item, interests):
    if not interests:
        return 0
    text = f"{item.title} {item.description}".lower()
    score = 0
    for interest in interests:
        terms = INTEREST_TERMS.get(interest, "").lower().split()
        score += sum(1 for term in terms if term in text)
    return score


class DiscoveryUnavailableError(Exception):
    """Raised when no discovery provider can return feed items."""


def _diversify_media(discoveries, limit, interests):
    """Keep the first screen varied when several source feeds return the same media type."""
    ranked = sorted(
        discoveries,
        key=lambda item: (_interest_score(item, interests), item.date or date.min),
        reverse=True,
    )
    quotas = {
        "image": max(1, round(limit * 0.42)),
        "video": max(1, round(limit * 0.25)),
        "article": max(1, round(limit * 0.25)),
    }
    buckets = {
        media: [item for item in ranked if item.media_type == media]
        for media in ("image", "video", "article")
    }
    selected = []
    selected_ids = set()
    selected_counts = {media: 0 for media in quotas}
    index = 0
    while len(selected) < limit and any(index < len(buckets[media]) for media in buckets):
        for media in ("image", "video", "article"):
            if index < len(buckets[media]) and selected_counts[media] < quotas[media]:
                item = buckets[media][index]
                if item.id not in selected_ids:
                    selected.append(item)
                    selected_ids.add(item.id)
                    selected_counts[media] += 1
        index += 1

    # Fill unused slots with the strongest remaining matches; relax quotas only if needed.
    for item in ranked:
        if len(selected) >= limit:
            break
        if item.id not in selected_ids and (item.media_type != "article" or selected_counts["article"] < quotas["article"]):
            selected.append(item)
            selected_ids.add(item.id)
            selected_counts[item.media_type] = selected_counts.get(item.media_type, 0) + 1
    if len(selected) < limit:
        for item in ranked:
            if len(selected) >= limit:
                break
            if item.id not in selected_ids:
                selected.append(item)
                selected_ids.add(item.id)
    return selected


def get_discoveries(limit: int = 12, source: str = "all", page: int = 1, interests=None):
    """Retrieve mixed NASA/ESA media, then rank it against the visitor's chosen topics."""
    interests = [value for value in (interests or []) if value in INTEREST_TERMS]
    discoveries = []
    jobs = {}
    library_failed = False
    nasa_query = _query_for_interests(interests)

    with ThreadPoolExecutor(max_workers=5) as executor:
        if source != "ESA":
            jobs["library"] = executor.submit(get_nasa_library_data, page, limit, nasa_query, "image")
            jobs["videos"] = executor.submit(get_nasa_library_data, page, max(2, limit // 3), nasa_query, "video")
        if page == 1 and source != "ESA":
            jobs["apod"] = executor.submit(get_apod_data)
            jobs["articles"] = executor.submit(get_nasa_articles_data)
        if page == 1 and source != "NASA":
            jobs["esa"] = executor.submit(get_esa_data)

        for provider, future in jobs.items():
            try:
                payload = future.result(timeout=14)
                if provider in ("library", "videos"):
                    discoveries.extend(normalize_nasa_library_item(item) for item in payload)
                elif provider == "apod":
                    discoveries.extend(normalize_discovery(item) for item in payload)
                elif provider == "articles":
                    discoveries.extend(normalize_nasa_article(item) for item in payload)
                elif provider == "esa":
                    discoveries.extend(normalize_esa_discovery(item) for item in payload)
            except Exception as exc:
                if provider == "library":
                    library_failed = True
                logger.warning("%s discovery retrieval failed: %s", provider, exc)

    if source in ("NASA", "ESA"):
        discoveries = [item for item in discoveries if item.source == DiscoverySource(source)]

    unique = {item.id: item for item in discoveries}
    discoveries = list(unique.values())
    if not discoveries:
        if page == 1 or (page > 1 and source != "ESA" and library_failed):
            raise DiscoveryUnavailableError("Astronomical discoveries are temporarily unavailable.")
        return []
    return _diversify_media(discoveries, limit, interests)


def get_featured_discoveries(limit: int = 5, source: str = "all"):
    """Preserve the homepage's small APOD + ESA featured strip."""
    discoveries = []
    with ThreadPoolExecutor(max_workers=2) as executor:
        jobs = {"apod": executor.submit(get_apod_data), "esa": executor.submit(get_esa_data)}
        for provider, future in jobs.items():
            try:
                payload = future.result(timeout=12)
                if provider == "apod":
                    discoveries.extend(normalize_discovery(item) for item in payload)
                else:
                    discoveries.extend(normalize_esa_discovery(item) for item in payload)
            except Exception as exc:
                logger.warning("%s featured retrieval failed: %s", provider, exc)

    if source in ("NASA", "ESA"):
        discoveries = [item for item in discoveries if item.source == DiscoverySource(source)]
    unique = {item.id: item for item in discoveries}
    discoveries = list(unique.values())
    if not discoveries:
        raise DiscoveryUnavailableError("Astronomical discoveries are temporarily unavailable.")
    discoveries.sort(key=lambda item: item.date or date.min, reverse=True)
    return discoveries[:limit]
