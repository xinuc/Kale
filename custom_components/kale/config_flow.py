"""Config flow for Kale (Google Calendar OAuth, web-auth)."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from gcal_sync.api import GoogleCalendarService
from gcal_sync.exceptions import ApiException, ApiForbiddenException
import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AccessTokenAuthImpl
from .const import CONF_CALENDAR_ACCESS, DEFAULT_FEATURE_ACCESS, DOMAIN, FeatureAccess
from .store import KaleConfigEntry

_LOGGER = logging.getLogger(__name__)


class KaleFlowHandler(config_entry_oauth2_flow.AbstractOAuth2FlowHandler, domain=DOMAIN):
    """Handle the Google OAuth2 web-auth flow for Kale (one entry per account)."""

    DOMAIN = DOMAIN

    @property
    def logger(self) -> logging.Logger:
        """Return the logger."""
        return _LOGGER

    @property
    def extra_authorize_data(self) -> dict[str, Any]:
        """Extra params for the authorize URL (scope + force a refresh token)."""
        access = DEFAULT_FEATURE_ACCESS
        if self.source == SOURCE_REAUTH and (
            options := self._get_reauth_entry().options
        ):
            access = FeatureAccess[options[CONF_CALENDAR_ACCESS]]
        return {
            "scope": access.scope,
            "access_type": "offline",
            "prompt": "consent",
        }

    async def async_oauth_create_entry(self, data: dict[str, Any]) -> ConfigFlowResult:
        """Create (or update, on reauth) the config entry for one account."""
        if self.source == SOURCE_REAUTH:
            return self.async_update_reload_and_abort(
                self._get_reauth_entry(), data=data
            )

        service = GoogleCalendarService(
            AccessTokenAuthImpl(
                async_get_clientsession(self.hass), data["token"]["access_token"]
            )
        )
        try:
            primary = await service.async_get_calendar("primary")
        except ApiForbiddenException:
            return self.async_abort(
                reason="calendar_api_disabled",
                description_placeholders={
                    "calendar_api_url": (
                        "https://console.cloud.google.com/apis/library/"
                        "calendar-json.googleapis.com"
                    )
                },
            )
        except ApiException:
            return self.async_abort(reason="cannot_connect")

        # unique_id = the account's primary calendar id. Different accounts have
        # different primary ids, so multiple accounts create multiple entries.
        await self.async_set_unique_id(primary.id)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=primary.id,
            data=data,
            options={CONF_CALENDAR_ACCESS: DEFAULT_FEATURE_ACCESS.name},
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauthentication."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm reauthentication, then re-run the OAuth flow."""
        if user_input is None:
            return self.async_show_form(step_id="reauth_confirm")
        return await self.async_step_user()

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: KaleConfigEntry) -> KaleOptionsFlow:
        """Return the options flow."""
        return KaleOptionsFlow()


class KaleOptionsFlow(OptionsFlowWithReload):
    """Options: choose read-only vs read/write calendar access."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_CALENDAR_ACCESS,
                        default=self.config_entry.options.get(
                            CONF_CALENDAR_ACCESS, DEFAULT_FEATURE_ACCESS.name
                        ),
                    ): vol.In(
                        {
                            "read_write": "Read/write (create & edit events)",
                            "read_only": "Read-only",
                        }
                    )
                }
            ),
        )
