"""Diagnostics for Kale (safe to share — no tokens or personal data)."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .store import KaleConfigEntry, KaleDomainData


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: KaleConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry, redacting all secrets and PII."""
    domain: KaleDomainData | None = hass.data.get(DOMAIN)

    calendars: list[dict[str, Any]] = []
    filtered_count = 0
    if domain is not None:
        calendars = [
            {
                "name": src.name,
                "read_only": src.read_only,
                "synced": src.coordinator.data is not None,
            }
            for src in domain.sources.values()
            if src.account_id == entry.unique_id
        ]
        filtered_count = len(domain.filters)

    return {
        "state": entry.state.name,
        "options": dict(entry.options),
        # Scope only (never the tokens themselves) — helps diagnose reauth issues.
        "token_scope": entry.data.get("token", {}).get("scope"),
        "calendar_count": len(calendars),
        "calendars": calendars,
        "filtered_calendars": filtered_count,
    }
