"""Import-level validation of every Kale module against real Home Assistant.

This resolves all `homeassistant.*` and `gcal_sync` imports, catching bad import
paths, renamed symbols, and class-definition errors that ``py_compile`` cannot.
"""

from __future__ import annotations

import importlib

import pytest

MODULES = [
    "custom_components.kale",
    "custom_components.kale.const",
    "custom_components.kale.store",
    "custom_components.kale.api",
    "custom_components.kale.application_credentials",
    "custom_components.kale.config_flow",
    "custom_components.kale.coordinator",
    "custom_components.kale.calendar",
]


@pytest.mark.parametrize("module_name", MODULES)
def test_module_imports(module_name: str) -> None:
    """Each module imports cleanly with Home Assistant installed."""
    importlib.import_module(module_name)


def test_key_symbols() -> None:
    """Spot-check the classes/constants the rest of the code relies on."""
    from custom_components.kale.config_flow import KaleFlowHandler, KaleOptionsFlow
    from custom_components.kale.const import DEFAULT_FEATURE_ACCESS, DOMAIN
    from custom_components.kale.coordinator import KaleCalendarCoordinator

    assert DOMAIN == "kale"
    assert KaleFlowHandler.DOMAIN == "kale"
    assert DEFAULT_FEATURE_ACCESS.scope.endswith("/auth/calendar")
    assert KaleOptionsFlow is not None
    assert KaleCalendarCoordinator is not None
