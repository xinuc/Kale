"""Constants for the Kale integration."""

from __future__ import annotations

from datetime import timedelta
from enum import Enum

DOMAIN = "kale"

# Standard Google OAuth 2.0 endpoints.
OAUTH2_AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
OAUTH2_TOKEN = "https://oauth2.googleapis.com/token"  # noqa: S105 - not a secret

CONF_CALENDAR_ACCESS = "calendar_access"

# How often Kale polls Google for changes (far fresher than HA's native ~15 min).
DEFAULT_SYNC_INTERVAL = timedelta(minutes=2)

# Only sync events from this far in the past (bounds the initial full sync).
SYNC_EVENT_MIN_TIME = timedelta(days=-90)

# Max upcoming events considered for entity state between coordinator updates.
MAX_UPCOMING_EVENTS = 20


class FeatureAccess(Enum):
    """Calendar OAuth scopes Kale can request."""

    read_only = "https://www.googleapis.com/auth/calendar.readonly"
    read_write = "https://www.googleapis.com/auth/calendar"

    def __init__(self, scope: str) -> None:
        """Store the scope for this access level."""
        self._scope = scope

    @property
    def scope(self) -> str:
        """Return the Google Calendar OAuth scope."""
        return self._scope


DEFAULT_FEATURE_ACCESS = FeatureAccess.read_write
