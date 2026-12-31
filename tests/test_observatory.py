from fastapi.testclient import TestClient

import ephem
import requests

from app.main import app
from app.modules.observatory.astronomy import _moonset_after_sunset, _next_relevant_sunset, _observer
from app.api.routes import observatory as observatory_routes

client = TestClient(app)


def test_moon_endpoint_returns_scientific_fields():
    response = client.get("/observatory/moon")
    assert response.status_code == 200
    payload = response.json()
    assert 0 <= payload["moon"]["phase_illumination_percent"] <= 100
    assert payload["moon"]["phase_name"]
    assert payload["tonight"]["visibility_screening"] in {
        "unlikely", "challenging", "possible", "favourable", "not a crescent window", "unavailable"
    }
    assert "not a formal" in payload["tonight"]["method"]


def test_moon_calculation_is_cached_for_same_minute(monkeypatch):
    calls = []
    monkeypatch.setattr(
        observatory_routes,
        "moon_snapshot",
        lambda latitude, longitude, timezone_name: calls.append(1) or {"moon": {"phase_name": "Test"}}
    )
    observatory_routes._cached_moon_snapshot.cache_clear()
    first = client.get("/observatory/moon")
    second = client.get("/observatory/moon")
    assert first.status_code == 200
    assert second.status_code == 200
    assert len(calls) == 1
    observatory_routes._cached_moon_snapshot.cache_clear()


def test_moon_rejects_invalid_coordinates():
    assert client.get("/observatory/moon?latitude=91").status_code == 422
    assert client.get("/observatory/moon?longitude=181").status_code == 422
    assert client.get("/observatory/moon?latitude=nan").status_code == 422


def test_moon_rejects_unknown_timezone():
    response = client.get("/observatory/moon?timezone=Not/A_Real_Zone")
    assert response.status_code == 422


def test_crescent_forecast_skips_sunset_before_upcoming_new_moon():
    now = ephem.Date("2027/01/07 06:00:00")
    previous_new = ephem.previous_new_moon(now)
    next_new = ephem.next_new_moon(now)
    observer = _observer(34.0151, 71.5249)

    sunset = _next_relevant_sunset(observer, now, previous_new, next_new)

    assert sunset > next_new
    assert (sunset - next_new) * 24 < 30


def test_moonset_is_not_reported_when_moon_is_below_horizon_at_sunset(monkeypatch):
    class Observer:
        called = False

        def next_setting(self, *args, **kwargs):
            self.called = True
            return ephem.Date("2027/01/02 12:00")

    observer = Observer()
    moon = type("Moon", (), {"alt": -0.01})()
    assert _moonset_after_sunset(observer, moon) is None
    assert observer.called is False


def test_iss_returns_provider_data_and_caches(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"latitude": 1.2, "longitude": 3.4, "altitude": 420, "velocity": 27600, "timestamp": 123}

    calls = []
    monkeypatch.setattr(observatory_routes.requests, "get", lambda *a, **k: calls.append(1) or Response())
    observatory_routes._iss_cache.update({"expires": 0, "payload": None})
    first = client.get("/observatory/iss")
    second = client.get("/observatory/iss")
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["latitude"] == 1.2
    assert second.json()["cached"] is True
    assert len(calls) == 1


def test_iss_provider_failure_returns_stale_cache(monkeypatch):
    observatory_routes._iss_cache.update({
        "expires": 0,
        "payload": {"latitude": 1, "longitude": 2, "altitude_km": 400, "velocity_kmh": 27000}
    })
    monkeypatch.setattr(
        observatory_routes.requests,
        "get",
        lambda *a, **k: (_ for _ in ()).throw(requests.Timeout()),
    )
    response = client.get("/observatory/iss")
    assert response.status_code == 200
    assert response.json()["stale"] is True
    observatory_routes._iss_cache.update({"expires": 0, "payload": None})


def test_iss_provider_failure_without_cache_returns_503(monkeypatch):
    observatory_routes._iss_cache.update({"expires": 0, "payload": None})
    monkeypatch.setattr(
        observatory_routes.requests,
        "get",
        lambda *a, **k: (_ for _ in ()).throw(requests.Timeout()),
    )
    response = client.get("/observatory/iss")
    assert response.status_code == 503


def test_moon_endpoint_includes_next_local_moonrise_and_moonset():
    response = client.get("/observatory/moon?latitude=34.0151&longitude=71.5249&timezone=Asia%2FKarachi")
    assert response.status_code == 200
    moon = response.json()["moon"]
    assert "moonrise_local" in moon
    assert "moonset_local" in moon
    assert moon["moonrise_local"] is None or moon["moonrise_local"].endswith("+05:00")
    assert moon["moonset_local"] is None or moon["moonset_local"].endswith("+05:00")
