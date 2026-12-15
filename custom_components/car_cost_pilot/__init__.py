"""Car Cost Pilot: reale Fahrzeugkosten erfassen und vergleichen."""

from __future__ import annotations

import logging

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from . import http, oberflaeche, services, websocket
from .aufgaben import async_einplanen
from .const import DOMAIN
from .kern.daten.fehler import DatenbankFehler, MigrationAngehalten, MigrationsFehler
from .kern.daten.verbindung import Datenbank
from .laufzeit import (
    CarCostPilotConfigEntry,
    Laufzeit,
    datenbank_pfad,
    lebenszyklus_sperre,
)
from .repairs import hinweis_anlegen, hinweis_entfernen

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# Fehler beim Öffnen: (Ausnahme, Hinweis, Schwere, behebbar); der erste Treffer gilt.
_STARTFEHLER = (
    (MigrationAngehalten, "migration_angehalten", ir.IssueSeverity.WARNING, True),
    (MigrationsFehler, "migration_fehlgeschlagen", ir.IssueSeverity.ERROR, False),
    (DatenbankFehler, "startpruefung_fehlgeschlagen", ir.IssueSeverity.ERROR, False),
)


async def _schliessen(hass: HomeAssistant, laufzeit: Laufzeit) -> None:
    """Tägliche Aufgaben beenden und die Datenbank schließen."""
    laufzeit.aufgaben.beendet = True
    try:
        await hass.async_add_executor_job(laufzeit.datenbank.schliessen)
    except DatenbankFehler as err:
        _LOGGER.error(
            "Die Datenbank konnte nicht sauber geschlossen werden (%s)",
            type(err).__name__,
        )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Befehle, Ansichten und Aktionen einmalig anmelden."""
    lebenszyklus_sperre(hass)
    websocket.async_registrieren(hass)
    http.async_registrieren(hass)
    services.async_registrieren(hass)
    await oberflaeche.async_pfad_registrieren(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: CarCostPilotConfigEntry
) -> bool:
    """Datenbank öffnen und die täglichen Aufgaben einplanen."""
    datenbank = Datenbank(datenbank_pfad(hass), uhr=dt_util.utcnow)
    try:
        await hass.async_add_executor_job(datenbank.oeffnen)
    except DatenbankFehler as err:
        kennung, schwere, behebbar = next(
            fall[1:] for fall in _STARTFEHLER if isinstance(err, fall[0])
        )
        # Nur der Klassenname: Meldung und Ursache können einen Pfad enthalten.
        _LOGGER.error(
            "Die Datenbank kann nicht geöffnet werden (%s)", type(err).__name__
        )
        hinweis_anlegen(hass, kennung, schwere, behebbar=behebbar)
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key=kennung
        ) from None

    for fall in _STARTFEHLER:
        hinweis_entfernen(hass, fall[1])
    laufzeit = entry.runtime_data = Laufzeit(datenbank)
    async_einplanen(hass, entry)

    async def beim_beenden(event: Event) -> None:
        await _schliessen(hass, laufzeit)

    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, beim_beenden)
    )
    await oberflaeche.async_panel_registrieren(hass)
    entry.async_on_unload(lambda: oberflaeche.panel_entfernen(hass))
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: CarCostPilotConfigEntry
) -> bool:
    """Eintrag entladen; die Daten bleiben erhalten."""
    await _schliessen(hass, entry.runtime_data)
    return True
