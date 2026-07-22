"""Diagnostics must expose useful data without secrets or PII."""

from __future__ import annotations

import time

from homeassistant.components.application_credentials import (
    ClientCredential,
    async_import_client_credential,
)
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.kale.const import DOMAIN
from custom_components.kale.diagnostics import async_get_config_entry_diagnostics

CAL_BASE = "https://www.googleapis.com/calendar/v3"
SCOPE = "https://www.googleapis.com/auth/calendar"


async def test_diagnostics_redacts_secrets(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    assert await async_setup_component(hass, "application_credentials", {})
    await async_import_client_credential(
        hass, DOMAIN, ClientCredential("client-id", "client-secret")
    )
    aioclient_mock.get(
        f"{CAL_BASE}/users/me/calendarList",
        json={"items": [{"id": "primary", "summary": "Work", "accessRole": "owner", "primary": True}]},
    )
    aioclient_mock.get(
        f"{CAL_BASE}/calendars/primary/events", json={"nextSyncToken": "t1", "items": []}
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="alex@example.com",
        title="alex@example.com",
        data={
            "auth_implementation": DOMAIN,
            "token": {
                "access_token": "SECRET-ACCESS",
                "refresh_token": "SECRET-REFRESH",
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

    diag = await async_get_config_entry_diagnostics(hass, entry)
    blob = str(diag)
    assert "SECRET-ACCESS" not in blob
    assert "SECRET-REFRESH" not in blob
    assert "alex@example.com" not in blob  # email PII stays out
    assert diag["token_scope"] == SCOPE
    assert diag["calendar_count"] == 1
    assert diag["calendars"][0]["name"] == "Work"
