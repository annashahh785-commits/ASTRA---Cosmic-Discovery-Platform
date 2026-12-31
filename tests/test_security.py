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
