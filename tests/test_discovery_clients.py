from types import SimpleNamespace

import pytest
import requests

from app.modules.discovery import esa_client, nasa_client
from app.modules.discovery.service import normalize_discovery, normalize_esa_discovery


def test_nasa_client_requests_current_public_apod_endpoint(monkeypatch):
    captured = {}
    payload = [{"title": "A nebula", "date": "2026-12-12"}]

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: payload)

    monkeypatch.setattr(nasa_client.requests, "get", fake_get)
    assert nasa_client.get_apod_data() == payload
    assert captured["url"] == nasa_client.NASA_APOD_URL
    assert captured["params"] == {"per_page": 25, "page": 1}
    assert captured["timeout"] == (5, 20)


def test_nasa_client_rejects_unexpected_payload(monkeypatch):
    monkeypatch.setattr(
        nasa_client.requests,
        "get",
        lambda *args, **kwargs: SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"unexpected": "shape"},
        ),
    )
    assert nasa_client.get_apod_data() == [{"unexpected": "shape"}]


def test_nasa_client_maps_timeout_to_clear_error(monkeypatch):
    def timeout(*args, **kwargs):
        raise requests.exceptions.Timeout()
    monkeypatch.setattr(nasa_client.requests, "get", timeout)
    with pytest.raises(RuntimeError, match="timed out"):
        nasa_client.get_apod_data()


def test_nasa_normalizer_does_not_use_article_url_as_image():
    item = {
        "title": "A galaxy",
        "explanation": "<p>Scientific <strong>description</strong>.</p>",
        "url": "https://science.nasa.gov/image-article/galaxy/",
        "date": "2026-12-12",
    }
    result = normalize_discovery(item)
    assert result.image_url is None
    assert result.source_url == item["url"]
    assert result.description == "Scientific description."


def test_nasa_normalizer_uses_hd_image_and_credit():
    item = {
        "title": "A galaxy",
        "explanation": "A galaxy.",
        "url": "https://science.nasa.gov/image-article/galaxy/",
        "hdurl": "https://assets.science.nasa.gov/galaxy.jpg",
        "date": "2026-12-12",
        "copyright": "Image author",
    }
    result = normalize_discovery(item)
    assert result.image_url == item["hdurl"]
    assert result.image_credit == "Image author"


def test_esa_client_parses_rss_metadata_and_image(monkeypatch):
    xml = b"""<?xml version="1.0"?>
    <rss version="2.0"><channel><item>
      <title>Hubble galaxy</title>
      <link>https://esahubble.org/images/heic/</link>
      <description><![CDATA[<p>A galaxy <b>observed</b>.</p><img src="https://cdn.example/galaxy.jpg"/>]]></description>
      <pubDate>Sat, 12 Dec 2026 10:00:00 GMT</pubDate>
    </item></channel></rss>"""

    monkeypatch.setattr(
        esa_client.requests,
        "get",
        lambda *args, **kwargs: SimpleNamespace(
            raise_for_status=lambda: None,
            content=xml,
        ),
    )
    result = esa_client.get_esa_data()
    assert len(result) == 1
    assert result[0]["title"] == "Hubble galaxy"
    assert result[0]["image_url"] == "https://cdn.example/galaxy.jpg"
    assert result[0]["description"] == "A galaxy observed."


def test_esa_normalizer_handles_invalid_publication_date():
    result = normalize_esa_discovery({
        "title": "Hubble target",
        "description": "<p>Observation</p>",
        "pubDate": "not a date",
    })
    assert result.date is None
    assert result.description == "Observation"
