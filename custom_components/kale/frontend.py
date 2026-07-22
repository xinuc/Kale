"""Register the Kale sidebar panel (serves a self-contained JS module)."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

PANEL_URL_PATH = "kale"
JS_URL = "/kale_static/kale-panel.js"
ICON_URL = "/kale_static/kale-icon.png"


async def async_register_panel(hass: HomeAssistant) -> None:
    """Serve the panel JS and register it in the sidebar."""
    if "panel_custom" not in hass.config.components:
        await async_setup_component(hass, "panel_custom", {})
    js_path = Path(__file__).parent / "frontend" / "kale-panel.js"
    icon_path = Path(__file__).parent / "brand" / "icon.png"
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(JS_URL, str(js_path), False),
            StaticPathConfig(ICON_URL, str(icon_path), False),
        ]
    )
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name="kale-panel",
        module_url=JS_URL,
        sidebar_title="Kale",
        sidebar_icon="mdi:calendar-multiple",
        require_admin=False,
        embed_iframe=False,
        config={},
    )
