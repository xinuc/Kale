"""WebSocket API consumed by the Kale panel."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from itertools import islice
import json
import uuid

from gcal_sync.exceptions import ApiException
from gcal_sync.model import DateOrDatetime, Event
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.calendar import (
    EVENT_DESCRIPTION,
    EVENT_END,
    EVENT_LOCATION,
    EVENT_START,
    EVENT_SUMMARY,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .matching import event_matches
from .models import FilteredCalendar, Match
from .store import KaleDomainData, SourceCalendar


@callback
def async_register_ws(hass: HomeAssistant) -> None:
    """Register all Kale WebSocket commands (once)."""
    for command in (
        ws_accounts,
        ws_calendars,
        ws_events,
        ws_event_create,
        ws_event_update,
        ws_event_delete,
        ws_filters_list,
        ws_filters_add,
        ws_filters_remove,
        ws_filters_preview,
    ):
        websocket_api.async_register_command(hass, command)


def _domain(hass: HomeAssistant) -> KaleDomainData | None:
    return hass.data.get(DOMAIN)


def _start_dt(event) -> datetime:
    """Return a comparable local datetime (all-day -> local midnight)."""
    value = event.start.value
    if isinstance(value, datetime):
        return dt_util.as_local(value)
    return dt_util.start_of_local_day(value)


def _event_dict(event, calendar_key: str, src: SourceCalendar) -> dict:
    return {
        "id": event.id,
        "uid": event.ical_uuid,
        "calendar_key": calendar_key,
        "account_id": src.account_id,
        "summary": event.summary,
        "start": event.start.value.isoformat(),
        "end": event.end.value.isoformat(),
        "all_day": event.start.date is not None,
        "color": src.color,
        "status": (event.status or "confirmed"),
        "location": event.location,
        "description": event.description,
        "read_only": src.read_only,
    }


def _filter_dict(fc: FilteredCalendar) -> dict:
    return {
        "id": fc.id,
        "name": fc.name,
        "enabled": fc.enabled,
        "calendars": fc.calendars,
        "match": asdict(fc.match),
        "entity_id": f"calendar.kale_{fc.slug}",
    }


@websocket_api.websocket_command({vol.Required("type"): "kale/accounts"})
@callback
def ws_accounts(hass, connection, msg):
    """List connected Google accounts."""
    domain = _domain(hass)
    accounts = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        if "token" not in entry.data:  # skip non-account entries
            continue
        count = 0
        if domain:
            count = sum(
                1 for s in domain.sources.values() if s.account_id == entry.unique_id
            )
        accounts.append(
            {
                "account_id": entry.unique_id,
                "email": entry.title,
                "needs_reauth": entry.state is ConfigEntryState.SETUP_ERROR,
                "calendar_count": count,
            }
        )
    connection.send_result(msg["id"], accounts)


@websocket_api.websocket_command({vol.Required("type"): "kale/calendars"})
@callback
def ws_calendars(hass, connection, msg):
    """List all synced source calendars."""
    domain = _domain(hass)
    out = []
    if domain:
        for key, src in domain.sources.items():
            out.append(
                {
                    "key": key,
                    "account_id": src.account_id,
                    "calendar_id": src.calendar_id,
                    "name": src.name,
                    "color": src.color,
                    "read_only": src.read_only,
                    "entity_id": getattr(src.entity, "entity_id", None),
                }
            )
    connection.send_result(msg["id"], out)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "kale/calendar/events",
        vol.Required("start"): cv.datetime,
        vol.Required("end"): cv.datetime,
        vol.Optional("calendars"): [cv.string],
    }
)
@callback
def ws_events(hass, connection, msg):
    """Return events across (optionally selected) calendars in a time range."""
    domain = _domain(hass)
    out = []
    if domain:
        keys = msg.get("calendars")
        items = (
            domain.sources.items()
            if not keys
            else [(k, domain.sources[k]) for k in keys if k in domain.sources]
        )
        for key, src in items:
            if src.coordinator.data is None:
                continue
            for event in src.coordinator.data.overlapping(msg["start"], msg["end"]):
                out.append(_event_dict(event, key, src))
    connection.send_result(msg["id"], out)


def _writable_source(hass, connection, msg) -> SourceCalendar | None:
    """Resolve the target calendar, or send an error and return None."""
    domain = _domain(hass)
    src = domain.sources.get(msg["calendar_key"]) if domain else None
    if src is None:
        connection.send_error(msg["id"], "not_found", "Unknown calendar")
        return None
    if src.read_only:
        connection.send_error(msg["id"], "read_only", "This calendar is read-only")
        return None
    return src


def _account_service(hass: HomeAssistant, account_id: str | None):
    """Return the GoogleCalendarService for an account, or None."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.unique_id == account_id and getattr(entry, "runtime_data", None):
            return entry.runtime_data.service
    return None


