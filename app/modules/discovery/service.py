"""Discovery aggregation, normalization, caching and filtering."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import logging
import threading
import time
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup

from app.modules.discovery.nasa_client import get_apod_data
from app.modules.discovery.esa_client import get_esa_data
from app.modules.discovery.feed_sources import FEED_SOURCES
from app.modules.discovery.rss_client import fetch_rss_source, fetch_spaceflight_news
from app.schemas.discovery import DiscoverySchema

logger = logging.getLogger(__name__)
_CACHE_TTL_SECONDS = 300
_IMAGE_LOOKUP_LIMIT = 24
_IMAGE_LOOKUP_TIMEOUT = (2, 4)
_cache_lock = threading.Lock()
_cache_items = []
_cache_expires_at = 0.0


class DiscoveryUnavailableError(Exception):
    """Raised when no configured discovery provider can return content."""


def clean_description(value):
    return BeautifulSoup(value or "", "html.parser").get_text(" ", strip=True)


def _category(title, description, fallback="general"):
    text = f"{title} {description}".lower()
    rules = (
        ("solar-system", ("mars", "moon", "lunar", "asteroid", "comet", "planet", "venus", "jupiter")),
        ("human-spaceflight", ("astronaut", "space station", "iss", "tiangong", "crew", "spacewalk")),
        ("launches", ("launch", "rocket", "spacecraft", "liftoff", "orbital")),
        ("exoplanets", ("exoplanet", "planetary system", "habitable zone")),
        ("cosmology", ("galaxy", "black hole", "dark matter", "dark energy", "big bang", "cosmology")),
        ("research", ("telescope", "observatory", "research", "discovery", "science")),
    )
    for category, terms in rules:
        if any(term in text for term in terms):
            return category
    return fallback


def _normalize(item):
    title = str(item.get("title") or "Untitled discovery").strip()
    description = clean_description(str(item.get("description") or item.get("explanation") or ""))[:4000]
    url = item.get("source_url") or item.get("link") or item.get("url")
    image = item.get("image_url") or item.get("hdurl")
    if image and not str(image).startswith("https://"):
        image = None
    raw_date = item.get("date") or item.get("pubDate") or item.get("published")
    if isinstance(raw_date, str) and len(raw_date) > 10 and raw_date[4:5] != "-":
        try:
            raw_date = parsedate_to_datetime(raw_date).date()
        except (TypeError, ValueError, OverflowError):
            raw_date = None
    if isinstance(raw_date, datetime):
        raw_date = raw_date.date()
    if isinstance(raw_date, str):
        try:
            raw_date = date.fromisoformat(raw_date[:10])
        except ValueError:
            raw_date = None
    return DiscoverySchema(
        title=title,
        description=description,
        image_url=image,
        source=str(item.get("source") or "ASTRA"),
        date=raw_date,
        source_url=url if isinstance(url, str) and url.startswith("https://") else None,
        image_credit=item.get("image_credit") or item.get("copyright") or item.get("credit"),
        category=item.get("category") or _category(title, description),
        content_type=item.get("content_type") or ("image" if image and not description else "news"),
        publisher_type=item.get("publisher_type") or "official",
    )


def _article_image_url(article_url):
    """Resolve a publisher-provided social/preview image without guessing imagery."""
    try:
        response = requests.get(
            article_url,
            headers={"User-Agent": "ASTRA-Discovery/1.0"},
            timeout=_IMAGE_LOOKUP_TIMEOUT,
            allow_redirects=True,
        )
        response.raise_for_status()
        if urlsplit(response.url).scheme != "https":
            return None
        soup = BeautifulSoup(response.text[:500_000], "html.parser")
        for key in ("og:image", "twitter:image", "twitter:image:src"):
            node = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
            candidate = node.get("content", "").strip() if node else ""
            if candidate:
                image_url = urljoin(response.url, candidate)
                parts = urlsplit(image_url)
                if parts.scheme == "https" and parts.netloc:
                    return image_url
    except (requests.RequestException, ValueError) as exc:
        logger.debug("Article image lookup skipped (%s)", type(exc).__name__)
    return None


def _enrich_missing_images(items):
    """Resolve only the first feed window concurrently; cache results with feed data."""
    candidates = [item for item in items if not item.image_url and item.source_url][:_IMAGE_LOOKUP_LIMIT]
    if not candidates:
        return items
    with ThreadPoolExecutor(max_workers=8) as executor:
        future_map = {executor.submit(_article_image_url, item.source_url): item for item in candidates}
        for future in as_completed(future_map):
            item = future_map[future]
            try:
                image_url = future.result()
                if image_url:
                    item.image_url = image_url
            except Exception as exc:
                logger.debug("Image metadata lookup failed (%s)", type(exc).__name__)
    return items


def _collect_provider_results():
    results = []
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [
            executor.submit(get_apod_data),
            executor.submit(get_esa_data),
            *(executor.submit(fetch_rss_source, source) for source in FEED_SOURCES),
            executor.submit(fetch_spaceflight_news),
        ]
        for future in as_completed(futures):
            try:
                data = future.result()
                if not isinstance(data, list):
                    continue
                for item in data:
                    try:
                        if item.get("explanation") and not item.get("description"):
                            item = {**item, "description": item.get("explanation"), "source": "NASA",
                                    "category": _category(item.get("title", ""), item.get("explanation", "")),
                                    "content_type": "image", "publisher_type": "official"}
                        elif item.get("pubDate") and not item.get("source"):
                            item = {**item, "source": "ESA", "category": "research",
                                    "content_type": "image", "publisher_type": "official"}
                        results.append(_normalize(item))
                    except (TypeError, ValueError):
                        logger.warning("Skipping malformed discovery item")
            except Exception as exc:
                logger.warning("Discovery provider failed (%s)", type(exc).__name__)
    return results


def _canonical_url(value):
    if not value:
        return ""
    parts = urlsplit(value)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), "", ""))


def _load_items(force_refresh=False):
    global _cache_items, _cache_expires_at
    now = time.monotonic()
    with _cache_lock:
        if not force_refresh and _cache_items and now < _cache_expires_at:
            return list(_cache_items)
    fetched = _collect_provider_results()
    if not fetched:
        with _cache_lock:
            if _cache_items:
                logger.warning("All discovery providers failed; serving stale cached items")
                _cache_expires_at = time.monotonic() + 60
                return list(_cache_items)
    unique, seen_urls, seen_titles = [], set(), set()
    for item in fetched:
        url_key = _canonical_url(item.source_url)
        title_key = " ".join(item.title.lower().split())
        if (url_key and url_key in seen_urls) or (not url_key and title_key in seen_titles):
            continue
        if url_key:
            seen_urls.add(url_key)
        seen_titles.add(title_key)
        unique.append(item)
    unique.sort(key=lambda item: item.date or date.min, reverse=True)
    _enrich_missing_images(unique)
    with _cache_lock:
        _cache_items = unique
        _cache_expires_at = time.monotonic() + _CACHE_TTL_SECONDS
    return list(unique)


def clear_discovery_cache():
    """Clear the process-local cache (used by tests and controlled refreshes)."""
    global _cache_items, _cache_expires_at
    with _cache_lock:
        _cache_items = []
        _cache_expires_at = 0.0


def get_discoveries(limit=5, source="all"):
    """Backward-compatible list interface retained for existing callers."""
    return get_discovery_page(limit=limit, source=source)["items"]


def get_discovery_page(limit=12, offset=0, source="all", category="all", content_type="all",
                       query="", sort="newest", force_refresh=False):
    items = _load_items(force_refresh=force_refresh)
    if not items:
        raise DiscoveryUnavailableError("Astronomical discoveries are temporarily unavailable.")
    available_sources = sorted({item.source for item in items}, key=str.casefold)
    if source.lower() != "all":
        items = [item for item in items if item.source.lower() == source.lower()]
    if category.lower() != "all":
        items = [item for item in items if item.category.lower() == category.lower()]
    if content_type.lower() != "all":
        items = [item for item in items if item.content_type.lower() == content_type.lower()]
    if query:
        needle = query.casefold().strip()
        items = [item for item in items if needle in f"{item.title} {item.description} {item.source}".casefold()]
    if sort == "oldest":
        items.reverse()
    total = len(items)
    page = items[offset:offset + limit]
    return {
        "items": [item.model_dump(mode="json") for item in page],
        "total": total,
        "sources": available_sources,
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(page) < total,
        "next_offset": offset + len(page) if offset + len(page) < total else None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
