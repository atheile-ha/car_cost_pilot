"""Datenbankzeilen (Form wie beim Lesen) in Eingabetypen umwandeln."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import date, datetime, tzinfo
from decimal import Decimal
from typing import Any

from .typen import (
    Besitz,
    Fahrzeug,
    Fahrzeugdaten,
    Kostenposten,
    Regel,
    Restwert,
    Tankung,
    UngueltigeEingabe,
)

Zeile = Mapping[str, Any]


def _unlesbar(spalte: str) -> UngueltigeEingabe:
    return UngueltigeEingabe(f"Unlesbarer Wert in Spalte {spalte}.")


def _datum(wert: Any, spalte: str) -> date:
    if isinstance(wert, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", wert):
        try:
            return date.fromisoformat(wert)
        except ValueError:
            pass
    raise _unlesbar(spalte)


def _zeitpunkt(wert: Any, spalte: str) -> datetime:
    try:
        zeitpunkt = datetime.fromisoformat(wert)
    except (TypeError, ValueError):
        raise _unlesbar(spalte) from None
    if zeitpunkt.tzinfo is None:
        raise _unlesbar(spalte)
    return zeitpunkt


def _dezimal(wert: Any, spalte: str) -> Decimal | None:
    if wert is None:
        return None
    if isinstance(wert, str) and re.fullmatch(r"[0-9]+(\.[0-9]+)?", wert):
        return Decimal(wert)
    raise _unlesbar(spalte)


def _vorhandene(zeilen: Iterable[Zeile]) -> list[Zeile]:
    """Zeilen außerhalb des Papierkorbs."""
    return [z for z in zeilen if z["geloescht_am"] is None]


def _besitz(z: Zeile) -> Besitz:
    return Besitz(
        id=z["id"],
        art=z["art"],
        beginn=_datum(z["beginn"], "beginn"),
        km_beginn=z["km_beginn"],
        ende=None if z["ende"] is None else _datum(z["ende"], "ende"),
        ende_geplant=bool(z["ende_geplant"]),
        kaufpreis_cent=z["kaufpreis_cent"],
        verkaufspreis_cent=z["verkaufspreis_cent"],
        km_modell=z["km_modell"],
    )


def _tankung(z: Zeile, zeitzone: tzinfo) -> Tankung:
    zeitpunkt = _zeitpunkt(z["zeitpunkt"], "zeitpunkt")
    return Tankung(
        id=z["id"],
        zeitpunkt=zeitpunkt,
        datum=zeitpunkt.astimezone(zeitzone).date(),
        km=z["km"],
        menge_ml=z["menge_ml"],
        betrag_cent=z["betrag_cent"],
        voll=bool(z["voll"]),
        anzeige_verbrauch=_dezimal(z["anzeige_verbrauch"], "anzeige_verbrauch"),
        merker=frozenset(z["merker"]),
        waehrung=z["waehrung"],
        original_betrag_cent=z["original_betrag_cent"],
        kurs_eur=_dezimal(z["kurs_eur"], "kurs_eur"),
        fuellstand_prozent=z.get("fuellstand_prozent"),
        fuellstand_vorher_prozent=z.get("fuellstand_vorher_prozent"),
    )


def _posten(z: Zeile) -> Kostenposten:
    von, bis = z["leistung_von"], z["leistung_bis"]
    return Kostenposten(
        id=z["id"],
        datum=_datum(z["datum"], "datum"),
        kategorie=z["kategorie"],
        betrag_cent=z["betrag_cent"],
        km=z["km"],
        leistung_von=None if von is None else _datum(von, "leistung_von"),
        leistung_bis=None if bis is None else _datum(bis, "leistung_bis"),
        status=z["status"],
    )


def _restwert(z: Zeile) -> Restwert:
    return Restwert(
        id=z["id"],
        datum=_datum(z["datum"], "datum"),
        wert_cent=z["wert_cent"],
        erstellt_am=_zeitpunkt(z["erstellt_am"], "erstellt_am"),
    )


def fahrzeugdaten_aus_zeilen(
    fahrzeug: Zeile,
    besitze: Iterable[Zeile],
    tankungen: Iterable[Zeile],
    kostenposten: Iterable[Zeile],
    restwerte: Iterable[Zeile],
    zeitzone: tzinfo,
) -> Fahrzeugdaten:
    """Eingaben eines Fahrzeugs; Zeilen im Papierkorb werden übergangen."""
    if fahrzeug["typ"] == "szenario":
        raise UngueltigeEingabe("Spalte typ: Szenarien werden nicht berechnet.")
    return Fahrzeugdaten(
        fahrzeug=Fahrzeug(
            id=fahrzeug["id"],
            antrieb=fahrzeug["antrieb"],
            kraftstoffart=fahrzeug["kraftstoffart"],
            anzeige_bezug=fahrzeug["anzeige_bezug"],
            mindest_km_verlauf=fahrzeug["mindest_km_verlauf"],
            tankvolumen_ml=fahrzeug["tankvolumen_ml"],
        ),
        besitze=tuple(_besitz(z) for z in _vorhandene(besitze)),
        tankungen=tuple(_tankung(z, zeitzone) for z in _vorhandene(tankungen)),
        kostenposten=tuple(_posten(z) for z in _vorhandene(kostenposten)),
        restwerte=tuple(_restwert(z) for z in _vorhandene(restwerte)),
    )


def regel_aus_zeile(zeile: Zeile) -> Regel:
    """Eine wiederkehrende Regel."""
    return Regel(
        id=zeile["id"],
        betraege=tuple(
            (_datum(eintrag["ab"], "betraege"), eintrag["betrag_cent"])
            for eintrag in zeile["betraege"]
        ),
        intervall_monate=zeile["intervall_monate"],
        faelligkeitstag=zeile["faelligkeitstag"],
        start=_datum(zeile["start"], "start"),
        ende=None if zeile["ende"] is None else _datum(zeile["ende"], "ende"),
        modus=zeile["modus"],
        leistungszeitraum=bool(zeile["leistungszeitraum"]),
    )
