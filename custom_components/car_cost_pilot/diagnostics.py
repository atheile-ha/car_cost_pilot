"""Diagnose: technische Kennzahlen, keine Inhalte und keine Pfade."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.redact import async_redact_data

from .const import DOMAIN, SCHWAERZEN
from .kern.daten import diagnose
from .laufzeit import Aufgabenstand, CarCostPilotConfigEntry, datenbank_pfad
from .repairs import offene_hinweise

_LOGGER = logging.getLogger(__name__)


def _version() -> str:
    """Version aus dem Manifest (blockierend)."""
    manifest = Path(__file__).with_name("manifest.json")
    return json.loads(manifest.read_text(encoding="utf-8"))["version"]


def _als_text(zeitpunkt: datetime | None) -> str | None:
    return None if zeitpunkt is None else zeitpunkt.isoformat()


def _tagesaufgaben(stand: Aufgabenstand) -> dict[str, Any]:
    ergebnis: dict[str, Any] = {"letzter_lauf": _als_text(stand.letzter_lauf)}
    for name, aufgabe in stand.ergebnisse.items():
        werte: dict[str, Any] = {"status": aufgabe.status, "anzahl": aufgabe.anzahl}
        if name == "regeln":
            werte["ungueltig"] = aufgabe.ungueltig
        werte["fehlerart"] = aufgabe.fehlerart
        ergebnis[name] = werte
    return ergebnis


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: CarCostPilotConfigEntry
) -> dict[str, Any]:
    """Zustand des Eintrags; ohne geladenen Eintrag bleibt die Datei unberührt."""
    if entry.state is not ConfigEntryState.LOADED:
        return {
            "geladen": False,
            "zustand": entry.state.value,
            "reparaturhinweise": offene_hinweise(hass),
        }
    laufzeit = entry.runtime_data
    pfad = datenbank_pfad(hass)
    try:
        zustand = await asyncio.wrap_future(
            laufzeit.datenbank.ausfuehren(lambda v: diagnose.zustand(v, pfad))
        )
    except Exception as err:
        # Datenbank- und Dateisystemfehler nennen Pfade und Ursachen.
        _LOGGER.error(
            "Die Diagnose konnte nicht erstellt werden (%s)", type(err).__name__
        )
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="diagnose_nicht_moeglich"
        ) from None
    sicherung = laufzeit.sicherung
    ergebnis = {
        "geladen": True,
        "integration_version": await hass.async_add_executor_job(_version),
        **zustand,
        "tagesaufgaben": _tagesaufgaben(laufzeit.aufgaben),
        "sicherung": {
            "beginn": _als_text(sicherung.beginn),
            "ende": _als_text(sicherung.ende),
            "status": sicherung.status,
        },
        "reparaturhinweise": offene_hinweise(hass),
    }
    # Zweite Sicherung, falls doch einmal Inhalte oder Pfade hineingeraten.
    return async_redact_data(ergebnis, SCHWAERZEN)
