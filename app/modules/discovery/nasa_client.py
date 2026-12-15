import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup


def get_apod_data():
    try:
        response = requests.get(
            "https://science.nasa.gov/wp-json/wp/v2/apod-basic/",
            timeout=(3, 6)
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("NASA APOD request timed out.") from exc
    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError("Could not connect to NASA APOD.") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError("NASA APOD returned an unsuccessful response.") from exc
    except ValueError as exc:
        raise RuntimeError("NASA APOD returned invalid JSON data.") from exc


def get_nasa_library_data(page: int = 1, page_size: int = 12, query: str = "astronomy", media_type: str = "image,video"):
    """Fetch a paginated mix of NASA photographs and video assets for a topic query."""
    try:
        response = requests.get(
            "https://images-api.nasa.gov/search",
            params={
                "q": query or "astronomy",
                "media_type": media_type,
                "page": page,
                "page_size": page_size,
            },
            timeout=(3, 8),
            headers={"User-Agent": "ASTRA-Cosmic-Discovery/1.0"},
        )
        response.raise_for_status()
        payload = response.json()
        return payload.get("collection", {}).get("items", [])
    except (requests.RequestException, ValueError) as exc:
        raise RuntimeError("NASA image and video library is temporarily unavailable.") from exc


def get_nasa_articles_data():
    """Retrieve NASA news articles and their real feed thumbnails when supplied."""
    try:
        response = requests.get(
            "https://www.nasa.gov/news-release/feed/",
            timeout=(5, 20),
            headers={"User-Agent": "ASTRA-Cosmic-Discovery/1.0"},
        )
        response.raise_for_status()
        root = ET.fromstring(response.content)
        articles = []
        for item in root.findall(".//item"):
            image_url = None
            for element in item.iter():
                tag = element.tag.rsplit("}", 1)[-1].lower()
                if tag in {"thumbnail", "content", "enclosure"}:
                    candidate = element.attrib.get("url") or element.attrib.get("href")
                    if candidate and candidate.startswith("http"):
                        image_url = candidate
                        break
            if not image_url:
                description = item.findtext("description") or ""
                image = BeautifulSoup(description, "html.parser").find("img")
                image_url = image.get("src") if image else None
            articles.append({
                "title": item.findtext("title") or "NASA science update",
                "description": item.findtext("description") or "",
                "link": item.findtext("link"),
                "pubDate": item.findtext("pubDate"),
                "guid": item.findtext("guid"),
                "image_url": image_url,
            })
        return articles
    except (requests.RequestException, ET.ParseError) as exc:
        raise RuntimeError("NASA news feed is temporarily unavailable.") from exc
