"""Small, dependency-light RSS/Atom client with defensive parsing."""
from datetime import timezone
from email.utils import parsedate_to_datetime
import logging
import re
import xml.etree.ElementTree as ET

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)
HEADERS = {"User-Agent": "ASTRA-Discovery/1.0 (+https://astra-cosmic-discovery.vercel.app)"}


def _text(element, names):
    for name in names:
        node = element.find(name)
        if node is not None and node.text:
            return node.text.strip()
    return ""


def _date(value):
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.date()
    except (TypeError, ValueError, OverflowError):
        try:
            return __import__("datetime").date.fromisoformat(value[:10])
        except (TypeError, ValueError):
            return None


def _image(item, description):
    for node in item.findall(".//{*}content") + item.findall(".//{*}thumbnail"):
        url = node.attrib.get("url")
        if url and url.startswith("https://"):
            return url
    enclosure = item.find("enclosure")
    if enclosure is not None:
        url = enclosure.attrib.get("url", "")
        if url.startswith("https://") and enclosure.attrib.get("type", "").startswith("image/"):
            return url
    soup = BeautifulSoup(description or "", "html.parser")
    image = soup.find("img")
    url = image.get("src", "") if image else ""
    return url if url.startswith("https://") else None


def fetch_rss_source(source):
    """Fetch one configured RSS/Atom source. Failures are isolated per source."""
    try:
        response = requests.get(source["url"], headers=HEADERS, timeout=(4, 10))
        response.raise_for_status()
        root = ET.fromstring(response.content)
    except (requests.RequestException, ET.ParseError) as exc:
        logger.warning("Discovery feed unavailable: %s (%s)", source["name"], type(exc).__name__)
        return []

    entries = root.findall(".//item")
    if not entries:
        entries = root.findall(".//{*}entry")
    results = []
    for entry in entries[:40]:
        title = _text(entry, ["title", "{*}title"])
        link = _text(entry, ["link", "{*}link"])
        if not link:
            link_node = entry.find("{*}link")
            link = link_node.attrib.get("href", "") if link_node is not None else ""
        description = _text(entry, ["description", "summary", "content:encoded", "{*}summary", "{*}content"])
        published = _text(entry, ["pubDate", "published", "updated", "{*}published", "{*}updated"])
        if not title or not link.startswith("https://"):
            continue
        results.append({
            "title": title,
            "description": BeautifulSoup(description, "html.parser").get_text(" ", strip=True)[:4000],
            "image_url": _image(entry, description),
            "source": source["publisher"],
            "source_url": link,
            "date": _date(published),
            "category": source["category"],
            "content_type": "news",
            "publisher_type": source["kind"],
        })
    return results


def fetch_spaceflight_news():
    """Fetch recent articles from The Space Devs' public Spaceflight News API."""
    try:
        response = requests.get(
            SPACEFLIGHT_NEWS_API,
            params={"limit": 40, "ordering": "-published_at"},
            headers=HEADERS,
            timeout=(4, 10),
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Spaceflight News API unavailable (%s)", type(exc).__name__)
        return []

    results = []
    for item in payload.get("results", []):
        url = item.get("url", "")
        if not url.startswith("https://"):
            continue
        results.append({
            "title": item.get("title") or "Untitled spaceflight article",
            "description": item.get("summary") or "",
            "image_url": item.get("image_url") if str(item.get("image_url", "")).startswith("https://") else None,
            "source": item.get("news_site") or "Spaceflight News",
            "source_url": url,
            "date": _date(item.get("published_at")),
            "category": "launches",
            "content_type": "news",
            "publisher_type": "independent",
        })
    return results
