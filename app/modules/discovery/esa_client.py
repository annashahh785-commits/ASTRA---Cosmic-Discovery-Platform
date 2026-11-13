import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup


def get_esa_data():
    with requests.Session() as session:
        session.headers.update({
            "User-Agent": "ASTRA/1.0 educational astronomy project"
        })

        try:
            response = session.get(
                "https://esahubble.org/images/feed/category/galaxies/",
                timeout=(5, 60)
            )
            response.raise_for_status()
            root = ET.fromstring(response.content)

        except requests.exceptions.RequestException as exc:
            raise RuntimeError("Could not retrieve ESA data.") from exc

        except ET.ParseError as exc:
            raise RuntimeError("ESA returned invalid XML data.") from exc

        items = root.findall(".//item")
        discoveries = []

        for item in items:
            description_html = item.findtext("description") or ""
            soup = BeautifulSoup(description_html, "html.parser")
            image = soup.find("img")

            enclosure = item.find("enclosure")
            image_url = (
                enclosure.get("url")
                if enclosure is not None
                else image.get("src") if image else None
            )

            discovery = {
                "title": item.findtext("title"),
                "link": item.findtext("link"),
                "description": soup.get_text(" ", strip=True),
                "pubDate": item.findtext("pubDate"),
                "image_url": image_url
            }

            discoveries.append(discovery)

        return discoveries