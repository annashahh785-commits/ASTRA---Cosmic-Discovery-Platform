"""ESA/Hubble image RSS client."""
import re
import xml.etree.ElementTree as ET

import requests
from bs4 import BeautifulSoup

ESA_HUBBLE_FEED_URL = "https://esahubble.org/images/feed/category/galaxies/"


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def get_esa_data() -> list[dict]:
    """Fetch and parse ESA/Hubble galaxy image RSS entries."""
    try:
        response = requests.get(
            ESA_HUBBLE_FEED_URL,
            headers={"User-Agent": "ASTRA-Cosmic-Discovery/1.0 (educational project)"},
            timeout=(5, 25),
        )
        response.raise_for_status()
        root = ET.fromstring(response.content)
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("ESA/Hubble feed request timed out.") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError("Could not retrieve ESA/Hubble data.") from exc
    except ET.ParseError as exc:
        raise RuntimeError("ESA/Hubble returned invalid RSS data.") from exc

    entries = [node for node in root.iter() if _local_name(node.tag) == "item"]
    discoveries = []
    for entry in entries:
        fields = {_local_name(child.tag): child for child in list(entry)}
        description_html = fields.get("description").text if fields.get("description") is not None else ""
        soup = BeautifulSoup(description_html or "", "html.parser")
        image = soup.find("img")
        enclosure = fields.get("enclosure")
        image_url = (
            enclosure.attrib.get("url") if enclosure is not None else None
        ) or (image.get("src") or image.get("data-src") if image else None)

        discoveries.append({
            "title": fields.get("title").text if fields.get("title") is not None else None,
            "link": fields.get("link").text if fields.get("link") is not None else None,
            "description": re.sub(r"\\s+([.,!?;:])", r"\\1", soup.get_text(" ", strip=True)).strip(),
            "pubDate": fields.get("pubDate").text if fields.get("pubDate") is not None else None,
            "image_url": image_url,
        })
    return discoveries
