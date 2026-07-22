"""Calendar platform for Kale.

M2: read + create/delete events on writable calendars (gated by Google access role).
In-place update is deferred — HA's built-in editor still supports delete + recreate.
"""

from __future__ import annotations

from datetime import datetime
from itertools import islice
import logging
from typing import Any

from gcal_sync.api import Range, SyncEventsRequest
from gcal_sync.exceptions import ApiException
from gcal_sync.model import AccessRole, Calendar, DateOrDatetime, Event
from gcal_sync.store import ScopedCalendarStore
from gcal_sync.sync import CalendarEventSyncManager

from homeassistant.components.calendar import (
    EVENT_DESCRIPTION,
    EVENT_END,
    EVENT_LOCATION,
    EVENT_RRULE,
    EVENT_START,
    EVENT_SUMMARY,
    CalendarEntity,
    CalendarEntityFeature,
    CalendarEvent,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, PlatformNotReady
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SYNC_EVENT_MIN_TIME
from .coordinator import KaleCalendarCoordinator
from .matching import event_matches
from .models import FilteredCalendar
from .store import KaleConfigEntry, KaleDomainData, SourceCalendar

_LOGGER = logging.getLogger(__name__)

RRULE_PREFIX = "RRULE:"


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: KaleConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Kale calendar entities for one Google account."""
    domain_data: KaleDomainData = hass.data[DOMAIN]
    account_id = config_entry.unique_id
    service = config_entry.runtime_data.service
    store = config_entry.runtime_data.store
    try:
        result = await service.async_list_calendars()
    except ApiException as err:
        raise PlatformNotReady(str(err)) from err

    entities: list[CalendarEntity] = []
    for calendar in result.items:
        sync = CalendarEventSyncManager(
            service,
            store=ScopedCalendarStore(store, calendar.id),
            request_template=SyncEventsRequest(
                calendar_id=calendar.id,
                start_time=dt_util.now() + SYNC_EVENT_MIN_TIME,
            ),
        )
        coordinator = KaleCalendarCoordinator(hass, config_entry, sync, calendar.id)
        await coordinator.async_config_entry_first_refresh()
        entity = KaleCalendarEntity(
            coordinator, config_entry.entry_id, config_entry.title, calendar
        )
        domain_data.sources[f"{account_id}::{calendar.id}"] = SourceCalendar(
            coordinator=coordinator,
            account_id=account_id,
            calendar_id=calendar.id,
            name=calendar.summary,
            color=calendar.background_color,
            read_only=calendar.access_role
            in (AccessRole.FREE_BUSY_READER, AccessRole.READER),
            entity=entity,
        )
        entities.append(entity)

    async_add_entities(entities)

    # The first account entry to load hosts the filtered-calendar entities and
    # keeps the add-entities callback so filters created later can be added live.
    # Filtered entities aggregate from the domain registry at query time, so
    # calendars from accounts that load later are still included.
    if domain_data.filters_host_entry_id is None:
        domain_data.filters_host_entry_id = config_entry.entry_id
        domain_data.add_filter_entities = async_add_entities
        new_entities: list[CalendarEntity] = []
        for filtered in domain_data.filters:
            if not filtered.enabled:
                continue
            filter_entity = KaleFilteredCalendarEntity(domain_data, filtered)
            domain_data.filter_entities[filtered.id] = filter_entity
            new_entities.append(filter_entity)
        if new_entities:
            async_add_entities(new_entities)


class KaleCalendarEntity(CoordinatorEntity[KaleCalendarCoordinator], CalendarEntity):
    """A Home Assistant calendar entity backed by a synced Google calendar."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: KaleCalendarCoordinator,
        entry_id: str,
        account_name: str,
        calendar: Calendar,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._calendar_id = calendar.id
        self._attr_unique_id = f"{entry_id}-{calendar.id}"
        self._attr_name = calendar.summary
        # Writable calendars (writer/owner) get create + delete; readers stay read-only.
        read_only = calendar.access_role in (
            AccessRole.FREE_BUSY_READER,
            AccessRole.READER,
        )
        if not read_only:
            self._attr_supported_features = (
                CalendarEntityFeature.CREATE_EVENT | CalendarEntityFeature.DELETE_EVENT
            )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="Google",
            name=account_name,
        )

    @property
    def event(self) -> CalendarEvent | None:
        """Return the next upcoming event."""
        api_event = next(iter(self.coordinator.upcoming), None)
        return _to_calendar_event(api_event) if api_event is not None else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return events within a date range."""
        events = await self.coordinator.async_get_events(start_date, end_date)
        return [_to_calendar_event(event) for event in events]

    async def async_create_event(self, **kwargs: Any) -> None:
        """Create an event on this calendar (written back to Google)."""
        dtstart = kwargs[EVENT_START]
        dtend = kwargs[EVENT_END]
        if isinstance(dtstart, datetime):
            tz = str(dt_util.get_default_time_zone())
            start = DateOrDatetime(date_time=dt_util.as_local(dtstart), timezone=tz)
            end = DateOrDatetime(date_time=dt_util.as_local(dtend), timezone=tz)
        else:
            start = DateOrDatetime(date=dtstart)
            end = DateOrDatetime(date=dtend)
        event = Event.model_validate(
            {
                EVENT_SUMMARY: kwargs[EVENT_SUMMARY],
                "start": start,
                "end": end,
                EVENT_DESCRIPTION: kwargs.get(EVENT_DESCRIPTION),
            }
        )
        if location := kwargs.get(EVENT_LOCATION):
            event.location = location
        if rrule := kwargs.get(EVENT_RRULE):
            event.recurrence = [f"{RRULE_PREFIX}{rrule}"]
        try:
            await self.coordinator.sync.store_service.async_add_event(event)
        except ApiException as err:
            raise HomeAssistantError(f"Error creating event: {err}") from err
        await self.coordinator.async_refresh()

    async def async_delete_event(
        self,
        uid: str,
        recurrence_id: str | None = None,
        recurrence_range: str | None = None,
    ) -> None:
        """Delete an event (single, instance, or series) from this calendar."""
        range_value = (
            Range.THIS_AND_FUTURE
            if recurrence_range == Range.THIS_AND_FUTURE
            else Range.NONE
        )
        try:
            await self.coordinator.sync.store_service.async_delete_event(
                ical_uuid=uid,
                event_id=recurrence_id,
                recurrence_range=range_value,
            )
        except ApiException as err:
            raise HomeAssistantError(f"Error deleting event: {err}") from err
        await self.coordinator.async_refresh()


class KaleFilteredCalendarEntity(CalendarEntity):
    """A read-only calendar entity exposing a filtered subset of synced events.

    Aggregates matching events across the scoped source calendars (from the
    domain coordinator registry). Native HA triggers target it for automations.
    """

    _attr_has_entity_name = False

    def __init__(self, domain_data: KaleDomainData, filtered: FilteredCalendar) -> None:
        """Initialize the filtered calendar entity."""
        self._domain = domain_data
        self._filtered = filtered
        self._attr_unique_id = f"kale_filter_{filtered.id}"
        self._attr_name = filtered.name
        self.entity_id = f"calendar.kale_{filtered.slug}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "filtered_calendars")},
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="Kale",
            name="Kale filtered calendars",
        )

    def _sources(self) -> list[KaleCalendarCoordinator]:
        """Return the source coordinators in this filter's scope."""
        sources = self._domain.sources
        if not self._filtered.calendars or self._filtered.calendars == ["all"]:
            return [src.coordinator for src in sources.values()]
        return [
            sources[key].coordinator
            for key in self._filtered.calendars
            if key in sources
        ]

    @property
    def event(self) -> CalendarEvent | None:
        """Return the next upcoming matching event across sources."""
        now = dt_util.now()
        candidates: list[CalendarEvent] = []
        for coordinator in self._sources():
            if coordinator.data is None:
                continue
            for api_event in islice(coordinator.data.active_after(now), 100):
                if event_matches(self._filtered, api_event):
                    candidates.append(_to_calendar_event(api_event))
                    break  # active_after is sorted; first match is this cal's soonest
        if not candidates:
            return None
        return min(candidates, key=lambda ce: ce.start_datetime_local)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return matching events across sources within a date range."""
        seen: set[str] = set()
        out: list[CalendarEvent] = []
        for coordinator in self._sources():
            if coordinator.data is None:
                continue
            for api_event in coordinator.data.overlapping(start_date, end_date):
                if api_event.id in seen or not event_matches(self._filtered, api_event):
                    continue
                seen.add(api_event.id)
                out.append(_to_calendar_event(api_event))
        out.sort(key=lambda ce: ce.start_datetime_local)
        return out

    async def async_added_to_hass(self) -> None:
        """Refresh state whenever any source calendar syncs."""
        await super().async_added_to_hass()
        for coordinator in self._sources():
            self.async_on_remove(
                coordinator.async_add_listener(self.async_write_ha_state)
            )


def _to_calendar_event(event: Event) -> CalendarEvent:
    """Convert a gcal_sync Event into a Home Assistant CalendarEvent."""
    rrule: str | None = None
    # Home Assistant supports a single RRULE; other recurrence forms are ignored.
    if (
        len(event.recurrence) == 1
        and (raw := event.recurrence[0])
        and raw.startswith(RRULE_PREFIX)
    ):
        rrule = raw.removeprefix(RRULE_PREFIX)
    return CalendarEvent(
        uid=event.ical_uuid,
        recurrence_id=event.id if event.recurring_event_id else None,
        rrule=rrule,
        summary=event.summary,
        start=event.start.value,
        end=event.end.value,
        description=event.description,
        location=event.location,
    )
