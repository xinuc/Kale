"""Event create / update / delete over the Kale WebSocket API."""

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
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.kale.const import DOMAIN

CAL_BASE = "https://www.googleapis.com/calendar/v3"
SCOPE = "https://www.googleapis.com/auth/calendar"

KEY = "primary::primary"


async def _setup(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    access_role: str = "owner",
):
    """Set up one account with a writable 'Work' calendar holding event e1."""
    assert await async_setup_component(hass, "application_credentials", {})
    await async_import_client_credential(
        hass, DOMAIN, ClientCredential("client-id", "client-secret")
    )
    ev1 = dt_util.now() + timedelta(hours=2)
    aioclient_mock.get(
        f"{CAL_BASE}/users/me/calendarList",
        json={
            "items": [
                {
                    "id": "primary",
                    "summary": "Work",
                    "accessRole": access_role,
                    "primary": True,
                }
            ]
        },
    )
    aioclient_mock.get(
        f"{CAL_BASE}/calendars/primary/events",
        json={
            "nextSyncToken": "t1",
            "items": [
                {
                    "id": "e1",
                    "iCalUID": "e1@g",
                    "summary": "Team meeting",
                    "status": "confirmed",
                    "start": {"dateTime": ev1.isoformat()},
                    "end": {"dateTime": (ev1 + timedelta(hours=1)).isoformat()},
                }
            ],
        },
    )
    aioclient_mock.post(f"{CAL_BASE}/calendars/primary/events", json={"id": "new1"})
    aioclient_mock.patch(f"{CAL_BASE}/calendars/primary/events/e1", json={"id": "e1"})
    aioclient_mock.delete(f"{CAL_BASE}/calendars/primary/events/e1", json={})
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="primary",
        title="alex@example.com",
        data={
            "auth_implementation": DOMAIN,
            "token": {
                "access_token": "t",
                "refresh_token": "r",
                "scope": SCOPE,
                "token_type": "Bearer",
                "expires_in": 3600,
                "expires_at": time.time() + 3600,
            },
        },
        options={"calendar_access": "read_write"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _calls(aioclient_mock: AiohttpClientMocker, method: str) -> list:
    return [c for c in aioclient_mock.mock_calls if str(c[0]).upper() == method]


async def test_event_create(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """kale/event/create POSTs a new event to Google."""
    await _setup(hass, aioclient_mock)
    client = await hass_ws_client(hass)
    start = dt_util.now() + timedelta(days=1)
    await client.send_json(
        {
            "id": 1,
            "type": "kale/event/create",
            "calendar_key": KEY,
            "summary": "New event",
            "start": start.isoformat(),
            "end": (start + timedelta(hours=1)).isoformat(),
            "location": "HQ",
        }
    )
    resp = await client.receive_json()
    assert resp["success"], resp
    posts = _calls(aioclient_mock, "POST")
    assert posts and "calendars/primary/events" in str(posts[-1][1])
    assert posts[-1][2]["summary"] == "New event"


async def test_event_update(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """kale/event/update PATCHes the event with new fields."""
    await _setup(hass, aioclient_mock)
    client = await hass_ws_client(hass)
    start = dt_util.now() + timedelta(hours=2)
    await client.send_json(
        {
            "id": 1,
            "type": "kale/event/update",
            "calendar_key": KEY,
            "event_id": "e1",
            "summary": "Renamed meeting",
            "start": start.isoformat(),
            "end": (start + timedelta(hours=1)).isoformat(),
        }
    )
    resp = await client.receive_json()
    assert resp["success"], resp
    patches = _calls(aioclient_mock, "PATCH")
    assert patches and "events/e1" in str(patches[-1][1])
    assert patches[-1][2]["summary"] == "Renamed meeting"


async def test_event_delete(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """kale/event/delete DELETEs the event on Google (looked up by iCalUID)."""
    await _setup(hass, aioclient_mock)
    client = await hass_ws_client(hass)
    await client.send_json(
        {"id": 1, "type": "kale/event/delete", "calendar_key": KEY, "uid": "e1@g"}
    )
    resp = await client.receive_json()
    assert resp["success"], resp
    deletes = _calls(aioclient_mock, "DELETE")
    assert deletes and "events/e1" in str(deletes[-1][1])


async def test_create_rejected_on_read_only(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A reader-role calendar refuses event creation."""
    await _setup(hass, aioclient_mock, access_role="reader")
    client = await hass_ws_client(hass)
    start = dt_util.now() + timedelta(days=1)
    await client.send_json(
        {
            "id": 1,
            "type": "kale/event/create",
            "calendar_key": KEY,
            "summary": "Nope",
            "start": start.isoformat(),
            "end": (start + timedelta(hours=1)).isoformat(),
        }
    )
    resp = await client.receive_json()
    assert not resp["success"]
    assert resp["error"]["code"] == "read_only"
