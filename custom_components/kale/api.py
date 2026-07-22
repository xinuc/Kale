"""Auth bridge between Home Assistant OAuth and the gcal_sync library."""

from __future__ import annotations

from typing import cast

import aiohttp
from gcal_sync.api import GoogleCalendarService
from gcal_sync.auth import AbstractAuth

from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.aiohttp_client import async_get_clientsession


class ApiAuthImpl(AbstractAuth):
    """gcal_sync auth backed by an auto-refreshing HA OAuth2Session."""

    def __init__(
        self,
        websession: aiohttp.ClientSession,
        session: config_entry_oauth2_flow.OAuth2Session,
    ) -> None:
        """Initialize the auth implementation."""
        super().__init__(websession)
        self._session = session

    async def async_get_access_token(self) -> str:
        """Return a valid access token, refreshing if needed."""
        await self._session.async_ensure_token_valid()
        return cast(str, self._session.token["access_token"])


class AccessTokenAuthImpl(AbstractAuth):
    """gcal_sync auth using a fixed token; used during the config flow only.

    This lets the config flow call the API before a config entry (and its
    OAuth2Session) exists. It does not refresh, which is fine right after auth.
    """

    def __init__(self, websession: aiohttp.ClientSession, access_token: str) -> None:
        """Initialize with a fixed access token."""
        super().__init__(websession)
        self._access_token = access_token

    async def async_get_access_token(self) -> str:
        """Return the fixed access token."""
        return self._access_token


def new_calendar_service(
    hass: HomeAssistant, session: config_entry_oauth2_flow.OAuth2Session
) -> GoogleCalendarService:
    """Build a GoogleCalendarService bound to an HA OAuth session."""
    return GoogleCalendarService(ApiAuthImpl(async_get_clientsession(hass), session))
