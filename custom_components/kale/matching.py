"""Pure event-vs-filter matching (no Home Assistant or I/O dependencies).

This is the core of the "filtered calendar" feature — deliberately isolated and
side-effect-free so it can be exhaustively unit-tested.
"""

from __future__ import annotations

import re

from gcal_sync.model import Event

from .models import FilteredCalendar

_OPAQUE = "opaque"  # transparency value meaning the event blocks time ("busy")


def _is_all_day(event: Event) -> bool:
    """Return True if the event is all-day (a date rather than a datetime)."""
    return event.start.date is not None


def _self_response(event: Event) -> str | None:
    """Return the authenticated user's RSVP for the event, or None."""
    for attendee in event.attendees:
        if attendee.is_self:
            return attendee.response_status
    return None


def event_matches(fc: FilteredCalendar, event: Event) -> bool:
    """Return True if ``event`` passes the filter's match criteria."""
    m = fc.match
    all_day = _is_all_day(event)

    if m.event_type == "timed" and all_day:
        return False
    if m.event_type == "all_day" and not all_day:
        return False

    if m.busy_only and event.transparency != _OPAQUE:
        return False

    if m.title_contains:
        summary = event.summary or ""
        if m.is_regex:
            try:
                if re.search(m.title_contains, summary, re.IGNORECASE) is None:
                    return False
            except re.error:
                return False
        elif m.title_contains.lower() not in summary.lower():
            return False

    if m.status:
        # str-enum members compare equal to their string value.
        if (event.status or "confirmed") not in m.status:
            return False

    if m.my_response:
        response = _self_response(event)
        if response is None or response not in m.my_response:
            return False

    if m.min_duration_minutes:
        duration = event.end.value - event.start.value
        if duration.total_seconds() / 60 < m.min_duration_minutes:
            return False

    return True
