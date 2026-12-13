from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.connection import Base, get_db
from app.main import app
from app.modules.discovery.models import Discovery, DiscoveryLike


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_db():
        session = TestingSession()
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


def seed_discovery(client):
    # Seed through the test database dependency, without calling external providers.
    override = app.dependency_overrides[get_db]
    session = next(override())
    session.add(Discovery(
        id="a" * 64,
        title="A galaxy observed",
        description="A test discovery",
        image_url="https://example.com/galaxy.jpg",
        source="ESA",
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


def test_like_is_idempotent_and_persists_in_feed(client):
    seed_discovery(client)
    payload = {"client_id": "browser-123456"}

    liked = client.put(f"/discover/{'a' * 64}/like", json=payload)
    assert liked.status_code == 200
    assert liked.json()["like_count"] == 1

    liked_again = client.put(f"/discover/{'a' * 64}/like", json=payload)
    assert liked_again.json()["like_count"] == 1

    feed = client.get("/discover/feed?client_id=browser-123456")
    assert feed.json()["items"][0]["liked"] is True
    assert feed.json()["items"][0]["like_count"] == 1

    unliked = client.request("DELETE", f"/discover/{'a' * 64}/like", json=payload)
    assert unliked.status_code == 200
    assert unliked.json()["like_count"] == 0
def test_refresh_upserts_nasa_and_esa_without_duplicates(client, monkeypatch):
    from app.modules.discovery import feed_service

    monkeypatch.setattr(feed_service, "get_apod_data", lambda: [{
        "title": "NASA test nebula",
        "explanation": "A test observation.",
        "url": "https://nasa.example/nebula",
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
