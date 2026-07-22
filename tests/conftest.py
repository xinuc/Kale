"""Pytest fixtures for Kale tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

# pytest-homeassistant-custom-component pins the `custom_components` namespace to
# its bundled testing_config, so neither raw imports nor Home Assistant's loader
# find this repo's integration. Add our path to the namespace so both do.
import custom_components  # noqa: E402

_REPO_CC = str(_ROOT / "custom_components")
if _REPO_CC not in list(custom_components.__path__):
    custom_components.__path__.append(_REPO_CC)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading the Kale custom integration in every test."""
    yield
