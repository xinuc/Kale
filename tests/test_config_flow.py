"""Config-flow tests: OAuth, duplicate handling, and the options flow."""

from __future__ import annotations

import time

from homeassistant.components.application_credentials import (
    ClientCredential,
    async_import_client_credential,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.kale.const import DOMAIN, OAUTH2_TOKEN

CAL_BASE = "https://www.googleapis.com/calendar/v3"
SCOPE = "https://www.googleapis.com/auth/calendar"
REDIRECT = "https://example.com/auth/external/callback"


async def _creds(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "application_credentials", {})
    await async_import_client_credential(
        hass, DOMAIN, ClientCredential("client-id", "client-secret")
    )


async def _run_oauth(
    hass, hass_client_no_auth, aioclient_mock, primary_id: str
) -> dict:
    """Drive the OAuth external step through to flow completion."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.EXTERNAL_STEP

    state = config_entry_oauth2_flow._encode_jwt(
        hass, {"flow_id": result["flow_id"], "redirect_uri": REDIRECT}
    )
    client = await hass_client_no_auth()
    resp = await client.get(f"/auth/external/callback?code=abcd&state={state}")
    assert resp.status == 200

    aioclient_mock.post(
        OAUTH2_TOKEN,
        json={
            "refresh_token": "mock-refresh",
            "access_token": "mock-access",
            "token_type": "Bearer",
            "expires_in": 60,
            "scope": SCOPE,
        },
    )
    aioclient_mock.get(
        f"{CAL_BASE}/calendars/primary",
        json={"id": primary_id, "summary": primary_id, "accessRole": "owner"},
    )
    # Empty calendar list so the follow-up entry setup completes cleanly.
    aioclient_mock.get(f"{CAL_BASE}/users/me/calendarList", json={"items": []})

    return await hass.config_entries.flow.async_configure(result["flow_id"])


async def test_full_oauth_flow(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    current_request_with_host,
) -> None:
    """A full OAuth flow creates an entry keyed on the primary calendar id."""
    await _creds(hass)
    result = await _run_oauth(hass, hass_client_no_auth, aioclient_mock, "alex@example.com")
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "alex@example.com"
    assert result["result"].data["token"]["access_token"] == "mock-access"
    assert result["options"] == {"calendar_access": "read_write"}


async def test_second_account_with_same_id_aborts(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    current_request_with_host,
) -> None:
    """Re-adding the same Google account is rejected (no duplicate entries)."""
    await _creds(hass)
    MockConfigEntry(
        domain=DOMAIN,
        unique_id="alex@example.com",
        title="alex@example.com",
        data={"token": {"scope": SCOPE}},
    ).add_to_hass(hass)

    result = await _run_oauth(hass, hass_client_no_auth, aioclient_mock, "alex@example.com")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow_changes_scope(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The options flow persists the read/write vs read-only choice."""
    await _creds(hass)
    aioclient_mock.get(f"{CAL_BASE}/users/me/calendarList", json={"items": []})

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="alex@example.com",
        title="alex@example.com",
        data={
            "auth_implementation": DOMAIN,
            "token": {
                "access_token": "a", "refresh_token": "r", "scope": SCOPE,
                "token_type": "Bearer", "expires_in": 3600, "expires_at": time.time() + 3600,
            },
        },
        options={"calendar_access": "read_write"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"calendar_access": "read_only"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["calendar_access"] == "read_only"
