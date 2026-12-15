from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import chat as chat_route
from app.modules.mystery.service import InvestigationServiceError


def test_chat_does_not_expose_internal_provider_error(monkeypatch):
    secret_like_detail = "provider failed: token=do-not-leak"

    def fail_investigation(*args, **kwargs):
        raise InvestigationServiceError(secret_like_detail)

    monkeypatch.setattr(chat_route, "investigate", fail_investigation)
    response = TestClient(app).post(
        "/chat",
        json={"question": "Explain a black hole"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "The AI investigation service is temporarily unavailable. Please try again shortly."
    )
    assert "do-not-leak" not in response.text


def test_chat_request_rejects_oversized_conversation_history():
    response = TestClient(app).post(
        "/chat",
        json={
            "question": "Explain a black hole",
            "conversation_history": [
                {"role": "user", "content": f"message {index}"}
                for index in range(13)
            ],
        },
    )

    assert response.status_code == 422
