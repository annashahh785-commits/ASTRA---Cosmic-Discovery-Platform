from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import chat as chat_route


def test_websocket_chat_handles_multiple_questions(monkeypatch):
    calls = []

    def fake_investigate(question):
        calls.append(question)
        return {
            "answer": f"ASTRA answer: {question}",
            "sources": [],
            "evidence": [],
        }

    monkeypatch.setattr(chat_route, "investigate", fake_investigate)

    with TestClient(app) as client:
        with client.websocket_connect("/ws/chat") as websocket:
            websocket.send_json({"request_id": "turn-001", "question": "Explain black holes"})
            first = websocket.receive_json()
            assert first["request_id"] == "turn-001"

            websocket.send_json({"request_id": "turn-002", "question": "Explain neutron stars"})
            second = websocket.receive_json()
            assert second["request_id"] == "turn-002"

    assert first["type"] == "response"
    assert first["data"]["answer"] == "ASTRA answer: Explain black holes"
    assert second["type"] == "response"
    assert second["data"]["answer"] == "ASTRA answer: Explain neutron stars"
    assert calls == ["Explain black holes", "Explain neutron stars"]


def test_websocket_chat_rejects_invalid_payload_and_stays_connected(monkeypatch):
    monkeypatch.setattr(
        chat_route,
        "investigate",
        lambda question: {
            "answer": "ASTRA response",
            "sources": [],
            "evidence": [],
        },
    )

    with TestClient(app) as client:
        with client.websocket_connect("/ws/chat") as websocket:
            websocket.send_json({"question": "no"})
            error = websocket.receive_json()

            websocket.send_json({"question": "Explain dark matter"})
            response = websocket.receive_json()

    assert error["type"] == "error"
    assert response["type"] == "response"
    assert response["data"]["answer"] == "ASTRA response"


def test_provider_diagnostics_are_not_exposed_to_http_or_websocket_clients(monkeypatch):
    from app.modules.mystery.service import InvestigationServiceError

    def fail_with_secret(question):
        raise InvestigationServiceError("provider-secret-value")

    monkeypatch.setattr(chat_route, "investigate", fail_with_secret)

    with TestClient(app) as client:
        http_response = client.post("/chat", json={"question": "Explain black holes"})
        with client.websocket_connect("/ws/chat") as websocket:
            websocket.send_json({"question": "Explain black holes"})
            ws_response = websocket.receive_json()

    assert http_response.status_code == 503
    assert "provider-secret-value" not in str(http_response.json())
    assert http_response.json()["detail"] == "The AI investigation service is temporarily unavailable."
    assert ws_response["type"] == "error"
    assert "provider-secret-value" not in str(ws_response)


def test_websocket_rejects_untrusted_origin_when_session_cookie_is_present():
    from fastapi import WebSocketDisconnect

    with TestClient(app) as client:
        client.cookies.set("astra_session", "browser-session-cookie")
        try:
            with client.websocket_connect(
                "/ws/chat",
                headers={"origin": "https://untrusted.example"},
            ):
                raise AssertionError("Untrusted cookie-bearing WebSocket was accepted.")
        except WebSocketDisconnect as exc:
            assert exc.code == 4403


def test_websocket_rejects_oversized_message():
    from fastapi import WebSocketDisconnect

    with TestClient(app) as client:
        try:
            with client.websocket_connect("/ws/chat") as websocket:
                websocket.send_text("x" * (64 * 1024 + 1))
                websocket.receive_text()
        except WebSocketDisconnect as exc:
            assert exc.code == 1009


def test_websocket_closes_after_connection_message_limit(monkeypatch):
    from fastapi import WebSocketDisconnect

    monkeypatch.setattr(
        chat_route,
        "investigate",
        lambda question: {
            "answer": "ASTRA response",
            "sources": [],
            "evidence": [],
        },
    )
    with TestClient(app) as client:
        try:
            with client.websocket_connect("/ws/chat") as websocket:
                for index in range(30):
                    websocket.send_json({"question": f"Explain cosmic topic {index}"})
                    assert websocket.receive_json()["type"] == "response"
                websocket.send_json({"question": "One extra question"})
                websocket.receive_text()
        except WebSocketDisconnect as exc:
            assert exc.code == 1008
