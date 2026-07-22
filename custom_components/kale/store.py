"""Local storage and runtime data for Kale."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from gcal_sync.api import GoogleCalendarService
from gcal_sync.store import CalendarStore

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .models import FilteredCalendar, FilteredCalendarStore

if TYPE_CHECKING:
    from .coordinator import KaleCalendarCoordinator

STORAGE_KEY_FORMAT = "{domain}.{entry_id}"
STORAGE_VERSION = 1
# Buffer writes; also flushed on shutdown.
STORAGE_SAVE_DELAY_SECONDS = 120

type KaleConfigEntry = ConfigEntry[KaleRuntimeData]


@dataclass
class KaleRuntimeData:
    """Runtime data stored on the config entry (one per Google account)."""

    service: GoogleCalendarService
    store: LocalCalendarStore


@dataclass
class SourceCalendar:
    """A synced source calendar registered in the domain registry."""

    coordinator: "KaleCalendarCoordinator"
    account_id: str
    calendar_id: str
    name: str
    color: str | None
    read_only: bool
    entity: Any = None  # the KaleCalendarEntity (for its entity_id)


@dataclass
class KaleDomainData:
    """Domain-wide data shared across all accounts (backs filtered calendars).

    Lives at ``hass.data[DOMAIN]``. Each account registers its per-calendar
    sources here (keyed by ``<account_id>::<calendar_id>``) so a filtered
    calendar can aggregate matching events across accounts at query time, and
    the panel's WebSocket API can enumerate calendars.
    """

    filter_store: FilteredCalendarStore
    filters: list[FilteredCalendar] = field(default_factory=list)
    sources: dict[str, SourceCalendar] = field(default_factory=dict)
    filters_host_entry_id: str | None = None
    filter_entities: dict[str, Any] = field(default_factory=dict)  # filter_id -> entity
    add_filter_entities: Any = None  # AddConfigEntryEntitiesCallback on the host


class LocalCalendarStore(CalendarStore):
    """gcal_sync storage backed by Home Assistant's Store helper (per account)."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize the store for a config entry."""
        self._store = Store[dict[str, Any]](
            hass,
            STORAGE_VERSION,
            STORAGE_KEY_FORMAT.format(domain=DOMAIN, entry_id=entry_id),
            private=True,
        )
        self._data: dict[str, Any] | None = None

    async def async_load(self) -> dict[str, Any] | None:
        """Load data."""
        if self._data is None:
            self._data = await self._store.async_load() or {}
        return self._data

    async def async_save(self, data: dict[str, Any]) -> None:
        """Save data (buffered)."""
        self._data = data
        self._store.async_delay_save(lambda: data, STORAGE_SAVE_DELAY_SECONDS)

    async def async_remove(self) -> None:
        """Remove stored data."""
        await self._store.async_remove()
