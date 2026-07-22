"""M2: event write support, read-only gating, and multi-account."""

from __future__ import annotations

import time
from datetime import timedelta

from homeassistant.components.application_credentials import (
    ClientCredential,
    async_import_client_credential,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.kale.const import DOMAIN

CAL_BASE = "https://www.googleapis.com/calendar/v3"
SCOPE = "https://www.googleapis.com/auth/calendar"


def _entry(unique_id: str = "primary", title: str = "alex@example.com") -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id=unique_id,
        title=title,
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


async def _setup_creds(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "application_credentials", {})
    await async_import_client_credential(
        hass, DOMAIN, ClientCredential("client-id", "client-secret")
    )


def _cal_list(access_role: str = "owner", summary: str = "Personal") -> dict:
    return {
        "items": [
            {"id": "primary", "summary": summary, "accessRole": access_role, "primary": True}
        ]
    }


async def test_create_event_writes_to_google(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Writable calendar gets create/delete features; create POSTs to Google."""
    await _setup_creds(hass)
    aioclient_mock.get(f"{CAL_BASE}/users/me/calendarList", json=_cal_list("owner"))
    aioclient_mock.get(
        f"{CAL_BASE}/calendars/primary/events", json={"nextSyncToken": "t1", "items": []}
    )
    aioclient_mock.post(f"{CAL_BASE}/calendars/primary/events", json={"id": "new1"})

    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entity_id = hass.states.async_all("calendar")[0].entity_id
    # Writable -> CREATE_EVENT | DELETE_EVENT features exposed.
    assert hass.states.get(entity_id).attributes.get("supported_features", 0) != 0

    start = dt_util.now() + timedelta(hours=3)
    end = start + timedelta(hours=1)
    await hass.services.async_call(
        "calendar",
        "create_event",
        {
            "entity_id": entity_id,
            "summary": "New meeting",
            "start_date_time": start.isoformat(),
            "end_date_time": end.isoformat(),
        },
        blocking=True,
    )

    posts = [c for c in aioclient_mock.mock_calls if str(c[0]).upper() == "POST"]
    assert posts, "expected a POST to create the event on Google"
    assert "calendars/primary/events" in str(posts[0][1])


async def test_read_only_calendar_has_no_write_features(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A reader-role calendar exposes no create/delete features."""
    await _setup_creds(hass)
    aioclient_mock.get(
        f"{CAL_BASE}/users/me/calendarList", json=_cal_list("reader", "Holidays")
    )
    aioclient_mock.get(
        f"{CAL_BASE}/calendars/primary/events", json={"nextSyncToken": "t1", "items": []}
    )

    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entity_id = hass.states.async_all("calendar")[0].entity_id
    assert hass.states.get(entity_id).attributes.get("supported_features", 0) == 0


async def test_multiple_accounts(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Two config entries (two accounts) each produce their own calendar entity."""
    await _setup_creds(hass)
    aioclient_mock.get(f"{CAL_BASE}/users/me/calendarList", json=_cal_list("owner"))
    aioclient_mock.get(
        f"{CAL_BASE}/calendars/primary/events", json={"nextSyncToken": "t1", "items": []}
    )

    account_a = _entry(unique_id="account-a", title="Personal")
    account_b = _entry(unique_id="account-b", title="Work")
    account_a.add_to_hass(hass)
    account_b.add_to_hass(hass)
    # Setting up the first entry loads the integration and any pending entries.
    await hass.config_entries.async_setup(account_a.entry_id)
    await hass.async_block_till_done()
    if account_b.state is not ConfigEntryState.LOADED:
        await hass.config_entries.async_setup(account_b.entry_id)
        await hass.async_block_till_done()

    assert account_a.state is ConfigEntryState.LOADED
    assert account_b.state is ConfigEntryState.LOADED
    states = hass.states.async_all("calendar")
    assert len(states) == 2, states
    assert len({s.entity_id for s in states}) == 2
