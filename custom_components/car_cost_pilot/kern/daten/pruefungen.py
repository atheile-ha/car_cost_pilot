"""Regeln, die der Code beim Anlegen und Ändern durchsetzt."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable, Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from .fehler import UngueltigeDaten

_MERKER_TANKUNG = frozenset(
    {"anzeige_geschaetzt", "km_geschaetzt", "tankinhalt_geschaetzt", "reset"}
)
_MERKER_LADUNG = frozenset({"anzeige_geschaetzt", "km_geschaetzt", "reset"})
_STUFE = {"ab_km", "aufschlag_cent"}
_STUFE_MIT_SCHRITT = _STUFE | {"schritt_ueber_km", "schritt_cent", "schritt_km"}


def _ungueltig(spalte: str) -> UngueltigeDaten:
    return UngueltigeDaten(f"Ungültiger Wert in Spalte {spalte}.")


def benutzer_id(wert: Any) -> None:
    """Benutzer-IDs stammen aus Home Assistant: 32 Zeichen aus [0-9a-f]."""
    if not isinstance(wert, str) or not re.fullmatch(r"[0-9a-f]{32}", wert):
        raise UngueltigeDaten("Ungültige Benutzer-ID.")


def _ganzzahl(wert: Any) -> bool:
    return isinstance(wert, int) and not isinstance(wert, bool)


def _aufsteigend(werte: list) -> bool:
    return all(links < rechts for links, rechts in zip(werte, werte[1:], strict=False))


def _datum(wert: Any) -> bool:
    if not isinstance(wert, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", wert):
        return False
    try:
        date.fromisoformat(wert)
    except ValueError:
        return False
    return True


def _zeitpunkt(wert: Any) -> bool:
    """ISO 8601 mit Zeitzone."""
    try:
        return datetime.fromisoformat(wert).tzinfo is not None
    except (TypeError, ValueError):
        return False


def _dezimal(wert: Any) -> bool:
    return isinstance(wert, str) and bool(re.fullmatch(r"[0-9]+(\.[0-9]+)?", wert))


def _kurs(wert: Any) -> bool:
    return _dezimal(wert) and Decimal(wert) > 0


def _muster(ausdruck: str) -> Callable[[Any], bool]:
    return lambda wert: isinstance(wert, str) and bool(re.fullmatch(ausdruck, wert))


def _tags(wert: Any) -> bool:
    return (
        isinstance(wert, list)
        and all(isinstance(text, str) and text for text in wert)
        and len(set(wert)) == len(wert)
    )


def _merker(erlaubt: frozenset[str]) -> Callable[[Any], bool]:
    return lambda wert: (
        isinstance(wert, list)
        and all(isinstance(text, str) and text in erlaubt for text in wert)
        and len(set(wert)) == len(wert)
    )


def _positionen(wert: Any) -> bool:
    return (
        isinstance(wert, list)
        and bool(wert)
        and all(
            isinstance(position, dict)
            and position.keys() == {"bezeichnung", "betrag_cent"}
            and isinstance(position["bezeichnung"], str)
            and _ganzzahl(position["betrag_cent"])
            for position in wert
        )
    )


def _betraege(wert: Any) -> bool:
    return (
        isinstance(wert, list)
        and bool(wert)
        and all(
            isinstance(betrag, dict)
            and betrag.keys() == {"ab", "betrag_cent"}
            and _datum(betrag["ab"])
            and _ganzzahl(betrag["betrag_cent"])
            for betrag in wert
        )
        and _aufsteigend([betrag["ab"] for betrag in wert])
    )


def _stufen(wert: Any) -> bool:
    return (
        isinstance(wert, list)
        and all(
            isinstance(stufe, dict)
            and stufe.keys() in (_STUFE, _STUFE_MIT_SCHRITT)
            and all(_ganzzahl(zahl) for zahl in stufe.values())
            for stufe in wert
        )
        and _aufsteigend([stufe["ab_km"] for stufe in wert])
    )


def _energiequelle(wert: Any) -> bool:
    return wert == {"typ": "manuell"} or (
        isinstance(wert, dict)
        and wert.keys() == {"typ", "domain", "fahrzeug_id"}
        and wert["typ"] == "integration"
        and isinstance(wert["domain"], str)
        and isinstance(wert["fahrzeug_id"], str)
    )


def _objekt(wert: Any) -> bool:
    return isinstance(wert, dict)


_WAEHRUNG = _muster("[A-Z]{3}")

_REGELN: dict[tuple[str, str], Callable[[Any], bool]] = {
    ("fahrzeug", "quelle_kraftstoff"): _energiequelle,
    ("fahrzeug", "quelle_strom"): _energiequelle,
    ("fahrzeug", "pflichtfelder"): _objekt,
    ("staffel", "stufen"): _stufen,
    ("besitz", "zinssatz"): _dezimal,
    ("besitz", "satz_mehr_eur_km"): _dezimal,
    ("besitz", "satz_minder_eur_km"): _dezimal,
    ("regel", "betraege"): _betraege,
    ("tankung", "zeitpunkt"): _zeitpunkt,
    ("tankung", "kurs_eur"): _kurs,
    ("tankung", "waehrung"): _WAEHRUNG,
    ("tankung", "land"): _muster("[A-Z]{2}"),
    ("tankung", "anzeige_verbrauch"): _dezimal,
    ("tankung", "tags"): _tags,
    ("tankung", "merker"): _merker(_MERKER_TANKUNG),
    ("ladung", "start"): _zeitpunkt,
    ("ladung", "ende"): _zeitpunkt,
    ("ladung", "waehrung"): _WAEHRUNG,
    ("ladung", "tags"): _tags,
    ("ladung", "merker"): _merker(_MERKER_LADUNG),
    ("kostenposten", "tags"): _tags,
    ("kostenposten", "positionen"): _positionen,
    ("bordcomputer", "verbrauch"): _dezimal,
    ("bordcomputer", "drive_score"): _dezimal,
}


def verweise(v: sqlite3.Connection, datensatz: Mapping[str, Any]) -> None:
    """Kein Verweis auf ein Fahrzeug, eine Staffel oder Regel im Papierkorb."""
    for spalte, ziel in (
        ("fahrzeug_id", "fahrzeug"),
        ("staffel_id", "staffel"),
        ("regel_id", "regel"),
    ):
        if v.execute(
            f"SELECT 1 FROM {ziel} WHERE id = ? AND geloescht_am IS NOT NULL",
            (datensatz.get(spalte),),
        ).fetchone():
            raise _ungueltig(spalte)


def eco_coach(
    v: sqlite3.Connection, datensatz: Mapping[str, Any], eintrag_id: str
) -> None:
    """Eco-Coach-Werte: Monatserster, höchstens einer je Fahrzeug und Monat."""
    if datensatz.get("art") != "eco_coach":
        return
    datum = str(datensatz.get("datum"))
    if (
        not datum.endswith("-01")
        or v.execute(
            "SELECT 1 FROM bordcomputer WHERE art = 'eco_coach'"
            " AND geloescht_am IS NULL AND fahrzeug_id = ? AND datum = ? AND id <> ?",
            (datensatz.get("fahrzeug_id"), datum, eintrag_id),
        ).fetchone()
    ):
        raise _ungueltig("datum")


def _antrieb_passt(
    v: sqlite3.Connection, tabelle: str, datensatz: Mapping[str, Any]
) -> None:
    fahrzeug = v.execute(
        "SELECT antrieb, kraftstoffart FROM fahrzeug WHERE id = ?",
        (datensatz.get("fahrzeug_id"),),
    ).fetchone()
    if fahrzeug is None:
        return
    antrieb, kraftstoffart = fahrzeug
    if (tabelle == "tankung" and kraftstoffart == "strom") or (
        tabelle == "ladung" and antrieb not in ("elektro", "phev")
    ):
        raise _ungueltig("fahrzeug_id")


def pruefen(
    v: sqlite3.Connection,
    tabelle: str,
    datensatz: Mapping[str, Any],
    werte: Mapping[str, Any],
    eintrag_id: str,
) -> None:
    """`werte` sind die neuen Angaben, `datensatz` der Stand nach der Änderung."""
    for spalte, wert in werte.items():
        regel = _REGELN.get((tabelle, spalte))
        if regel is not None and wert is not None and not regel(wert):
            raise _ungueltig(spalte)

    positionen = datensatz.get("positionen")
    if positionen is not None and sum(
        position["betrag_cent"] for position in positionen
    ) != datensatz.get("betrag_cent"):
        raise _ungueltig("positionen")

    if tabelle == "ladung":
        start, ende = datensatz.get("start"), datensatz.get("ende")
        if (
            start is not None
            and ende is not None
            and datetime.fromisoformat(ende) < datetime.fromisoformat(start)
        ):
            raise _ungueltig("ende")
        # Bei manuellen Ladungen wird die SOC-Energie zur Laufzeit berechnet.
        if datensatz.get("wh_soc") is not None and (
            datensatz.get("herkunft") != "integration"
        ):
            raise _ungueltig("wh_soc")

    if tabelle in ("tankung", "ladung"):
        _antrieb_passt(v, tabelle, datensatz)

    verweise(v, datensatz)

    if tabelle == "bordcomputer":
        eco_coach(v, datensatz, eintrag_id)
