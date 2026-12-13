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
