"""Laufzeitdaten des Eintrags (`entry.runtime_data`); sie liegen nur im Speicher."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.singleton import singleton

from .const import DOMAIN
from .kern.daten.verbindung import Datenbank


@dataclass(slots=True)
class Aufgabenergebnis:
    """Ergebnis einer täglichen Aufgabe; `fehlerart` ist nur ein Klassenname."""

    status: str
    anzahl: int
    ungueltig: int = 0
    fehlerart: str | None = None


@dataclass(slots=True)
class Aufgabenstand:
    """Stand der täglichen Aufgaben seit dem Start."""

    letzter_lauf: datetime | None = None
    ergebnisse: dict[str, Aufgabenergebnis] = field(default_factory=dict)
    laeuft: bool = False
    beendet: bool = False
    # Abbestellen des Laufs, der wegen einer Sicherung verschoben wurde
    wiederholung: Callable[[], None] | None = None


@dataclass(slots=True)
class Sicherungsstand:
    """Letzte Sicherung von Home Assistant seit dem Start."""

    beginn: datetime | None = None
    ende: datetime | None = None
    status: str | None = None


@dataclass(frozen=True, slots=True)
class Vorschau:
    """Hochgeladene Importdatei bis zum Einspielen."""

    import_id: str
    benutzer_id: str
    inhalt: dict
    gueltig: bool
    gueltig_bis: datetime


@dataclass(frozen=True, slots=True)
class Export:
    """Erzeugter Export bis zum einmaligen Abruf."""

    schluessel: str
    daten: bytes
    dateiname: str
    gueltig_bis: datetime


@dataclass(slots=True)
class Laufzeit:
    """Alles, was zu einem geladenen Eintrag gehört."""

    datenbank: Datenbank
    aufgaben: Aufgabenstand = field(default_factory=Aufgabenstand)
    sicherung: Sicherungsstand = field(default_factory=Sicherungsstand)
    # Ungefilterte Kennzahlen je (Fahrzeug, Tag) mit dem Änderungsstand
    kennzahlen: dict[tuple[str, date], tuple[int, dict]] = field(default_factory=dict)
    vorschau: Vorschau | None = None
    export: Export | None = None


type CarCostPilotConfigEntry = ConfigEntry[Laufzeit]


@singleton(f"{DOMAIN}_lebenszyklus")
@callback
def lebenszyklus_sperre(hass: HomeAssistant) -> asyncio.Lock:
    """Sperre für Migration und Neuladen; sie überdauert das Entladen."""
    return asyncio.Lock()


def datenbank_pfad(hass: HomeAssistant) -> Path:
    """Datei der Datenbank im Konfigurationsverzeichnis."""
    return Path(hass.config.path(DOMAIN, f"{DOMAIN}.db"))
