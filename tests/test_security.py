from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_security_headers_are_present():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert "max-age=31536000" in response.headers["strict-transport-security"]


def test_chat_rejects_oversized_content_length():
    response = client.post(
        "/chat", content=b"x" * 66000,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json()["detail"] == "Request body is too large."


def test_chat_validates_question_length():
    response = client.post("/chat", json={"question": "x" * 1001})
    assert response.status_code == 422

def test_chat_provider_exception_is_redacted_from_public_response(monkeypatch):
    from app.api.routes import chat as chat_route
    from app.modules.mystery.service import InvestigationServiceError

    def fail(_question):
        raise InvestigationServiceError("provider-secret-value")

    monkeypatch.setattr(chat_route, "investigate", fail)
    response = client.post("/chat", json={"question": "Explain a black hole."})

    assert response.status_code == 503
    payload = response.json()
    assert "provider-secret-value" not in response.text
    assert "diagnostic" not in payload["detail"]
    assert payload["detail"]["message"] == (
        "The AI investigation service is temporarily unavailable."
    )
    assert payload["detail"]["request_id"]


def test_cors_is_explicit_and_does_not_allow_credentials():
    response = client.options(
        "/chat",
        headers={
            "Origin": "http://localhost:8765",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:8765"
    assert "access-control-allow-credentials" not in response.headers


def test_validation_errors_do_not_echo_submitted_values():
    sensitive_value = "SENSITIVE-USER-CONTENT-" * 60
    response = client.post("/chat", json={"question": sensitive_value})
    assert response.status_code == 422
    assert sensitive_value not in response.text


def test_cors_rejects_wildcard_and_untrusted_origins(monkeypatch):
    from app.main import get_allowed_origins

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("VERCEL_URL", raising=False)
    monkeypatch.setenv(
        "ASTRA_ALLOWED_ORIGINS",
        "*,http://untrusted.example",
    )
    assert get_allowed_origins() == []


def test_vercel_allows_only_the_exact_deployment_origin(monkeypatch):
    from app.main import get_allowed_origins

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_URL", "astra-preview-123.vercel.app")
    monkeypatch.delenv("ASTRA_ALLOWED_ORIGINS", raising=False)
    assert get_allowed_origins() == ["https://astra-preview-123.vercel.app"]
