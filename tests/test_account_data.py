"""Ownership and validation tests for authenticated account data APIs."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.security import hash_password, hash_token
from app.database import Base, get_db
import app.models  # noqa: F401
from app.main import app
from app.models.account import User, UserSession


@pytest.fixture
def account_clients(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setenv("ASTRA_ALLOWED_ORIGINS", "http://testserver")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")

    clients = []
    with TestClient(app) as first, TestClient(app) as second:
        db = TestingSessionLocal()
        for email, token in [
            ("first@example.com", "first-session-token"),
            ("second@example.com", "second-session-token"),
        ]:
            user = User(
                email=email,
                password_hash=hash_password("test-account-password-123"),
                account_status="active",
                email_verified_at=datetime.now(timezone.utc),
            )
            db.add(user)
            db.flush()
            db.add(UserSession(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=datetime.now(timezone.utc) + timedelta(days=1),
            ))
            clients.append((user.id, token))
        db.commit()
        db.close()

        for client, (_, token) in zip((first, second), clients):
            client.cookies.set("astra_session", token)
            csrf = "test-csrf-token-" + uuid.uuid4().hex
            client.cookies.set("astra_csrf", csrf)
            client.headers.update({"Origin": "http://testserver", "X-CSRF-Token": csrf})

        yield first, second

    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_saved_discovery_and_event_are_private_to_owner(account_clients):
    first, second = account_clients
    saved = first.post(
        "/account/discoveries",
        json={
            "source": "NASA",
            "source_url": "https://apod.nasa.gov/apod/ap260101.html",
            "title": "A nebula",
            "snapshot": {"date": "2026-01-01"},
        },
    )
    assert saved.status_code == 201
    discovery_id = saved.json()["item"]["id"]
    assert len(first.get("/account/discoveries").json()["items"]) == 1
    assert second.get("/account/discoveries").json()["items"] == []
    assert second.delete(f"/account/discoveries/{discovery_id}").status_code == 404

    event = first.post(
        "/account/events",
        json={
            "event_key": "meteor-shower-2027",
            "event_name": "Meteor shower",
            "starts_at": "2027-08-12T21:00:00Z",
        },
    )
    assert event.status_code == 201
    assert len(first.get("/account/events").json()["items"]) == 1
    assert second.get("/account/events").json()["items"] == []


def test_conversations_messages_and_preferences_are_owner_scoped(account_clients):
    first, second = account_clients
    created = first.post("/account/conversations", json={"title": "Black holes"})
    assert created.status_code == 201
    conversation_id = created.json()["id"]

    added = first.post(
        f"/account/conversations/{conversation_id}/messages",
        json={"role": "user", "content": "Explain the event horizon."},
    )
    assert added.status_code == 201
    detail = first.get(f"/account/conversations/{conversation_id}")
    assert detail.status_code == 200
    assert detail.json()["messages"][0]["content"] == "Explain the event horizon."
    assert second.get(f"/account/conversations/{conversation_id}").status_code == 404
    assert second.post(
        f"/account/conversations/{conversation_id}/messages",
        json={"role": "assistant", "content": "Private response"},
    ).status_code == 404

    updated = first.put(
        "/account/preferences",
        json={"settings": {"language": "en", "interests": ["galaxies", "exoplanets"]}},
    )
    assert updated.status_code == 200
    assert first.get("/account/preferences").json()["settings"]["language"] == "en"
    assert second.get("/account/preferences").json()["settings"] == {}


def test_discovery_url_and_preferences_are_validated(account_clients):
    first, _ = account_clients
    invalid = first.post(
        "/account/discoveries",
        json={
            "source": "NASA",
            "source_url": "https://example.com/fake-nasa-item",
            "title": "Not NASA",
        },
    )
    assert invalid.status_code == 422

    invalid_preferences = first.put(
        "/account/preferences",
        json={"settings": {"admin": True}},
    )
    assert invalid_preferences.status_code == 422


def test_mutations_reject_untrusted_origin(account_clients):
    first, _ = account_clients
    response = first.post(
        "/account/conversations",
        headers={"Origin": "https://untrusted.example"},
        json={"title": "Blocked"},
    )
    assert response.status_code == 403



def test_privacy_export_contains_user_data_but_not_credentials(account_clients):
    first, _ = account_clients
    first.post(
        "/account/discoveries",
        json={
            "source": "NASA",
            "source_url": "https://apod.nasa.gov/apod/ap260101.html",
            "title": "A nebula",
        },
    )
    exported = first.get("/account/privacy/export")
    assert exported.status_code == 200
    assert exported.headers["cache-control"] == "no-store"
    payload = exported.json()
    assert payload["account"]["email"] == "first@example.com"
    assert payload["saved_discoveries"][0]["title"] == "A nebula"
    assert "password_hash" not in str(payload)
    assert "astra_session" not in str(payload)


def test_account_deletion_requires_reauthentication_and_removes_access(account_clients):
    first, second = account_clients
    denied = first.post(
        "/account/delete",
        json={"password": "wrong-password", "confirmation": "DELETE MY ACCOUNT"},
    )
    assert denied.status_code == 403
    assert first.get("/auth/me").status_code == 200

    deleted = first.post(
        "/account/delete",
        json={
            "password": "test-account-password-123",
            "confirmation": "DELETE MY ACCOUNT",
        },
    )
    assert deleted.status_code == 204
    assert first.get("/auth/me").status_code == 401
    assert second.get("/auth/me").status_code == 200
