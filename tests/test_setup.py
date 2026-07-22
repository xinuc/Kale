"""End-to-end: set up the entry with a mocked Google API and read events back."""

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

CAL_BASE = "https://www.googleapis.com/calendar/v3"
SCOPE = "https://www.googleapis.com/auth/calendar"


def _mock_config_entry() -> MockConfigEntry:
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


async def test_setup_creates_calendar_entities_with_events(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Setup entry -> gcal_sync sync -> calendar entity -> get_events works."""
    assert await async_setup_component(hass, "application_credentials", {})
    await async_import_client_credential(
        hass, DOMAIN, ClientCredential("client-id", "client-secret")
    )

    # An event 2h from now so it is always "upcoming" regardless of the clock.
    start = dt_util.now() + timedelta(hours=2)
    end = start + timedelta(hours=1)

    aioclient_mock.get(
        f"{CAL_BASE}/users/me/calendarList",
        json={
            "items": [
                {
                    "id": "primary",
                    "summary": "Personal",
                    "accessRole": "owner",
                    "primary": True,
                }
            ]
        },
    )
    aioclient_mock.get(
        f"{CAL_BASE}/calendars/primary/events",
        json={
            "nextSyncToken": "sync-token-1",
            "items": [
                {
                    "id": "evt1",
                    "iCalUID": "evt1@google.com",
                    "summary": "Standup",
                    "status": "confirmed",
                    "start": {"dateTime": start.isoformat()},
                    "end": {"dateTime": end.isoformat()},
                }
            ],
        },
    )

    entry = _mock_config_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # One calendar entity was created for the "Personal" calendar.
    cal_states = hass.states.async_all("calendar")
    assert len(cal_states) == 1, f"expected 1 calendar entity, got {cal_states}"
    entity_id = cal_states[0].entity_id
    assert cal_states[0].attributes.get("friendly_name", "").endswith("Personal")

    # get_events runs the full pipeline (local timeline -> CalendarEvent).
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": entity_id,
            "start_date_time": (start - timedelta(hours=1)).isoformat(),
            "end_date_time": (end + timedelta(hours=1)).isoformat(),
        },
        blocking=True,
        return_response=True,
    )
    events = result[entity_id]["events"]
    assert len(events) == 1
    assert events[0]["summary"] == "Standup"


async def test_unload_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The entry sets up and unloads cleanly."""
    assert await async_setup_component(hass, "application_credentials", {})
    await async_import_client_credential(
        hass, DOMAIN, ClientCredential("client-id", "client-secret")
    )
    aioclient_mock.get(
        f"{CAL_BASE}/users/me/calendarList",
        json={"items": []},
    )

    entry = _mock_config_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
