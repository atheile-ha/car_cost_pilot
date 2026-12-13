"""Laufzeitdaten des Eintrags (`entry.runtime_data`); sie liegen nur im Speicher."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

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


@dataclass(slots=True)
class Sicherungsstand:
    """Letzte Sicherung von Home Assistant seit dem Start."""

    beginn: datetime | None = None
    ende: datetime | None = None
    status: str | None = None


@dataclass(slots=True)
class Laufzeit:
    """Alles, was zu einem geladenen Eintrag gehört."""

    datenbank: Datenbank
    aufgaben: Aufgabenstand = field(default_factory=Aufgabenstand)
    sicherung: Sicherungsstand = field(default_factory=Sicherungsstand)


type CarCostPilotConfigEntry = ConfigEntry[Laufzeit]


def datenbank_pfad(hass: HomeAssistant) -> Path:
    """Datei der Datenbank im Konfigurationsverzeichnis."""
    return Path(hass.config.path(DOMAIN, f"{DOMAIN}.db"))
