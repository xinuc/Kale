"""WebSocket API consumed by the Kale panel."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from itertools import islice
import uuid

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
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
        "calendar_key": calendar_key,
        "account_id": src.account_id,
        "summary": event.summary,
        "start": event.start.value.isoformat(),
        "end": event.end.value.isoformat(),
        "all_day": event.start.date is not None,
        "color": src.color,
        "status": (event.status or "confirmed"),
        "location": event.location,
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
