"""M3: a filtered calendar appears as an entity and contains only matches."""

from __future__ import annotations

import time
from datetime import timedelta

from homeassistant.components.application_credentials import (
    ClientCredential,
    async_import_client_credential,
)
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.kale.const import DOMAIN
from custom_components.kale.models import FilteredCalendar, FilteredCalendarStore, Match

CAL_BASE = "https://www.googleapis.com/calendar/v3"
SCOPE = "https://www.googleapis.com/auth/calendar"


def _entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id="primary",
        title="alex@example.com",
        data={
            "auth_implementation": DOMAIN,
            "token": {
                "access_token": "mock-access-token",
                "refresh_token": "mock-refresh-token",
                "scope": SCOPE,
                "token_type": "Bearer",
                "expires_in": 3600,
                "expires_at": time.time() + 3600,
            },
        },
        options={"calendar_access": "read_write"},
    )


async def test_filtered_calendar_contains_only_matching_events(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A 'meeting' filter surfaces a calendar entity holding only meeting events."""
    assert await async_setup_component(hass, "application_credentials", {})
    await async_import_client_credential(
        hass, DOMAIN, ClientCredential("client-id", "client-secret")
    )

    # Seed a filtered calendar before setup so it's loaded into the domain data.
    await FilteredCalendarStore(hass).async_save(
        [
            FilteredCalendar(
                id="f1",
                name="Work meetings",
                calendars=["all"],
                match=Match(title_contains="meeting"),
            )
        ]
    )

    now = dt_util.now()
    ev1 = now + timedelta(hours=2)  # matches
    ev2 = now + timedelta(hours=4)  # does not match
    aioclient_mock.get(
        f"{CAL_BASE}/users/me/calendarList",
        json={"items": [{"id": "primary", "summary": "Work", "accessRole": "owner", "primary": True}]},
    )
    aioclient_mock.get(
        f"{CAL_BASE}/calendars/primary/events",
        json={
            "nextSyncToken": "t1",
            "items": [
                {
                    "id": "e1",
                    "iCalUID": "e1@g",
                    "summary": "Client meeting",
                    "status": "confirmed",
                    "start": {"dateTime": ev1.isoformat()},
                    "end": {"dateTime": (ev1 + timedelta(hours=1)).isoformat()},
                },
                {
                    "id": "e2",
                    "iCalUID": "e2@g",
                    "summary": "Lunch",
                    "status": "confirmed",
                    "start": {"dateTime": ev2.isoformat()},
                    "end": {"dateTime": (ev2 + timedelta(hours=1)).isoformat()},
                },
            ],
        },
    )

    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # The filtered calendar entity exists.
    assert hass.states.get("calendar.kale_work_meetings") is not None

    # get_events returns ONLY the matching event.
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": "calendar.kale_work_meetings",
            "start_date_time": (now - timedelta(hours=1)).isoformat(),
            "end_date_time": (now + timedelta(days=1)).isoformat(),
        },
        blocking=True,
        return_response=True,
    )
    events = result["calendar.kale_work_meetings"]["events"]
    assert len(events) == 1, events
    assert events[0]["summary"] == "Client meeting"
