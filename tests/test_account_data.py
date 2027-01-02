"""Ownership and validation tests for authenticated account data APIs."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.security import hash_password, hash_token
from app.auth.dependencies import get_optional_db
from app.database import Base, get_db
import app.models  # noqa: F401
from app.main import app
from app.models.account import User, UserSession
from app.models.platform import ContentItem, ContentSource, ContentInteraction, UserInterest


@pytest.fixture
def account_clients(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    from app.api.routes import chat as chat_route
    monkeypatch.setattr(chat_route, "get_session_factory", lambda: TestingSessionLocal)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_optional_db] = override_get_db
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "development")
    monkeypatch.setenv("ASTRA_ALLOWED_ORIGINS", "http://localhost")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")

    clients = []
    with TestClient(app, base_url="http://localhost") as first, TestClient(app, base_url="http://localhost") as second:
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
            client.headers.update({"Origin": "http://localhost", "X-CSRF-Token": csrf})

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

    notifications = first.get("/account/notifications").json()["items"]
    assert {item["title"] for item in notifications} == {"Discovery saved", "Sky event saved"}
    assert second.get("/account/notifications").json()["items"] == []

    unread = first.get("/account/notifications?unread_only=true").json()["items"]
    assert len(unread) == 2
    marked = first.post(f"/account/notifications/{unread[0]['id']}/read")
    assert marked.status_code == 204
    assert len(first.get("/account/notifications?unread_only=true").json()["items"]) == 1
    assert first.post("/account/notifications/read-all").status_code == 204
    assert first.get("/account/notifications?unread_only=true").json()["items"] == []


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

def test_http_chat_persists_only_authenticated_owner_turns(account_clients, monkeypatch):
    from fastapi.testclient import TestClient
    from app.api.routes import chat as chat_route

    first, second = account_clients
    provider_calls = []

    def fake_investigate(question):
        provider_calls.append(question)
        return {
            "answer": f"Evidence-based answer: {question}",
            "sources": [{"organization": "NASA", "title": "APOD", "url": "https://apod.nasa.gov/"}],
            "evidence": [{"content": "A scientific evidence excerpt", "source": "NASA", "url": "https://nasa.gov/"}],
        }

    monkeypatch.setattr(chat_route, "investigate", fake_investigate)

    # Public chat stays available without a session and does not create account data.
    with TestClient(app, base_url="http://localhost") as anonymous:
        public_response = anonymous.post("/chat", json={"question": "Explain black holes"})
    assert public_response.status_code == 200
    assert public_response.json()["answer"] == "Evidence-based answer: Explain black holes"
    assert first.get("/account/conversations").json()["items"] == []

    # A signed-in user gets a conversation automatically on the first HTTP turn.
    saved_response = first.post("/chat", json={"question": "Explain neutron stars"})
    assert saved_response.status_code == 200
    conversations = first.get("/account/conversations").json()["items"]
    assert len(conversations) == 1
    conversation_id = conversations[0]["id"]
    assert saved_response.json()["conversation_id"] == conversation_id
    detail = first.get(f"/account/conversations/{conversation_id}").json()
    assert [item["role"] for item in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][0]["content"] == "Explain neutron stars"
    assert detail["messages"][1]["content"] == "Evidence-based answer: Explain neutron stars"
    assert detail["messages"][1]["sources"][0]["organization"] == "NASA"
    assert detail["messages"][1]["evidence"][0]["source"] == "NASA"

    continued = first.post(
        "/chat",
        json={"question": "How do neutron stars form?", "conversation_id": conversation_id},
    )
    assert continued.status_code == 200
    assert continued.json()["conversation_id"] == conversation_id
    continued_detail = first.get(f"/account/conversations/{conversation_id}").json()
    assert [item["role"] for item in continued_detail["messages"]] == [
        "user", "assistant", "user", "assistant"
    ]

    # Another account cannot append to this conversation; reject before AI work.
    calls_before = list(provider_calls)
    foreign = second.post(
        "/chat",
        json={"question": "Tell me about this private conversation", "conversation_id": conversation_id},
    )
    assert foreign.status_code == 404
    assert provider_calls == calls_before
    assert second.get("/account/conversations").json()["items"] == []


def test_http_chat_rejects_invalid_session_cookie_instead_of_falling_back_to_public(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api.routes import chat as chat_route

    monkeypatch.setattr(
        chat_route,
        "investigate",
        lambda question: {"answer": "Should not run", "sources": [], "evidence": []},
    )
    with TestClient(app, base_url="http://localhost") as client:
        client.cookies.set("astra_session", "invalid-session-cookie")
        response = client.post("/chat", json={"question": "Explain black holes"})
    assert response.status_code == 401




def test_content_interactions_and_interests_are_private_and_validated(account_clients):
    first, second = account_clients
    from sqlalchemy import select
    from app.database import get_db

    # Create a published catalogue item in the same isolated test database.
    override = app.dependency_overrides[get_db]
    db = next(override())
    source = ContentSource(source_key="nasa", display_name="NASA")
    db.add(source)
    db.flush()
    item = ContentItem(
        source_id=source.id,
        external_id="test-galaxy-001",
        canonical_url="https://science.nasa.gov/example/",
        title="Test galaxy",
        summary="A galaxy record for interaction tests.",
        category="astronomy",
        content_status="published",
    )
    db.add(item)
    db.commit()
    content_id = str(item.id)
    db.close()

    liked = first.post(
        f"/account/content/{content_id}/interactions",
        json={"interaction_type": "like"},
    )
    assert liked.status_code == 201
    duplicate_like = first.post(
        f"/account/content/{content_id}/interactions",
        json={"interaction_type": "like"},
    )
    assert duplicate_like.status_code == 200
    assert duplicate_like.json()["already_recorded"] is True

    first.post(f"/account/content/{content_id}/interactions", json={"interaction_type": "view"})
    first.post(f"/account/content/{content_id}/interactions", json={"interaction_type": "view"})
    assert len(first.get("/account/interactions?interaction_type=view").json()["items"]) == 2
    assert second.get("/account/interactions").json()["items"] == []

    saved = first.put(
        "/account/interests",
        json={"interests": [" Galaxies ", "exoplanets", "galaxies"]},
    )
    assert saved.status_code == 200
    assert saved.json()["interests"] == ["galaxies", "exoplanets"]
    assert second.get("/account/interests").json()["interests"] == []



def test_authenticated_websocket_chat_persists_encrypted_account_turns(account_clients, monkeypatch):
    first, second = account_clients
    from app.api.routes import chat as chat_route

    monkeypatch.setattr(
        chat_route,
        "investigate",
        lambda question: {
            "answer": f"WebSocket answer: {question}",
            "sources": [{"organization": "NASA", "title": "Test source", "url": "https://nasa.gov/"}],
            "evidence": [],
        },
    )
    with first.websocket_connect("/ws/chat", headers={"Origin": "http://localhost"}) as websocket:
        websocket.send_json({"request_id": "account-turn-1", "question": "Explain lunar phases"})
        response = websocket.receive_json()
        assert response["type"] == "response"
        assert response["request_id"] == "account-turn-1"
        conversation_id = response["data"]["conversation_id"]
        assert conversation_id

        detail = first.get(f"/account/conversations/{conversation_id}").json()
        assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]
        assert detail["messages"][0]["content"] == "Explain lunar phases"
        assert detail["messages"][1]["content"] == "WebSocket answer: Explain lunar phases"

        # A session revoked after the handshake must not retain socket access.
        from sqlalchemy import select
        from starlette.websockets import WebSocketDisconnect
        from app.database import get_db
        override = app.dependency_overrides[get_db]
        db = next(override())
        session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(first.cookies.get("astra_session"))))
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()
        db.close()

        websocket.send_json({"request_id": "account-turn-2", "question": "Continue after logout"})
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_json()
        assert closed.value.code == 4401

    assert second.get(f"/account/conversations/{conversation_id}").status_code == 404
