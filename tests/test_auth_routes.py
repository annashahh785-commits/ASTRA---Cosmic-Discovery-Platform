"""Integration tests for the browser account flow using isolated SQLite."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.database.session import get_optional_storage_db
import app.models  # noqa: F401
from app.main import app


@pytest.fixture
def auth_client(monkeypatch):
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
    app.dependency_overrides[get_optional_storage_db] = override_get_db
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "development")
    monkeypatch.setenv("ASTRA_ALLOWED_ORIGINS", "http://localhost")
    monkeypatch.setenv("ASTRA_API_PUBLIC_URL", "https://api.example.test")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "no-reply@example.test")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    monkeypatch.setenv("SESSION_COOKIE_SAMESITE", "lax")

    with TestClient(app, base_url="http://localhost") as client:
        csrf = client.get("/auth/csrf").json()["csrf_token"]
        yield client, csrf

    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def _csrf_headers(token):
    return {"Origin": "http://localhost", "X-CSRF-Token": token}


def test_register_verify_login_me_logout(auth_client, monkeypatch):
    from app.api.routes import auth as auth_routes

    client, csrf = auth_client
    protected = client.get("/", follow_redirects=False)
    assert protected.status_code == 303
    assert protected.headers["location"] == "/account.html?next=index.html"
    sent = {}
    monkeypatch.setattr(
        auth_routes,
        "send_verification_email",
        lambda recipient, token: sent.update(recipient=recipient, token=token),
    )

    response = client.post(
        "/auth/register",
        headers=_csrf_headers(csrf),
        json={
            "email": "Scientist@example.com",
            "password": "a-very-long-unique-passphrase",
            "display_name": "Scientist",
        },
    )
    assert response.status_code == 202
    assert sent["recipient"] == "scientist@example.com"

    verify_page = client.get("/auth/verify-email")
    assert verify_page.status_code == 200
    assert verify_page.headers["cache-control"] == "no-store"
    assert "<script src='/auth-flow.js' defer></script>" in verify_page.text
    assert sent["token"] not in verify_page.text
    assert "<script>" not in verify_page.text

    verify = client.post("/auth/verify-email", json={"token": sent["token"]})
    assert verify.status_code == 200

    login = client.post(
        "/auth/login",
        headers=_csrf_headers(csrf),
        json={"email": "SCIENTIST@example.com", "password": "a-very-long-unique-passphrase"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["display_name"] == "Scientist"
    assert "astra_session" in client.cookies
    assert client.get("/", follow_redirects=False).status_code == 200
    assert client.get("/game.html", follow_redirects=False).status_code == 200
    notifications = client.get("/account/notifications").json()["items"]
    assert any(item["title"] == "Welcome to ASTRA" for item in notifications)
    assert any(item["title"] == "New sign-in to ASTRA" for item in notifications)

    current = client.get("/auth/me")
    assert current.status_code == 200
    assert current.json()["user"]["email"] == "scientist@example.com"

    logout = client.post("/auth/logout", headers=_csrf_headers(csrf))
    assert logout.status_code == 200
    assert client.get("/auth/me").status_code == 401


def test_password_reset_revokes_existing_sessions(auth_client, monkeypatch):
    from app.api.routes import auth as auth_routes

    client, csrf = auth_client
    verification = {}
    monkeypatch.setattr(
        auth_routes,
        "send_verification_email",
        lambda recipient, token: verification.update(token=token),
    )
    client.post(
        "/auth/register",
        headers=_csrf_headers(csrf),
        json={"email": "reset@example.com", "password": "initial-long-passphrase-123"},
    )
    client.post("/auth/verify-email", json={"token": verification["token"]})
    client.post(
        "/auth/login",
        headers=_csrf_headers(csrf),
        json={"email": "reset@example.com", "password": "initial-long-passphrase-123"},
    )
    assert client.get("/auth/me").status_code == 200

    reset = {}
    monkeypatch.setattr(
        auth_routes,
        "send_password_reset_email",
        lambda recipient, token: reset.update(token=token),
    )
    request = client.post(
        "/auth/password-reset/request",
        headers=_csrf_headers(csrf),
        json={"email": "reset@example.com"},
    )
    assert request.status_code == 202
    assert "If an eligible account exists" in request.json()["message"]

    confirm = client.post(
        "/auth/password-reset/confirm",
        json={"token": reset["token"], "new_password": "replacement-long-passphrase-456"},
    )
    assert confirm.status_code == 200
    assert "astra_session" not in client.cookies
    replay = client.post(
        "/auth/password-reset/confirm",
        json={"token": reset["token"], "new_password": "another-long-password-789"},
    )
    assert replay.status_code == 400
    assert client.get("/auth/me").status_code == 401

    refreshed_csrf = client.get("/auth/csrf").json()["csrf_token"]
    new_login = client.post(
        "/auth/login",
        headers=_csrf_headers(refreshed_csrf),
        json={"email": "reset@example.com", "password": "replacement-long-passphrase-456"},
    )
    assert new_login.status_code == 200



def test_registration_requires_csrf_and_allowed_origin(auth_client):
    client, _ = auth_client
    response = client.post(
        "/auth/register",
        headers={"Origin": "https://untrusted.example"},
        json={"email": "blocked@example.com", "password": "a-long-unique-password-123"},
    )
    assert response.status_code == 403



def test_password_reset_request_is_generic_for_unknown_email(auth_client):
    client, csrf = auth_client
    response = client.post(
        "/auth/password-reset/request",
        headers=_csrf_headers(csrf),
        json={"email": "not-registered@example.com"},
    )
    assert response.status_code == 202
    assert response.json()["message"] == "If an eligible account exists, password reset instructions will be sent."



def test_pending_account_verification_resend_requires_password(auth_client, monkeypatch):
    from app.api.routes import auth as auth_routes

    client, csrf = auth_client
    sent = []
    monkeypatch.setattr(
        auth_routes,
        "send_verification_email",
        lambda recipient, token: sent.append((recipient, token)),
    )
    headers = _csrf_headers(csrf)
    client.post(
        "/auth/register",
        headers=headers,
        json={"email": "pending@example.com", "password": "correct-long-passphrase-123"},
    )
    assert len(sent) == 1

    client.post(
        "/auth/register",
        headers=headers,
        json={"email": "pending@example.com", "password": "incorrect-long-passphrase-456"},
    )
    assert len(sent) == 1

    client.post(
        "/auth/register",
        headers=headers,
        json={"email": "pending@example.com", "password": "correct-long-passphrase-123"},
    )
    assert len(sent) == 2
    assert sent[0][1] != sent[1][1]


def test_account_data_is_isolated_between_users(auth_client, monkeypatch):
    from app.api.routes import auth as auth_routes

    owner_client, owner_csrf = auth_client
    issued_tokens = {}
    monkeypatch.setattr(
        auth_routes,
        "send_verification_email",
        lambda recipient, token: issued_tokens.update({recipient: token}),
    )
    owner_headers = _csrf_headers(owner_csrf)
    owner_client.post(
        "/auth/register",
        headers=owner_headers,
        json={"email": "owner@example.com", "password": "owner-long-password-123"},
    )
    owner_client.post(
        "/auth/verify-email",
        json={"token": issued_tokens["owner@example.com"]},
    )
    owner_client.post(
        "/auth/login",
        headers=owner_headers,
        json={"email": "owner@example.com", "password": "owner-long-password-123"},
    )
    saved = owner_client.post(
        "/account/discoveries",
        headers=owner_headers,
        json={
            "source": "NASA",
            "source_url": "https://science.nasa.gov/exoplanets/",
            "title": "Private owner discovery",
            "snapshot": {"note": "owner-only"},
        },
    )
    assert saved.status_code == 201
    discovery_id = saved.json()["item"]["id"]
    conversation = owner_client.post(
        "/account/conversations",
        headers=owner_headers,
        json={"title": "Private owner conversation"},
    )
    assert conversation.status_code == 201
    conversation_id = conversation.json()["id"]

    with TestClient(app, base_url="http://localhost") as other_client:
        other_csrf = other_client.get("/auth/csrf").json()["csrf_token"]
        other_headers = _csrf_headers(other_csrf)
        other_client.post(
            "/auth/register",
            headers=other_headers,
            json={"email": "other@example.com", "password": "other-long-password-456"},
        )
        other_client.post(
            "/auth/verify-email",
            json={"token": issued_tokens["other@example.com"]},
        )
        other_client.post(
            "/auth/login",
            headers=other_headers,
            json={"email": "other@example.com", "password": "other-long-password-456"},
        )

        assert other_client.get("/account/discoveries").json()["items"] == []
        assert other_client.delete(
            f"/account/discoveries/{discovery_id}", headers=other_headers
        ).status_code == 404
        assert other_client.get(
            f"/account/conversations/{conversation_id}"
        ).status_code == 404


def test_security_headers_and_request_size_limit(auth_client):
    client, _ = auth_client
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    private_response = client.get("/auth/me")
    assert private_response.status_code == 401
    assert private_response.headers["cache-control"] == "no-store"

    oversized = client.post(
        "/auth/login",
        content=b"x" * 66000,
        headers={"content-type": "application/json"},
    )
    assert oversized.status_code == 413


def test_invalid_auth_payload_does_not_echo_password(auth_client):
    client, _ = auth_client
    submitted_password = "private-password-value"
    response = client.post(
        "/auth/login",
        json={"email": "not-an-email", "password": submitted_password},
    )
    assert response.status_code == 422
    assert submitted_password not in response.text


def test_production_origin_allowlist_rejects_wildcards_and_plain_http(monkeypatch):
    from app.auth.dependencies import allowed_origins

    monkeypatch.setenv("ASTRA_ENVIRONMENT", "production")
    monkeypatch.setenv(
        "ASTRA_ALLOWED_ORIGINS",
        "*,http://untrusted.example,https://astra.example",
    )
    assert allowed_origins() == {"https://astra.example"}


def test_production_session_cookie_cannot_be_configured_insecure(monkeypatch):
    from app.auth.dependencies import cookie_settings

    monkeypatch.setenv("ASTRA_ENVIRONMENT", "production")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    assert cookie_settings()["secure"] is True


def test_vercel_defaults_to_production_auth_policy(monkeypatch):
    from app.auth.dependencies import allowed_origins, cookie_settings

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("ASTRA_ENVIRONMENT", raising=False)
    monkeypatch.delenv("ASTRA_ALLOWED_ORIGINS", raising=False)
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    assert allowed_origins() == set()
    assert cookie_settings()["secure"] is True


def test_vercel_preview_origin_is_added_exactly(monkeypatch):
    from app.auth.dependencies import allowed_origins

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_URL", "astra-preview-123.vercel.app")
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "production")
    monkeypatch.delenv("ASTRA_ALLOWED_ORIGINS", raising=False)
    assert allowed_origins() == {"https://astra-preview-123.vercel.app"}
