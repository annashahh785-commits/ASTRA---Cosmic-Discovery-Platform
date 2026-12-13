from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.connection import Base, get_db
from app.main import app
from app.modules.discovery.models import Discovery


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_db():
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def seed_discovery(client, discovery_id="a" * 64, source="ESA", title="A galaxy observed"):
    session_gen = app.dependency_overrides[get_db]()
    session = next(session_gen)
    session.add(Discovery(
        id=discovery_id,
        title=title,
        description="A test discovery",
        image_url="https://example.com/galaxy.jpg",
        source=source,
        published_date=date(2026, 12, 1),
        source_url="https://example.com/galaxy",
    ))
    session.commit()
    session.close()


def test_feed_returns_pagination_and_like_state(client):
    seed_discovery(client)
    response = client.get("/discover/feed?limit=1&client_id=browser-123456")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["has_more"] is False
    assert body["items"][0]["title"] == "A galaxy observed"
    assert body["items"][0]["liked"] is False


def test_feed_paginates_and_filters_sources(client):
    seed_discovery(client, "a" * 64, "ESA", "ESA galaxy")
    seed_discovery(client, "b" * 64, "NASA", "NASA nebula")

    page = client.get("/discover/feed?limit=1&offset=0&source=all")
    assert page.status_code == 200
    assert page.json()["total"] == 2
    assert page.json()["has_more"] is True

    nasa = client.get("/discover/feed?source=NASA")
    assert nasa.status_code == 200
    assert nasa.json()["total"] == 1
    assert nasa.json()["items"][0]["source"] == "NASA"


def test_like_is_idempotent_and_persists_in_feed(client):
    seed_discovery(client)
    payload = {"client_id": "browser-123456"}
    discovery_id = "a" * 64

    liked = client.put(f"/discover/{discovery_id}/like", json=payload)
    assert liked.status_code == 200
    assert liked.json()["like_count"] == 1
    assert client.put(f"/discover/{discovery_id}/like", json=payload).json()["like_count"] == 1

    feed = client.get("/discover/feed?client_id=browser-123456")
    assert feed.json()["items"][0]["liked"] is True
    assert feed.json()["items"][0]["like_count"] == 1

    unliked = client.request("DELETE", f"/discover/{discovery_id}/like", json=payload)
    assert unliked.status_code == 200
    assert unliked.json()["like_count"] == 0


def test_like_unknown_discovery_returns_404(client):
    response = client.put(f"/discover/{'z' * 64}/like", json={"client_id": "browser-123456"})
    assert response.status_code == 404


def test_refresh_upserts_nasa_and_esa_without_duplicates(client, monkeypatch):
    from app.modules.discovery import feed_service

    monkeypatch.setattr(feed_service, "get_apod_data", lambda: [{
        "title": "NASA test nebula",
        "explanation": "A test observation.",
        "url": "https://nasa.example/nebula",
        "hdurl": "https://nasa.example/nebula.jpg",
        "date": "2026-12-10",
    }])
    monkeypatch.setattr(feed_service, "get_esa_data", lambda: [{
        "title": "ESA test galaxy",
        "description": "A test galaxy observation.",
        "link": "https://esa.example/galaxy",
        "pubDate": "Thu, 10 Dec 2026 12:00:00 GMT",
        "image_url": "https://esa.example/galaxy.jpg",
    }])

    first = client.post("/discover/refresh")
    assert first.status_code == 200
    assert first.json()["inserted"] == 2
    assert first.json()["updated"] == 0

    second = client.post("/discover/refresh")
    assert second.status_code == 200
    assert second.json()["inserted"] == 0
    assert second.json()["updated"] == 2

    feed = client.get("/discover/feed?limit=10")
    assert feed.status_code == 200
    assert feed.json()["total"] == 2
    assert {item["source"] for item in feed.json()["items"]} == {"NASA", "ESA"}


def test_refresh_skips_malformed_record_but_keeps_valid_records(client, monkeypatch):
    from app.modules.discovery import feed_service

    monkeypatch.setattr(feed_service, "get_apod_data", lambda: [
        {"title": "Bad date", "date": "not-a-date", "url": "https://nasa.example/bad"},
        {"title": "Good date", "date": "2026-12-12", "url": "https://nasa.example/good"},
    ])
    monkeypatch.setattr(feed_service, "get_esa_data", lambda: [])
    response = client.post("/discover/refresh")
    assert response.status_code == 200
    assert response.json()["fetched"] == 1
    assert response.json()["inserted"] == 1


def test_refresh_provider_failure_does_not_remove_cached_items(client, monkeypatch):
    from app.modules.discovery import feed_service

    seed_discovery(client)
    def unavailable():
        raise RuntimeError("provider offline")
    monkeypatch.setattr(feed_service, "get_apod_data", unavailable)
    monkeypatch.setattr(feed_service, "get_esa_data", unavailable)

    response = client.post("/discover/refresh")
    assert response.status_code == 200
    assert response.json()["fetched"] == 0
    assert client.get("/discover/feed").json()["total"] == 1


def test_refresh_when_both_providers_fail_without_cache_returns_503(client, monkeypatch):
    from app.modules.discovery import feed_service

    def unavailable():
        raise RuntimeError("provider offline")
    monkeypatch.setattr(feed_service, "get_apod_data", unavailable)
    monkeypatch.setattr(feed_service, "get_esa_data", unavailable)
    response = client.post("/discover/refresh")
    assert response.status_code == 503
    assert response.json()["detail"] == "Astronomical discoveries are temporarily unavailable."


def test_invalid_feed_parameters_are_rejected(client):
    assert client.get("/discover/feed?limit=0").status_code == 422
    assert client.get("/discover/feed?source=unknown").status_code == 422
    assert client.get("/discover/feed?client_id=x").status_code == 422
