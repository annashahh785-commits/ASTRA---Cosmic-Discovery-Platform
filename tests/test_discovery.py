import pytest

from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture(autouse=True)
def isolate_new_discovery_sources(monkeypatch):
    monkeypatch.setattr(
        "app.modules.discovery.service.get_nasa_library_data",
        lambda page=1, page_size=12, query="astronomy", media_type="image,video": [],
    )
    monkeypatch.setattr(
        "app.modules.discovery.service.get_nasa_articles_data",
        lambda: [],
    )


client = TestClient(app)


def test_discovery_success(monkeypatch):
    def mock_nasa_data():
        return [
            {
                "title": "Mars Discovery",
                "explanation": "A scientific discovery.",
                "hdurl": "https://example.com/mars.jpg",
                "date": "2026-11-03"
            }
        ]

    def mock_esa_data():
        return []

    monkeypatch.setattr(
        "app.modules.discovery.service.get_apod_data",
        mock_nasa_data
    )

    monkeypatch.setattr(
        "app.modules.discovery.service.get_esa_data",
        mock_esa_data
    )

    response = client.get("/discover?limit=1")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["source"] == "NASA"


def test_invalid_discovery_limit():
    response = client.get("/discover?limit=30")

    assert response.status_code == 422


def test_all_providers_failure_returns_503(monkeypatch):
    def mock_nasa_failure():
        raise RuntimeError("NASA is unavailable.")

    def mock_esa_failure():
        raise RuntimeError("ESA is unavailable.")

    monkeypatch.setattr(
        "app.modules.discovery.service.get_apod_data",
        mock_nasa_failure
    )

    monkeypatch.setattr(
        "app.modules.discovery.service.get_esa_data",
        mock_esa_failure
    )

    response = client.get("/discover")

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Astronomical discoveries are temporarily unavailable."
    )


def test_esa_works_when_nasa_fails(monkeypatch):
    def mock_nasa_failure():
        raise RuntimeError("NASA is unavailable.")

    def mock_esa_success():
        return [{
            "title": "ESA Galaxy Discovery",
            "description": "A galaxy observed by ESA.",
            "image_url": "https://example.com/galaxy.jpg",
            "link": "https://example.com/esa",
            "pubDate": "Mon, 12 Oct 2026 10:00:00 GMT"
        }]

    monkeypatch.setattr(
        "app.modules.discovery.service.get_apod_data",
        mock_nasa_failure
    )

    monkeypatch.setattr(
        "app.modules.discovery.service.get_esa_data",
        mock_esa_success
    )

    response = client.get("/discover")

    assert response.status_code == 200
    assert response.json()[0]["source"] == "ESA"


def test_nasa_works_when_esa_fails(monkeypatch):
    def mock_nasa_success():
        return [{
            "title": "NASA Mars Discovery",
            "explanation": "A discovery about Mars.",
            "hdurl": "https://example.com/mars.jpg",
            "date": "2026-11-03"
        }]

    def mock_esa_failure():
        raise RuntimeError("ESA is unavailable.")

    monkeypatch.setattr(
        "app.modules.discovery.service.get_apod_data",
        mock_nasa_success
    )

    monkeypatch.setattr(
        "app.modules.discovery.service.get_esa_data",
        mock_esa_failure
    )

    response = client.get("/discover")

    assert response.status_code == 200
    assert response.json()[0]["source"] == "NASA"


def test_nasa_filter(monkeypatch):
    def mock_nasa_data():
        return [{
            "title": "NASA Mars Discovery",
            "explanation": "A discovery about Mars.",
            "date": "2026-11-03"
        }]

    def mock_esa_data():
        return [{
            "title": "ESA Galaxy Discovery",
            "description": "A galaxy observed by ESA.",
            "pubDate": "Mon, 12 Oct 2026 10:00:00 GMT",
            "link": "https://example.com/esa"
        }]

    monkeypatch.setattr(
        "app.modules.discovery.service.get_apod_data",
        mock_nasa_data
    )

    monkeypatch.setattr(
        "app.modules.discovery.service.get_esa_data",
        mock_esa_data
    )

    response = client.get("/discover?source=NASA")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["source"] == "NASA"


def test_esa_filter(monkeypatch):
    def mock_nasa_data():
        return [{
            "title": "NASA Mars Discovery",
            "explanation": "A discovery about Mars.",
            "date": "2026-11-03"
        }]

    def mock_esa_data():
        return [{
            "title": "ESA Galaxy Discovery",
            "description": "A galaxy observed by ESA.",
            "pubDate": "Mon, 12 Oct 2026 10:00:00 GMT",
            "link": "https://example.com/esa"
        }]

    monkeypatch.setattr(
        "app.modules.discovery.service.get_apod_data",
        mock_nasa_data
    )

    monkeypatch.setattr(
        "app.modules.discovery.service.get_esa_data",
        mock_esa_data
    )

    response = client.get("/discover?source=ESA")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["source"] == "ESA"


