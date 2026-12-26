import requests
from fastapi.testclient import TestClient

from app import main as main_module


client = TestClient(main_module.app)


def test_events_returns_502_when_provider_fails_without_cached_data(monkeypatch):
    main_module._events_cache.update({"expires": 0, "items": []})

    def fail_request(*args, **kwargs):
        raise requests.RequestException("Provider unavailable")

    monkeypatch.setattr(main_module.requests, "get", fail_request)

    response = client.get("/events?refresh=true")

    assert response.status_code == 502
    assert response.json() == {
        "detail": "The live astronomy calendar is temporarily unavailable."
    }


def test_events_returns_stale_cache_when_provider_fails(monkeypatch):
    cached_event = {"name": "Meteor shower"}
    main_module._events_cache.update(
        {"expires": 0, "items": [cached_event]}
    )

    def fail_request(*args, **kwargs):
        raise requests.RequestException("Provider unavailable")

    monkeypatch.setattr(main_module.requests, "get", fail_request)

    response = client.get("/events?refresh=true")

    assert response.status_code == 200
    assert response.json()["events"] == [cached_event]
    assert response.json()["source"] == "Astrovents"
    assert response.json()["stale"] is True
