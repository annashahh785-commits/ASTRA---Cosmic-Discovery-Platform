from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app import main as main_module
from app.api.routes import events as events_route
from app.modules.events.service import EventsUnavailableError, parse_ics_calendar


client = TestClient(main_module.app)


def test_events_returns_502_when_provider_fails_without_persisted_data(monkeypatch):
    def fail_fetch():
        raise EventsUnavailableError("provider unavailable")

    monkeypatch.setattr(events_route, "fetch_events", fail_fetch)
    response = client.get("/events?refresh=true")
    assert response.status_code == 502
    assert response.json() == {
        "detail": "The live astronomy calendar is temporarily unavailable."
    }


def test_ics_parser_normalizes_event_and_rejects_unsafe_url():
    tomorrow = datetime.now(timezone.utc).date() + timedelta(days=1)
    start = tomorrow.strftime("%Y%m%d")
    payload = (
        "BEGIN:VCALENDAR\r\n"
        "BEGIN:VEVENT\r\n"
        "DTSTART:" + start + "\r\n"
        "SUMMARY:Visible meteor shower\r\n"
        "DESCRIPTION:Look\\, toward the north\\nUse a dark site\r\n"
        "CATEGORIES:meteor shower, astronomy\r\n"
        "URL:https://example.invalid/event\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    events = parse_ics_calendar(payload)
    assert len(events) == 1
    assert events[0]["name"] == "Visible meteor shower"
    assert events[0]["type"] == "meteor shower"
    assert events[0]["url"].startswith("https://astrovents.com/")
    assert "Look, toward the north" in events[0]["description"]
