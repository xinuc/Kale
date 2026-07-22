"""M4: the WebSocket API the panel consumes."""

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


async def _setup_account(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker):
    assert await async_setup_component(hass, "application_credentials", {})
    await async_import_client_credential(
        hass, DOMAIN, ClientCredential("client-id", "client-secret")
    )
    now = dt_util.now()
    ev1 = now + timedelta(hours=2)  # "Team meeting"
    ev2 = now + timedelta(hours=4)  # "Lunch"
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
                    "id": "e1", "iCalUID": "e1@g", "summary": "Team meeting", "status": "confirmed",
                    "start": {"dateTime": ev1.isoformat()},
                    "end": {"dateTime": (ev1 + timedelta(hours=1)).isoformat()},
                },
                {
                    "id": "e2", "iCalUID": "e2@g", "summary": "Lunch", "status": "confirmed",
                    "start": {"dateTime": ev2.isoformat()},
                    "end": {"dateTime": (ev2 + timedelta(hours=1)).isoformat()},
                },
            ],
        },
    )
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="primary", title="alex@example.com",
        data={
            "auth_implementation": DOMAIN,
            "token": {
                "access_token": "t", "refresh_token": "r", "scope": SCOPE,
                "token_type": "Bearer", "expires_in": 3600, "expires_at": time.time() + 3600,
            },
        },
        options={"calendar_access": "read_write"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return now


async def test_ws_read(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, aioclient_mock: AiohttpClientMocker
) -> None:
    """accounts, calendars, and calendar/events return synced data."""
    now = await _setup_account(hass, aioclient_mock)
    client = await hass_ws_client(hass)

    await client.send_json({"id": 1, "type": "kale/accounts"})
    resp = await client.receive_json()
    assert resp["success"]
    assert len(resp["result"]) == 1
    assert resp["result"][0]["email"] == "alex@example.com"

    await client.send_json({"id": 2, "type": "kale/calendars"})
    resp = await client.receive_json()
    assert resp["success"]
    assert [c["name"] for c in resp["result"]] == ["Work"]
    assert resp["result"][0]["key"] == "primary::primary"

    await client.send_json(
        {
            "id": 3,
            "type": "kale/calendar/events",
            "start": (now - timedelta(hours=1)).isoformat(),
            "end": (now + timedelta(days=1)).isoformat(),
        }
    )
    resp = await client.receive_json()
    assert resp["success"]
    assert sorted(e["summary"] for e in resp["result"]) == ["Lunch", "Team meeting"]


async def test_ws_filters_crud(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, aioclient_mock: AiohttpClientMocker
) -> None:
    """Add a filtered calendar over WS -> entity appears; preview + remove work."""
    await _setup_account(hass, aioclient_mock)
    client = await hass_ws_client(hass)

    await client.send_json(
        {
            "id": 1, "type": "kale/filters/add",
            "name": "Meetings", "calendars": ["all"],
            "match": {"title_contains": "meeting"},
        }
    )
    resp = await client.receive_json()
    assert resp["success"]
    filter_id = resp["result"]["id"]
    assert resp["result"]["entity_id"] == "calendar.kale_meetings"
    await hass.async_block_till_done()
    assert hass.states.get("calendar.kale_meetings") is not None

    await client.send_json({"id": 2, "type": "kale/filters/list"})
    resp = await client.receive_json()
    assert [f["name"] for f in resp["result"]] == ["Meetings"]

    await client.send_json(
        {"id": 3, "type": "kale/filters/preview", "match": {"title_contains": "meeting"}}
    )
    resp = await client.receive_json()
    assert resp["success"]
    assert [e["summary"] for e in resp["result"]] == ["Team meeting"]

    await client.send_json({"id": 4, "type": "kale/filters/remove", "filter_id": filter_id})
    resp = await client.receive_json()
    assert resp["success"]
    await hass.async_block_till_done()
    assert hass.states.get("calendar.kale_meetings") is None
