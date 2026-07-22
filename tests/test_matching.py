"""Unit tests for the pure event-vs-filter matching logic."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from gcal_sync.model import Event

from custom_components.kale.matching import event_matches
from custom_components.kale.models import FilteredCalendar, Match


def _timed(
    summary: str = "Standup",
    dur_min: int = 30,
    transparency: str = "opaque",
    status: str = "confirmed",
    my_response: str | None = None,
) -> Event:
    start = datetime(2026, 7, 22, 9, 0, tzinfo=timezone.utc)
    end = start + timedelta(minutes=dur_min)
    data: dict = {
        "id": "e1",
        "iCalUID": "e1@g",
        "summary": summary,
        "start": {"dateTime": start.isoformat()},
        "end": {"dateTime": end.isoformat()},
        "transparency": transparency,
        "status": status,
    }
    if my_response is not None:
        data["attendees"] = [{"email": "me@x", "self": True, "responseStatus": my_response}]
    return Event.model_validate(data)


def _all_day(summary: str = "Bin day") -> Event:
    return Event.model_validate(
        {
            "id": "a1",
            "iCalUID": "a1@g",
            "summary": summary,
            "start": {"date": "2026-07-22"},
            "end": {"date": "2026-07-23"},
        }
    )


def _fc(**match_kwargs) -> FilteredCalendar:
    return FilteredCalendar(id="f1", name="Test", match=Match(**match_kwargs))


def test_empty_filter_matches_everything():
    assert event_matches(_fc(), _timed())
    assert event_matches(_fc(), _all_day())


def test_title_substring_case_insensitive():
    assert event_matches(_fc(title_contains="stand"), _timed("Standup"))
    assert event_matches(_fc(title_contains="STAND"), _timed("Standup"))
    assert not event_matches(_fc(title_contains="review"), _timed("Standup"))


def test_title_regex():
    assert event_matches(_fc(title_contains=r"\bmeeting\b", is_regex=True), _timed("Team meeting"))
    assert not event_matches(_fc(title_contains=r"^sync$", is_regex=True), _timed("Team sync up"))


def test_invalid_regex_does_not_match_and_does_not_raise():
    assert not event_matches(_fc(title_contains="[unclosed", is_regex=True), _timed("anything"))


def test_event_type():
    assert not event_matches(_fc(event_type="timed"), _all_day())
    assert event_matches(_fc(event_type="timed"), _timed())
    assert not event_matches(_fc(event_type="all_day"), _timed())
    assert event_matches(_fc(event_type="all_day"), _all_day())


def test_busy_only():
    assert event_matches(_fc(busy_only=True), _timed(transparency="opaque"))
    assert not event_matches(_fc(busy_only=True), _timed(transparency="transparent"))


def test_status():
    assert event_matches(_fc(status=["confirmed"]), _timed(status="confirmed"))
    assert not event_matches(_fc(status=["confirmed"]), _timed(status="tentative"))


def test_my_response():
    assert event_matches(_fc(my_response=["accepted"]), _timed(my_response="accepted"))
    assert not event_matches(_fc(my_response=["accepted"]), _timed(my_response="declined"))
    # A filter on RSVP excludes events with no attendees (no RSVP to check).
    assert not event_matches(_fc(my_response=["accepted"]), _timed(my_response=None))


def test_min_duration():
    assert not event_matches(_fc(min_duration_minutes=45), _timed(dur_min=30))
    assert event_matches(_fc(min_duration_minutes=15), _timed(dur_min=30))


def test_combined_filters():
    fc = _fc(
        title_contains="meeting",
        event_type="timed",
        busy_only=True,
        my_response=["accepted"],
    )
    assert event_matches(fc, _timed("Client meeting", my_response="accepted"))
    assert not event_matches(fc, _timed("Client meeting", my_response="declined"))
    assert not event_matches(fc, _timed("Standup", my_response="accepted"))