def _parse_dates(msg) -> tuple:
    """Parse start/end from a payload into date (all-day) or aware datetime."""
    if msg.get("all_day"):
        return date.fromisoformat(msg["start"][:10]), date.fromisoformat(
            msg["end"][:10]
        )
    start = dt_util.parse_datetime(msg["start"])
    end = dt_util.parse_datetime(msg["end"])
    if start is None or end is None:
        raise ValueError("Invalid start/end datetime")
    return dt_util.as_local(start), dt_util.as_local(end)


_EVENT_FIELDS = {
    vol.Required("calendar_key"): cv.string,
    vol.Required("summary"): cv.string,
    vol.Required("start"): cv.string,
    vol.Required("end"): cv.string,
    vol.Optional("all_day", default=False): cv.boolean,
    vol.Optional("description"): vol.Any(cv.string, None),
    vol.Optional("location"): vol.Any(cv.string, None),
}


@websocket_api.websocket_command(
    {vol.Required("type"): "kale/event/create", **_EVENT_FIELDS}
)
@websocket_api.async_response
async def ws_event_create(hass, connection, msg):
    """Create an event on a writable source calendar."""
    src = _writable_source(hass, connection, msg)
    if src is None:
        return
    try:
        start, end = _parse_dates(msg)
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    kwargs = {EVENT_SUMMARY: msg["summary"], EVENT_START: start, EVENT_END: end}
    if msg.get("description"):
        kwargs[EVENT_DESCRIPTION] = msg["description"]
    if msg.get("location"):
        kwargs[EVENT_LOCATION] = msg["location"]
    try:
        await src.entity.async_create_event(**kwargs)
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "create_failed", str(err))
        return
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "kale/event/update",
        vol.Required("event_id"): cv.string,
        **_EVENT_FIELDS,
    }
)
@websocket_api.async_response
async def ws_event_update(hass, connection, msg):
    """Update (patch) an event on a writable source calendar."""
    src = _writable_source(hass, connection, msg)
    if src is None:
        return
    service = _account_service(hass, src.account_id)
    if service is None:
        connection.send_error(msg["id"], "not_ready", "Account not available")
        return
    try:
        start, end = _parse_dates(msg)
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    if msg.get("all_day"):
        start_dt, end_dt = DateOrDatetime(date=start), DateOrDatetime(date=end)
    else:
        tz = str(dt_util.get_default_time_zone())
        start_dt = DateOrDatetime(date_time=start, timezone=tz)
        end_dt = DateOrDatetime(date_time=end, timezone=tz)
    data = {"summary": msg["summary"], "start": start_dt, "end": end_dt}
    if msg.get("description") is not None:
        data["description"] = msg["description"]
    if msg.get("location") is not None:
        data["location"] = msg["location"]
    body = json.loads(
        Event.model_validate(data).model_dump_json(exclude_unset=True, by_alias=True)
    )
    try:
        await service.async_patch_event(src.calendar_id, msg["event_id"], body)
    except ApiException as err:
        connection.send_error(msg["id"], "update_failed", str(err))
        return
    await src.coordinator.async_refresh()
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "kale/event/delete",
        vol.Required("calendar_key"): cv.string,
        vol.Required("uid"): cv.string,
        vol.Optional("recurrence_id"): vol.Any(cv.string, None),
        vol.Optional("recurrence_range"): vol.Any(cv.string, None),
    }
)
@websocket_api.async_response
async def ws_event_delete(hass, connection, msg):
    """Delete an event (single, instance, or series) from a writable calendar."""
    src = _writable_source(hass, connection, msg)
    if src is None:
        return
    try:
        await src.entity.async_delete_event(
            uid=msg["uid"],
            recurrence_id=msg.get("recurrence_id"),
            recurrence_range=msg.get("recurrence_range"),
        )
    except (HomeAssistantError, ValueError) as err:
        connection.send_error(msg["id"], "delete_failed", str(err))
        return
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command({vol.Required("type"): "kale/filters/list"})
@callback
def ws_filters_list(hass, connection, msg):
    """List filtered calendars."""
    domain = _domain(hass)
    out = [_filter_dict(fc) for fc in domain.filters] if domain else []
    connection.send_result(msg["id"], out)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "kale/filters/add",
        vol.Required("name"): cv.string,
        vol.Optional("calendars", default=["all"]): [cv.string],
        vol.Optional("match", default={}): dict,
        vol.Optional("enabled", default=True): cv.boolean,
    }
)
@websocket_api.async_response
async def ws_filters_add(hass, connection, msg):
    """Create a filtered calendar and add its entity live."""
    domain = _domain(hass)
    if domain is None:
        connection.send_error(msg["id"], "not_ready", "Kale is not set up")
        return
    fc = FilteredCalendar(
        id=uuid.uuid4().hex[:8],
        name=msg["name"],
        calendars=msg["calendars"],
        match=Match(**msg["match"]),
        enabled=msg["enabled"],
    )
    domain.filters.append(fc)
    await domain.filter_store.async_save(domain.filters)

    if fc.enabled and domain.add_filter_entities is not None:
        from .calendar import KaleFilteredCalendarEntity  # noqa: PLC0415

        entity = KaleFilteredCalendarEntity(domain, fc)
        domain.filter_entities[fc.id] = entity
        domain.add_filter_entities([entity])

    connection.send_result(msg["id"], _filter_dict(fc))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "kale/filters/remove",
        vol.Required("filter_id"): cv.string,
    }
)
@websocket_api.async_response
async def ws_filters_remove(hass, connection, msg):
    """Remove a filtered calendar and its entity."""
    domain = _domain(hass)
    if domain is None:
        connection.send_error(msg["id"], "not_ready", "Kale is not set up")
        return
    filter_id = msg["filter_id"]
    domain.filters = [fc for fc in domain.filters if fc.id != filter_id]
    await domain.filter_store.async_save(domain.filters)
    entity = domain.filter_entities.pop(filter_id, None)
    if entity is not None:
        await entity.async_remove(force_remove=True)
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "kale/filters/preview",
        vol.Optional("calendars", default=["all"]): [cv.string],
        vol.Optional("match", default={}): dict,
        vol.Optional("count", default=5): int,
    }
)
@callback
def ws_filters_preview(hass, connection, msg):
    """Return the next N events matching a draft filter (live preview)."""
    domain = _domain(hass)
    out = []
    if domain:
        fc = FilteredCalendar(
            id="preview",
            name="preview",
            calendars=msg["calendars"],
            match=Match(**msg["match"]),
        )
        keys = fc.calendars
        items = (
            domain.sources.items()
            if (not keys or keys == ["all"])
            else [(k, domain.sources[k]) for k in keys if k in domain.sources]
        )
        now = dt_util.now()
        matches = []
        for key, src in items:
            if src.coordinator.data is None:
                continue
            for event in islice(src.coordinator.data.active_after(now), 200):
                if event_matches(fc, event):
                    matches.append((event, key, src))
        matches.sort(key=lambda item: _start_dt(item[0]))
        out = [_event_dict(ev, key, src) for ev, key, src in matches[: msg["count"]]]
    connection.send_result(msg["id"], out)
