"""Filtered-calendar model and storage.

A filtered calendar is a saved search (scope + match filters) that Kale exposes as
an extra read-only ``calendar.kale_<slug>`` entity. HA's native calendar triggers
(with their built-in offset) target it — Kale does not build triggers itself.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN

STORE_KEY = f"{DOMAIN}.filters"
STORE_VERSION = 1


@dataclass
class Match:
    """Filter criteria applied to each source event."""

    title_contains: str = ""
    is_regex: bool = False
    event_type: str = "any"  # "any" | "timed" | "all_day"
    busy_only: bool = False
    status: list[str] = field(default_factory=list)  # subset of confirmed/tentative
    my_response: list[str] = field(default_factory=list)  # accepted/tentative/needsAction/declined
    min_duration_minutes: int = 0


@dataclass
class FilteredCalendar:
    """A saved search that becomes a calendar entity."""

    id: str
    name: str
    calendars: list[str] = field(default_factory=lambda: ["all"])  # calendar_keys or ["all"]
    match: Match = field(default_factory=Match)
    enabled: bool = True

    @property
    def slug(self) -> str:
        """Return the entity-object-id slug (calendar.kale_<slug>)."""
        return re.sub(r"[^a-z0-9]+", "_", self.name.lower()).strip("_") or "calendar"

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FilteredCalendar:
        """Deserialize from a plain dict."""
        return cls(
            id=data["id"],
            name=data["name"],
            calendars=data.get("calendars", ["all"]),
            match=Match(**data.get("match", {})),
            enabled=data.get("enabled", True),
        )


class FilteredCalendarStore:
    """Persist the list of filtered calendars (one per HA instance)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the store."""
        self._store = Store[list[dict[str, Any]]](hass, STORE_VERSION, STORE_KEY)

    async def async_load(self) -> list[FilteredCalendar]:
        """Load filtered calendars."""
        raw = await self._store.async_load() or []
        return [FilteredCalendar.from_dict(item) for item in raw]

    async def async_save(self, items: list[FilteredCalendar]) -> None:
        """Save filtered calendars."""
        await self._store.async_save([item.to_dict() for item in items])
