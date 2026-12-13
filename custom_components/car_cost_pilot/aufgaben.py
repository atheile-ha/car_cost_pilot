"""Tägliche Aufgaben: Regeln buchen, Papierkorb und Protokoll bereinigen."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from datetime import date, datetime
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    TAGESLAUF_MINUTE,
    TAGESLAUF_STUNDE,
    TAGESLAUF_WIEDERHOLUNG_MINUTEN,
)
from .kern.daten import papierkorb, protokoll, regelbuchung, zugriff
from .kern.daten.fehler import NichtGefunden, SicherungLaeuft, UngueltigeDaten
from .kern.rechnen.typen import RechenFehler
from .laufzeit import (
    Aufgabenergebnis,
    Aufgabenstand,
    CarCostPilotConfigEntry,
    Laufzeit,
)
from .repairs import hinweis_anlegen, hinweis_entfernen

_LOGGER = logging.getLogger(__name__)


class _Abbruch(Exception):
    """Der Eintrag wird entladen: Der Lauf endet vor dem nächsten Auftrag."""


async def _auftrag(laufzeit: Laufzeit, funktion: Callable[[Any], Any]) -> Any:
    """`funktion(verbindung)` im Datenbank-Thread, solange der Eintrag geladen ist."""
    if laufzeit.aufgaben.beendet:
        raise _Abbruch
    # Während einer Sicherungspause geht nichts an den Datenbank-Thread.
    if laufzeit.datenbank.pausiert:
        raise SicherungLaeuft
    return await asyncio.wrap_future(
        laufzeit.datenbank.ausfuehren(funktion, nicht_warten=True)
    )


async def _regeln(laufzeit: Laufzeit, heute: date, jetzt: datetime) -> Aufgabenergebnis:
    """Jede Regel in einem eigenen Auftrag buchen."""
    kontext = zugriff.Kontext(benutzer=None, zeitpunkt=jetzt, quelle="regel")
    anzahl = 0
    ungueltig = 0
    fehlerart = None
    for regel_id in await _auftrag(laufzeit, regelbuchung.aktive_regeln):
        try:
            anzahl += await _auftrag(
                laufzeit,
                lambda v, r=regel_id: regelbuchung.regel_buchen(v, r, heute, kontext),
            )
        except (RechenFehler, UngueltigeDaten) as err:
            ungueltig += 1
            _LOGGER.warning(
                "Wiederkehrende Regel %s nicht verarbeitet (%s)",
                regel_id,
                type(err).__name__,
            )
        except NichtGefunden:
            continue
        except (_Abbruch, SicherungLaeuft):
            raise
        except Exception as err:
            fehlerart = type(err).__name__
    status = "ok" if fehlerart is None else "fehler"
    return Aufgabenergebnis(status, anzahl, ungueltig, fehlerart)


async def _papierkorb(
    laufzeit: Laufzeit, heute: date, jetzt: datetime
) -> Aufgabenergebnis:
    kontext = zugriff.Kontext(benutzer=None, zeitpunkt=jetzt)
    anzahl = await _auftrag(laufzeit, lambda v: papierkorb.bereinigen(v, kontext))
    return Aufgabenergebnis("ok", anzahl)


async def _protokoll(
    laufzeit: Laufzeit, heute: date, jetzt: datetime
) -> Aufgabenergebnis:
    anzahl = await _auftrag(laufzeit, lambda v: protokoll.bereinigen(v, jetzt))
    return Aufgabenergebnis("ok", anzahl)


_AUFGABEN: tuple[
    tuple[str, Callable[..., Coroutine[Any, Any, Aufgabenergebnis]]], ...
] = (
    ("regeln", _regeln),
    ("papierkorb", _papierkorb),
    ("protokoll", _protokoll),
)


@callback
def _hinweise_abgleichen(
    hass: HomeAssistant, ergebnisse: dict[str, Aufgabenergebnis]
) -> None:
    if ungueltig := ergebnisse["regeln"].ungueltig:
        hinweis_anlegen(
            hass,
            "regel_ungueltig",
            ir.IssueSeverity.WARNING,
            platzhalter={"anzahl": str(ungueltig)},
        )
    else:
        hinweis_entfernen(hass, "regel_ungueltig")
    if any(ergebnis.status == "fehler" for ergebnis in ergebnisse.values()):
        hinweis_anlegen(hass, "tagesaufgaben_fehlgeschlagen", ir.IssueSeverity.WARNING)
    else:
        hinweis_entfernen(hass, "tagesaufgaben_fehlgeschlagen")


@callback
def _wiederholung_abbestellen(stand: Aufgabenstand) -> None:
    if stand.wiederholung is not None:
        stand.wiederholung()
        stand.wiederholung = None


async def _lauf(
    hass: HomeAssistant, laufzeit: Laufzeit, spaeter: Callable[[], None]
) -> None:
    """Alle Aufgaben nacheinander; eine fehlgeschlagene hält die übrigen nicht auf.

    In einer Sicherungspause wird nicht gewartet, sondern der Lauf mit `spaeter`
    verschoben.
    """
    stand = laufzeit.aufgaben
    stand.laeuft = True
    try:
        heute = dt_util.now().date()
        jetzt = dt_util.utcnow()
        ergebnisse: dict[str, Aufgabenergebnis] = {}
        for name, aufgabe in _AUFGABEN:
            try:
                ergebnis = await aufgabe(laufzeit, heute, jetzt)
            except _Abbruch:
                return
            except SicherungLaeuft:
                stand.ergebnisse = {
                    name: Aufgabenergebnis("verschoben", 0) for name, _ in _AUFGABEN
                }
                spaeter()
                return
            except Exception as err:
                ergebnis = Aufgabenergebnis("fehler", 0, fehlerart=type(err).__name__)
            if stand.beendet:
                return
            if ergebnis.status == "fehler":
                _LOGGER.error(
                    "Tägliche Aufgabe %s fehlgeschlagen (%s)", name, ergebnis.fehlerart
                )
            ergebnisse[name] = ergebnis
        stand.ergebnisse = ergebnisse
        stand.letzter_lauf = jetzt
        # Kennzahlen vergangener Tage werden nicht mehr gebraucht.
        laufzeit.kennzahlen.clear()
        _hinweise_abgleichen(hass, ergebnisse)
    finally:
        stand.laeuft = False


@callback
def async_einplanen(hass: HomeAssistant, entry: CarCostPilotConfigEntry) -> None:
    """Lauf nach dem Start von Home Assistant und täglich zur festen Ortszeit."""

    @callback
    def starten(*_: Any) -> None:
        stand = entry.runtime_data.aufgaben
        if stand.laeuft or stand.beendet:
            return
        _wiederholung_abbestellen(stand)
        entry.async_create_background_task(
            hass,
            _lauf(hass, entry.runtime_data, spaeter),
            f"{DOMAIN}_tagesaufgaben",
        )

    @callback
    def spaeter() -> None:
        stand = entry.runtime_data.aufgaben
        _wiederholung_abbestellen(stand)
        stand.wiederholung = async_call_later(
            hass, TAGESLAUF_WIEDERHOLUNG_MINUTEN * 60, starten
        )

    stand = entry.runtime_data.aufgaben
    entry.async_on_unload(lambda: _wiederholung_abbestellen(stand))

    entry.async_on_unload(async_at_started(hass, starten))
    entry.async_on_unload(
        async_track_time_change(
            hass, starten, hour=TAGESLAUF_STUNDE, minute=TAGESLAUF_MINUTE, second=0
        )
    )
