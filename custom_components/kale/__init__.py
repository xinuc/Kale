"""The Kale integration — multi-account Google Calendar for Home Assistant."""

from __future__ import annotations

import logging

import aiohttp
from gcal_sync.exceptions import ApiException, AuthException

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.config_entry_oauth2_flow import (
    ImplementationUnavailableError,
)

from .api import new_calendar_service
from .const import CONF_CALENDAR_ACCESS, DEFAULT_FEATURE_ACCESS, DOMAIN, FeatureAccess
from .frontend import async_register_panel
from .models import FilteredCalendarStore
from .store import (
    KaleConfigEntry,
    KaleDomainData,
    KaleRuntimeData,
    LocalCalendarStore,
)
from .websocket_api import async_register_ws

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.CALENDAR]


async def async_setup_entry(hass: HomeAssistant, entry: KaleConfigEntry) -> bool:
    """Set up Kale from a config entry (one Google account)."""
    try:
        implementation = (
            await config_entry_oauth2_flow.async_get_config_entry_implementation(
                hass, entry
            )
        )
    except ImplementationUnavailableError as err:
        raise ConfigEntryNotReady from err

    session = config_entry_oauth2_flow.OAuth2Session(hass, entry, implementation)
    try:
        await session.async_ensure_token_valid()
    except aiohttp.ClientResponseError as err:
        # 4xx on refresh = token permanently invalid (e.g. Testing-mode 7-day
        # expiry, or revoked) -> trigger reauth. 5xx/transient -> retry later.
        if 400 <= err.status < 500:
            raise ConfigEntryAuthFailed("Token invalid, re-authentication required") from err
        raise ConfigEntryNotReady from err
    except aiohttp.ClientError as err:
        raise ConfigEntryNotReady from err

    if not _entry_has_scope(entry):
        raise ConfigEntryAuthFailed(
            "Required Google Calendar scope is missing; please re-authenticate"
        )

    # Domain-wide data + panel + WebSocket API, created/registered once.
    if DOMAIN not in hass.data:
        filter_store = FilteredCalendarStore(hass)
        hass.data[DOMAIN] = KaleDomainData(
            filter_store=filter_store,
            filters=await filter_store.async_load(),
        )
        async_register_ws(hass)
        # The sidebar panel is a non-essential nicety; only register it when the
        # frontend is available (always in production, skipped in the test env).
        if "frontend" in hass.config.components:
            await async_register_panel(hass)

    service = new_calendar_service(hass, session)
    entry.runtime_data = KaleRuntimeData(
        service=service,
        store=LocalCalendarStore(hass, entry.entry_id),
    )

    # Backfill unique_id (= primary calendar id) for entries created before it was set.
    if entry.unique_id is None:
        try:
            primary = await service.async_get_calendar("primary")
        except AuthException as err:
            raise ConfigEntryAuthFailed from err
        except ApiException as err:
            raise ConfigEntryNotReady from err
        hass.config_entries.async_update_entry(entry, unique_id=primary.id)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _entry_has_scope(entry: KaleConfigEntry) -> bool:
    """Verify the entry's token carries the desired calendar scope."""
    if entry.options and CONF_CALENDAR_ACCESS in entry.options:
        access = FeatureAccess[entry.options[CONF_CALENDAR_ACCESS]]
    else:
        access = DEFAULT_FEATURE_ACCESS
    return access.scope in entry.data.get("token", {}).get("scope", [])


async def async_unload_entry(hass: HomeAssistant, entry: KaleConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded and (domain_data := hass.data.get(DOMAIN)):
        prefix = f"{entry.unique_id}::"
        for key in [k for k in domain_data.sources if k.startswith(prefix)]:
            domain_data.sources.pop(key, None)
        if domain_data.filters_host_entry_id == entry.entry_id:
            domain_data.filters_host_entry_id = None
            domain_data.add_filter_entities = None
            domain_data.filter_entities.clear()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: KaleConfigEntry) -> None:
    """Remove local storage when the entry is removed."""
    await LocalCalendarStore(hass, entry.entry_id).async_remove()
