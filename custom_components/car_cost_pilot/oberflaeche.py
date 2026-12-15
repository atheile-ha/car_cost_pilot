"""Auslieferung der Oberfläche: statische Dateien und Seitenleisteneintrag."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

PANEL_KENNUNG = DOMAIN
_ORDNER = Path(__file__).parent / "frontend"


async def _version(hass: HomeAssistant) -> str:
    return str((await async_get_integration(hass, DOMAIN)).version)


async def async_pfad_registrieren(hass: HomeAssistant) -> None:
    """Den Ordner `frontend/` unter einem versionierten Pfad ausliefern."""
    url = f"/{DOMAIN}_static/{await _version(hass)}"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(url, str(_ORDNER), cache_headers=True)]
    )


async def async_panel_registrieren(hass: HomeAssistant) -> None:
    """Seitenleisteneintrag anlegen; die Konfiguration enthält nur die Version."""
    version = await _version(hass)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_KENNUNG,
        webcomponent_name="car-cost-pilot-panel",
        sidebar_title="Car Cost Pilot",
        sidebar_icon="mdi:car-info",
        module_url=f"/{DOMAIN}_static/{version}/panel.js",
        embed_iframe=False,
        require_admin=False,
        config={"version": version},
    )


def panel_entfernen(hass: HomeAssistant) -> None:
    """Seitenleisteneintrag entfernen, auch wenn er fehlt."""
    frontend.async_remove_panel(hass, PANEL_KENNUNG, warn_if_unknown=False)
