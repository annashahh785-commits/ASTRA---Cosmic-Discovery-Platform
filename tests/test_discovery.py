
from fastapi.testclient import TestClient
import pytest
from app.main import app
from app.modules.discovery import service

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolate_external_discovery_sources(monkeypatch):
    monkeypatch.setattr(service, "fetch_rss_source", lambda source: [])
    monkeypatch.setattr(service, "fetch_spaceflight_news", lambda: [])
    service.clear_discovery_cache()
    yield
    service.clear_discovery_cache()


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




def test_paginated_discovery_response_and_search(monkeypatch):
    monkeypatch.setattr("app.modules.discovery.service.get_apod_data", lambda: [
        {"title": "Artemis lunar mission", "explanation": "NASA mission update.", "date": "2026-12-20", "url": "https://example.com/artemis"}
    ])
    monkeypatch.setattr("app.modules.discovery.service.get_esa_data", lambda: [])
    response = client.get("/discover?offset=0&limit=1&q=Artemis")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["has_more"] is False
    assert payload["items"][0]["title"] == "Artemis lunar mission"


def test_discovery_category_filter(monkeypatch):
    monkeypatch.setattr("app.modules.discovery.service.get_apod_data", lambda: [
        {"title": "Artemis lunar mission", "explanation": "NASA mission update.", "date": "2026-12-20", "url": "https://example.com/artemis"}
    ])
    monkeypatch.setattr("app.modules.discovery.service.get_esa_data", lambda: [])
    response = client.get("/discover?offset=0&category=solar-system")
    assert response.status_code == 200
    assert response.json()["items"][0]["category"] == "solar-system"
