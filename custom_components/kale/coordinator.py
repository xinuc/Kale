"""Per-calendar sync coordinator using gcal_sync."""

from __future__ import annotations

from datetime import datetime
from itertools import islice
import logging

from gcal_sync.exceptions import ApiException, AuthException
from gcal_sync.model import Event
from gcal_sync.sync import CalendarEventSyncManager
from gcal_sync.timeline import Timeline

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DEFAULT_SYNC_INTERVAL, MAX_UPCOMING_EVENTS
from .store import KaleConfigEntry

_LOGGER = logging.getLogger(__name__)


class KaleCalendarCoordinator(DataUpdateCoordinator[Timeline]):
    """Sync one calendar to local storage and expose its timeline."""

    config_entry: KaleConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: KaleConfigEntry,
        sync: CalendarEventSyncManager,
        name: str,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=name,
            update_interval=DEFAULT_SYNC_INTERVAL,
        )
        self.sync = sync

    async def _async_update_data(self) -> Timeline:
        """Run an incremental sync and return the local timeline."""
        try:
            await self.sync.run()
        except AuthException as err:
            # Token invalid/revoked (incl. Testing-mode 7-day expiry) -> reauth.
            raise ConfigEntryAuthFailed("Google authentication failed") from err
        except ApiException as err:
            raise UpdateFailed(f"Error syncing Google Calendar: {err}") from err
        return await self.sync.store_service.async_get_timeline(
            dt_util.get_default_time_zone()
        )

    async def async_get_events(self, start: datetime, end: datetime) -> list[Event]:
        """Return events overlapping a time range from local storage."""
        if self.data is None:
            raise HomeAssistantError("Kale calendar sync has not completed yet")
        return list(self.data.overlapping(start, end))

    @property
    def upcoming(self) -> list[Event]:
        """Return upcoming events (bounded), or empty if not synced yet.

        Uses islice so recurring events are only expanded up to the cap rather
        than materializing the whole (potentially infinite) timeline.
        """
        if self.data is None:
            return []
        return list(islice(self.data.active_after(dt_util.now()), MAX_UPCOMING_EVENTS))
