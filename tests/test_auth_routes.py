"""Integration tests for the browser account flow using isolated SQLite."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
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
    monkeypatch.setenv("ASTRA_ALLOWED_ORIGINS", "http://testserver")
    monkeypatch.setenv("ASTRA_API_PUBLIC_URL", "https://api.example.test")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "no-reply@example.test")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    monkeypatch.setenv("SESSION_COOKIE_SAMESITE", "lax")

    with TestClient(app) as client:
        csrf = client.get("/auth/csrf").json()["csrf_token"]
        yield client, csrf

    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def _csrf_headers(token):
    return {"Origin": "http://testserver", "X-CSRF-Token": token}


def test_register_verify_login_me_logout(auth_client, monkeypatch):
    from app.api.routes import auth as auth_routes

    client, csrf = auth_client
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

    verify_page = client.get("/auth/verify-email", params={"token": sent["token"]})
    assert verify_page.status_code == 200
    assert verify_page.headers["cache-control"] == "no-store"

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
