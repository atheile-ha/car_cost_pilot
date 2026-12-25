"""Gemeinsames für Befehle, Aktionen und HTTP-Ansichten.

Fehler erscheinen nach außen nur als feste Texte ohne Werte, Pfade und SQL.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, tzinfo
from decimal import Decimal
from typing import Any

from homeassistant.core import HomeAssistant

from ..const import DOMAIN
from ..kern.daten import berechtigung, zugriff
from ..kern.daten.fehler import (
    KeinZugriff,
    NichtGefunden,
    SicherungLaeuft,
    UngueltigeDaten,
)
from ..kern.rechnen.typen import RechenFehler
from ..laufzeit import Laufzeit

TEXT_KEIN_ZUGRIFF = "Keine Berechtigung."
TEXT_NICHT_GEFUNDEN = "Nicht gefunden."
TEXT_SICHERUNG = "Eine Sicherung läuft. Bitte in einigen Minuten erneut versuchen."
TEXT_NICHT_BEREIT = "Car Cost Pilot ist nicht geladen."
TEXT_INTERN = "Interner Fehler. Details im Protokoll von Home Assistant."
TEXT_VORSCHAU = "Vorschau ungültig oder abgelaufen."


class NichtBereit(Exception):
    """Kein geladener Eintrag."""


class EingabeFehler(Exception):
    """Die Eingabe passt nicht zum Schema; nur der Feldname wird genannt."""

    def __init__(self, feld: str) -> None:
        super().__init__(feld)
        self.feld = feld


class VorschauUngueltig(UngueltigeDaten):
    """Keine passende Vorschau für diesen Benutzer."""

    def __init__(self) -> None:
        super().__init__(TEXT_VORSCHAU)


def fehlerantwort(err: Exception) -> tuple[str, str] | None:
    """Code und fester Text zu einer erwarteten Ausnahme; sonst `None`."""
    if isinstance(err, KeinZugriff):
        return "unauthorized", TEXT_KEIN_ZUGRIFF
    if isinstance(err, EingabeFehler):
        return "invalid_format", f"Ungültige Eingabe: {err.feld}."
    if isinstance(err, NichtBereit):
        return "nicht_bereit", TEXT_NICHT_BEREIT
    if isinstance(err, SicherungLaeuft):
        return "sicherung_laeuft", TEXT_SICHERUNG
    if isinstance(err, NichtGefunden):
        return "not_found", TEXT_NICHT_GEFUNDEN
    if isinstance(err, UngueltigeDaten):
        angabe = err.grund or err.spalte
        text = f"Ungültige Angabe: {angabe}." if angabe else str(err)
        return "ungueltige_daten", text
    if isinstance(err, RechenFehler):
        # Meldungen des Rechenkerns nennen höchstens Spaltennamen.
        return "ungueltige_daten", str(err)
    return None


def geladene_laufzeit(hass: HomeAssistant) -> Laufzeit:
    """Laufzeitdaten des geladenen Eintrags."""
    eintraege = hass.config_entries.async_loaded_entries(DOMAIN)
    if not eintraege:
        raise NichtBereit
    return eintraege[0].runtime_data


def pause_pruefen(laufzeit: Laufzeit) -> None:
    """Während einer Sicherungspause wird sofort abgelehnt."""
    if laufzeit.datenbank.pausiert:
        raise SicherungLaeuft


async def im_auftrag(laufzeit: Laufzeit, funktion: Callable[[Any], Any]) -> Any:
    """`funktion(verbindung)` als eine Transaktion im Datenbank-Thread."""
    return await asyncio.wrap_future(
        laufzeit.datenbank.ausfuehren(funktion, nicht_warten=True)
    )


@dataclass(frozen=True, slots=True)
class Anfrage:
    """Was ein Befehl im Datenbank-Thread braucht."""

    v: Any  # Verbindung im Datenbank-Thread
    benutzer: berechtigung.Benutzer
    rechte: berechtigung.Rechte
    kontext: zugriff.Kontext
    laufzeit: Laufzeit
    heute: date
    zeitzone: tzinfo
    zusatz: Any = None


@dataclass(frozen=True, slots=True)
class Befehl:
    """Vorgang, Eingabeschema und Ausführung eines Befehls.

    `ausfuehren` läuft im Datenbank-Thread. `vorbereiten` und `nachbereiten`
    laufen im Event-Loop davor und nach erfolgreichem Abschluss.
    """

    vorgang: str
    schema: Any
    ausfuehren: Callable[[Anfrage, dict], Any]
    vorbereiten: Callable[[HomeAssistant], Awaitable[Any]] | None = None
    nachbereiten: Callable[[HomeAssistant, Any, Laufzeit, Any], Any] | None = None


def als_json(wert: Any) -> Any:
    """Dezimalwerte als Text, Datumsangaben in ISO 8601."""
    if isinstance(wert, dict):
        return {schluessel: als_json(inhalt) for schluessel, inhalt in wert.items()}
    if isinstance(wert, list | tuple):
        return [als_json(inhalt) for inhalt in wert]
    if isinstance(wert, Decimal):
        return format(wert, "f")
    if isinstance(wert, date):
        return wert.isoformat()
    return wert
