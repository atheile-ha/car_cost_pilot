"""Auslieferung der Oberfläche: statische Dateien und Seitenleisteneintrag."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

PANEL_KENNUNG = DOMAIN
_ORDNER = Path(__file__).parent / "frontend"
# Prüfsumme der ausgelieferten Dateien, einmal je Start berechnet.
_STAND: HassKey[str] = HassKey(f"{DOMAIN}_stand")


async def _version(hass: HomeAssistant) -> str:
    return str((await async_get_integration(hass, DOMAIN)).version)


def _stand(ordner: Path) -> str:
    summe = sha256()
    for name, datei in sorted(
        (d.relative_to(ordner).as_posix(), d) for d in ordner.rglob("*") if d.is_file()
    ):
        inhalt = datei.read_bytes()
        summe.update(f"{name}\0{len(inhalt)}\0".encode())
        summe.update(inhalt)
    return summe.hexdigest()[:10]


async def _pfad(hass: HomeAssistant) -> str:
    """Der Pfad wechselt mit der Version und mit jedem geänderten Inhalt."""
    return f"/{DOMAIN}_static/{await _version(hass)}-{hass.data[_STAND]}"


async def async_pfad_registrieren(hass: HomeAssistant) -> None:
    """Den Ordner `frontend/` unter einem Pfad je Stand ausliefern."""
    hass.data[_STAND] = await hass.async_add_executor_job(_stand, _ORDNER)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(await _pfad(hass), str(_ORDNER), cache_headers=True)]
    )


async def async_panel_registrieren(hass: HomeAssistant) -> None:
    """Seitenleisteneintrag anlegen; die Konfiguration nennt Version und Stand."""
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_KENNUNG,
        webcomponent_name="car-cost-pilot-panel",
        sidebar_title="Car Cost Pilot",
        sidebar_icon="mdi:car-info",
        module_url=f"{await _pfad(hass)}/panel.js",
        embed_iframe=False,
        require_admin=False,
        config={"version": await _version(hass), "stand": hass.data[_STAND]},
    )


def panel_entfernen(hass: HomeAssistant) -> None:
    """Seitenleisteneintrag entfernen, auch wenn er fehlt."""
    frontend.async_remove_panel(hass, PANEL_KENNUNG, warn_if_unknown=False)
