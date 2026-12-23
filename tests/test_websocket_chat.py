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
            websocket.send_json({"question": "Explain black holes"})
            first = websocket.receive_json()

            websocket.send_json({"question": "Explain neutron stars"})
            second = websocket.receive_json()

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
