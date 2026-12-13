"""Backup-Plattform: Schreiben pausieren und WAL leeren, damit die Datei stimmt.

Die Pause endet auch ohne `async_post_backup` nach höchstens 30 Minuten.
"""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .kern.daten.fehler import DatenbankFehler

_LOGGER = logging.getLogger(__name__)


async def async_pre_backup(hass: HomeAssistant) -> None:
    """Datenbank vorbereiten; gelingt das nicht, bricht die Sicherung ab."""
    # Eine nicht geladene Datenbank ist geschlossen und damit konsistent.
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        laufzeit = entry.runtime_data
        try:
            await hass.async_add_executor_job(laufzeit.datenbank.sicherung_vorbereiten)
        except DatenbankFehler as err:
            laufzeit.sicherung.status = "fehler"
            _LOGGER.error(
                "Die Sicherung konnte nicht vorbereitet werden (%s)",
                type(err).__name__,
            )
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="sicherung_nicht_moeglich"
            ) from None
        laufzeit.sicherung.beginn = dt_util.utcnow()
        laufzeit.sicherung.ende = None
        laufzeit.sicherung.status = None


async def async_post_backup(hass: HomeAssistant) -> None:
    """Angehaltene Aufträge weiterlaufen lassen."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        laufzeit = entry.runtime_data
        laufzeit.datenbank.sicherung_beenden()
        laufzeit.sicherung.ende = dt_util.utcnow()
        if laufzeit.sicherung.status != "fehler":
            laufzeit.sicherung.status = "ok"