def test_discoveries_sorted_newest_first(monkeypatch):
    def mock_nasa_data():
        return [
            {
                "title": "Older Discovery",
                "explanation": "An older discovery.",
                "date": "2026-10-01"
            },
            {
                "title": "Newer Discovery",
                "explanation": "A newer discovery.",
                "date": "2026-11-03"
            }
        ]

    def mock_esa_data():
        return []

    monkeypatch.setattr(
        "app.modules.discovery.service.get_apod_data",
        mock_nasa_data
    )

    monkeypatch.setattr(
        "app.modules.discovery.service.get_esa_data",
        mock_esa_data
    )

    response = client.get("/discover")

    assert response.status_code == 200

    discoveries = response.json()

    assert discoveries[0]["title"] == "Newer Discovery"
    assert discoveries[1]["title"] == "Older Discovery"



def test_discovery_page_parameter_is_forwarded(monkeypatch):
    calls = []

    def mock_library(page=1, page_size=12, query="astronomy", media_type="image,video"):
        calls.append((page, page_size, query, media_type))
        return [{
            "data": [{
                "nasa_id": f"NASA-{page}",
                "title": f"NASA library page {page}",
                "description": "A space observation.",
                "date_created": "2026-12-01T00:00:00Z",
                "media_type": "image",
            }],
            "links": [{"rel": "preview", "href": "https://example.com/preview.jpg"}],
        }]

    monkeypatch.setattr(
        "app.modules.discovery.service.get_nasa_library_data",
        mock_library,
    )
    response = client.get("/discover?limit=1&page=3&feed=true")

    assert response.status_code == 200
    assert calls == [(3, 1, "astronomy", "image"), (3, 2, "astronomy", "video")]
    assert response.json()[0]["id"] == "nasa-library-NASA-3"


def test_nasa_article_is_normalized_as_article():
    from app.modules.discovery.service import normalize_nasa_article

    article = normalize_nasa_article({
        "title": "New NASA research",
        "description": "<p>New <strong>research</strong> update.</p>",
        "link": "https://www.nasa.gov/example",
        "pubDate": "Mon, 07 Dec 2026 10:00:00 GMT",
    })

    assert article.media_type == "article"
    assert article.source_url == "https://www.nasa.gov/example"
    assert "research update" in article.description



def test_personalized_feed_passes_interest_query_to_nasa(monkeypatch):
    calls = []

    def mock_library(page=1, page_size=12, query="astronomy", media_type="image,video"):
        calls.append((query, media_type))
        return [{
            "data": [{
                "nasa_id": "BLACKHOLE-01",
                "title": "A black hole observation",
                "description": "A distant black hole.",
                "date_created": "2026-12-01T00:00:00Z",
                "media_type": "image",
            }],
            "links": [{"rel": "preview", "href": "https://example.com/black-hole.jpg"}],
        }]

    monkeypatch.setattr(
        "app.modules.discovery.service.get_nasa_library_data",
        mock_library,
    )
    response = client.get("/discover?limit=1&page=2&feed=true&interests=black-holes")

    assert response.status_code == 200
    assert calls == [("black holes", "image"), ("black holes", "video")]
    assert response.json()[0]["title"] == "A black hole observation"


def test_nasa_article_thumbnail_is_preserved():
    from app.modules.discovery.service import normalize_nasa_article

    article = normalize_nasa_article({
        "title": "A NASA science update",
        "description": "A new astronomy result.",
        "link": "https://www.nasa.gov/example",
        "image_url": "https://example.com/article.jpg",
    })

    assert article.media_type == "article"
    assert article.image_url == "https://example.com/article.jpg"



def test_video_media_is_requested_separately(monkeypatch):
    calls = []

    def mock_library(page=1, page_size=12, query="astronomy", media_type="image,video"):
        calls.append(media_type)
        return [{
            "data": [{
                "nasa_id": media_type.upper(),
                "title": "NASA video asset" if media_type == "video" else "NASA image asset",
                "description": "An astronomy media item.",
                "date_created": "2026-12-01T00:00:00Z",
                "media_type": media_type,
            }],
            "links": [{"rel": "preview", "href": "https://example.com/preview.jpg"}],
        }]

    monkeypatch.setattr(
        "app.modules.discovery.service.get_nasa_library_data",
        mock_library,
    )
    from app.modules.discovery.service import get_discoveries
    items = get_discoveries(limit=6, page=2)

    assert "video" in calls
    assert any(item.media_type == "video" for item in items)
