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
_LISTENWERT_MAX = 60
_KRAFTSTOFFARTEN = ("benzin", "diesel", "lpg", "cng")
_STUFE = {"ab_km", "aufschlag_cent"}
_STUFE_MIT_SCHRITT = _STUFE | {"schritt_ueber_km", "schritt_cent", "schritt_km"}


def _ungueltig(spalte: str) -> UngueltigeDaten:
    return UngueltigeDaten(f"Ungültiger Wert in Spalte {spalte}.", spalte)


ungueltig = _ungueltig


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


def listenwert(wert: Any) -> bool:
    """Wert einer Auswahlliste: nicht leer, ohne Rand-Leerraum, höchstens 60 Zeichen."""
    return (
        isinstance(wert, str)
        and bool(wert)
        and wert == wert.strip()
        and len(wert) <= _LISTENWERT_MAX
    )


def _liste(wert: Any) -> bool:
    return _tags(wert) and all(listenwert(text) for text in wert)


def _fuellstand(wert: Any) -> bool:
    return _ganzzahl(wert) and 1 <= wert <= 100


def _fuellstand_vorher(wert: Any) -> bool:
    return _ganzzahl(wert) and 0 <= wert <= 99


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
            and position.keys() - {"material"} == {"bezeichnung", "betrag_cent"}
            and isinstance(position.get("material"), str | None)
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


def _schritte_gueltig(stufe: Mapping[str, int]) -> bool:
    return "schritt_km" not in stufe or (
        stufe["schritt_km"] > 0
        and stufe["schritt_ueber_km"] >= 0
        and stufe["schritt_cent"] >= 0
    )


def _stufen(wert: Any) -> bool:
    return (
        isinstance(wert, list)
        and all(
            isinstance(stufe, dict)
            and stufe.keys() in (_STUFE, _STUFE_MIT_SCHRITT)
            and all(_ganzzahl(zahl) for zahl in stufe.values())
            and _schritte_gueltig(stufe)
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


_KOSTENFELDER = ("unterart", "km", "durchgefuehrt_von", "material", "bemerkung")
_PROFILFELDER = {
    "tankung": frozenset({"anzeige_verbrauch", "kraftstoffsorte", "tags", "kommentar"}),
    "kostenposten": frozenset(_KOSTENFELDER),
    "wartung": frozenset(_KOSTENFELDER),
}


def _pflichtfelder(wert: Any) -> bool:
    """Je Schlüssel eine Liste eindeutiger, erlaubter Feldnamen."""
    return (
        isinstance(wert, dict)
        and wert.keys() <= _PROFILFELDER.keys()
        and all(
            isinstance(felder, list)
            and all(isinstance(f, str) and f in _PROFILFELDER[k] for f in felder)
            and len(set(felder)) == len(felder)
            for k, felder in wert.items()
        )
    )


_WAEHRUNG = _muster("[A-Z]{3}")

# Kategorien laut Schema, je eine Liste von Unterarten
_KATEGORIEN = frozenset(
    {
        "behoerde",
        "versicherung",
        "leasing_miete",
        "pflege",
        "wartung",
        "sonstiges",
        "dienstwagen",
        "einnahme",
        "einnahme_energie",
    }
)


def _je_gruppe(wert: Any, gruppen: frozenset[str] | tuple[str, ...]) -> bool:
    return (
        isinstance(wert, dict)
        and wert.keys() <= set(gruppen)
        and all(_liste(liste) for liste in wert.values())
    )


def _kategorien(wert: Any) -> bool:
    """Jede Kategorie genau einmal; Name 1 bis 60 Zeichen oder `null`."""
    return (
        isinstance(wert, list)
        and all(
            isinstance(eintrag, dict)
            and eintrag.keys() == {"schluessel", "name", "aktiv"}
            and isinstance(eintrag["schluessel"], str)
            and isinstance(eintrag["aktiv"], bool)
            and (
                eintrag["name"] is None
                or (
                    isinstance(eintrag["name"], str)
                    and 1 <= len(eintrag["name"]) <= _LISTENWERT_MAX
                )
            )
            for eintrag in wert
        )
        and {eintrag["schluessel"] for eintrag in wert} == _KATEGORIEN
        and len(wert) == len(_KATEGORIEN)
        and any(eintrag["aktiv"] for eintrag in wert)
    )


def auswahlliste(schluessel: str, wert: Any) -> None:
    """Listen aus eindeutigen, nicht leeren Texten; je Gruppe, wo es Gruppen gibt."""
    if schluessel == "auswahl_tags":
        gueltig = _liste(wert)
    elif schluessel == "auswahl_kraftstoffsorten":
        gueltig = _je_gruppe(wert, _KRAFTSTOFFARTEN)
    elif schluessel == "auswahl_unterarten":
        gueltig = _je_gruppe(wert, _KATEGORIEN)
    elif schluessel == "auswahl_kategorien":
        gueltig = _kategorien(wert)
    else:
        return
    if not gueltig:
        raise _ungueltig("werte")


_REGELN: dict[tuple[str, str], Callable[[Any], bool]] = {
    ("fahrzeug", "quelle_kraftstoff"): _energiequelle,
    ("fahrzeug", "quelle_strom"): _energiequelle,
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
    ("tankung", "fuellstand_prozent"): _fuellstand,
    ("tankung", "fuellstand_vorher_prozent"): _fuellstand_vorher,
    ("tankung", "tags"): _tags,
    ("tankung", "merker"): _merker(_MERKER_TANKUNG),
    ("ladung", "start"): _zeitpunkt,
    ("ladung", "ende"): _zeitpunkt,
    ("ladung", "waehrung"): _WAEHRUNG,
    ("ladung", "kurs_eur"): _kurs,
    ("ladung", "land"): _muster("[A-Z]{2}"),
    ("ladung", "anzeige_verbrauch"): _dezimal,
    ("ladung", "tags"): _tags,
    ("ladung", "merker"): _merker(_MERKER_LADUNG),
    ("kostenposten", "tags"): _tags,
    ("kostenposten", "positionen"): _positionen,
    ("kostenposten", "leistung_von"): _datum,
    ("kostenposten", "leistung_bis"): _datum,
    ("kostenposten", "regel_faellig_am"): _datum,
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


def _hat_belege(v: sqlite3.Connection, tabelle: str, fahrzeug_id: str) -> bool:
    """Ob es Einträge außerhalb des Papierkorbs gibt; `tabelle` ist fest."""
    return (
        v.execute(
            f"SELECT 1 FROM {tabelle} WHERE fahrzeug_id = ? AND geloescht_am IS NULL",
            (fahrzeug_id,),
        ).fetchone()
        is not None
    )


def _antrieb_aendern(
    v: sqlite3.Connection,
    datensatz: Mapping[str, Any],
    werte: Mapping[str, Any],
    fahrzeug_id: str,
) -> None:
    """Vorhandene Tankungen und Ladungen müssen zum neuen Antrieb passen."""
    if not {"antrieb", "kraftstoffart"} & werte.keys():
        return
    if datensatz.get("kraftstoffart") == "strom" and _hat_belege(
        v, "tankung", fahrzeug_id
    ):
        raise _ungueltig("kraftstoffart" if "kraftstoffart" in werte else "antrieb")
    if datensatz.get("antrieb") not in ("elektro", "phev") and _hat_belege(
        v, "ladung", fahrzeug_id
    ):
        raise _ungueltig("antrieb")


# (Spalte, Wert, dann nötige Spalte, fester Grund)
_PFLICHT_BESITZ = (
    ("art", "kauf", "kaufpreis_cent", "kaufpreis_fehlt"),
    ("art", "leasing_miete", "rate_cent", "rate_fehlt"),
    ("km_modell", "staffel", "staffel_id", "staffel_fehlt"),
)


def _besitz_vollstaendig(datensatz: Mapping[str, Any]) -> None:
    for spalte, wert, noetig, grund in _PFLICHT_BESITZ:
        if datensatz.get(spalte) == wert and datensatz.get(noetig) is None:
            raise UngueltigeDaten(f"Ungültiger Wert in Spalte {noetig}.", noetig, grund)


def _bezugsweg_passt(datensatz: Mapping[str, Any]) -> None:
    """Händler- und Privatkauf gibt es nur beim Kauf."""
    if datensatz.get("art") != "kauf" and datensatz.get("bezugsweg") in (
        "haendlerkauf",
        "privatkauf",
    ):
        raise UngueltigeDaten(
            "Ungültiger Wert in Spalte bezugsweg.",
            "bezugsweg",
            "bezugsweg_passt_nicht",
        )


def _ein_besitz(
    v: sqlite3.Connection, datensatz: Mapping[str, Any], eintrag_id: str
) -> None:
    """Höchstens ein Besitz außerhalb des Papierkorbs je Fahrzeug."""
    ende = datensatz.get("ende")
    vorhanden = v.execute(
        "SELECT (ende IS NULL OR ? <= ende) AND (? IS NULL OR beginn <= ?) FROM besitz"
        " WHERE fahrzeug_id = ? AND geloescht_am IS NULL AND id <> ?",
        (
            datensatz.get("beginn"),
            ende,
            ende,
            datensatz.get("fahrzeug_id"),
            eintrag_id,
        ),
    ).fetchone()
    if vorhanden:
        grund = "besitz_ueberlappt" if vorhanden[0] else "besitz_vorhanden"
        raise UngueltigeDaten(
            "Ungültiger Wert in Spalte fahrzeug_id.", "fahrzeug_id", grund
        )


def hat_kauf(v: sqlite3.Connection, fahrzeug_id: Any) -> bool:
    """Ob das Fahrzeug einen Besitz durch Kauf außerhalb des Papierkorbs hat."""
    return (
        v.execute(
            "SELECT 1 FROM besitz"
            " WHERE fahrzeug_id = ? AND art = 'kauf' AND geloescht_am IS NULL",
            (fahrzeug_id,),
        ).fetchone()
        is not None
    )


def _nur_bei_kauf(v: sqlite3.Connection, datensatz: Mapping[str, Any]) -> None:
    if not hat_kauf(v, datensatz.get("fahrzeug_id")):
        raise _ungueltig("fahrzeug_id")


def _art_mit_restwerten(
    v: sqlite3.Connection, datensatz: Mapping[str, Any], werte: Mapping[str, Any]
) -> None:
    """Die Besitzart bleibt Kauf, solange es Restwerte gibt."""
    if (
        "art" in werte
        and datensatz.get("art") != "kauf"
        and _hat_belege(v, "restwert", datensatz.get("fahrzeug_id"))
    ):
        raise _ungueltig("art")


def pruefen(
    v: sqlite3.Connection,
    tabelle: str,
    datensatz: Mapping[str, Any],
    werte: Mapping[str, Any],
    eintrag_id: str,
    neue_verweise: Mapping[str, Any] | None = None,
) -> None:
    """`werte` sind die neuen Angaben, `datensatz` der Stand nach der Änderung.

    Beim Ändern enthält `neue_verweise` nur die geänderten Angaben: Ein
    bestehender Verweis auf einen Eintrag im Papierkorb bleibt erlaubt.
    """
    if (
        tabelle == "fahrzeug"
        and "pflichtfelder" in werte
        and not _pflichtfelder(werte["pflichtfelder"])
    ):
        raise _ungueltig("pflichtfelder")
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

    if tabelle == "tankung":
        nachher = datensatz.get("fuellstand_prozent")
        vorher = datensatz.get("fuellstand_vorher_prozent")
        if datensatz.get("voll", 1):
            if nachher is not None:
                raise _ungueltig("fuellstand_prozent")
            if vorher is not None:
                raise _ungueltig("fuellstand_vorher_prozent")
        elif nachher is not None and vorher is not None and vorher >= nachher:
            raise _ungueltig("fuellstand_vorher_prozent")

    if tabelle in ("tankung", "ladung"):
        _antrieb_passt(v, tabelle, datensatz)
    elif tabelle == "fahrzeug":
        _antrieb_aendern(v, datensatz, werte, eintrag_id)
    elif tabelle == "besitz":
        _besitz_vollstaendig(datensatz)
        _bezugsweg_passt(datensatz)
        _ein_besitz(v, datensatz, eintrag_id)
        _art_mit_restwerten(v, datensatz, werte)
    elif tabelle == "restwert":
        _nur_bei_kauf(v, datensatz)

    verweise(v, datensatz if neue_verweise is None else neue_verweise)

    if tabelle == "bordcomputer":
        eco_coach(v, datensatz, eintrag_id)


def wiederherstellen(
    v: sqlite3.Connection,
    tabelle: str,
    datensatz: Mapping[str, Any],
    eintrag_id: str,
) -> None:
    """Regeln, die ein Eintrag aus dem Papierkorb wieder erfüllen muss."""
    verweise(v, datensatz)
    if tabelle in ("tankung", "ladung"):
        _antrieb_passt(v, tabelle, datensatz)
    elif tabelle == "besitz":
        _ein_besitz(v, datensatz, eintrag_id)
    elif tabelle == "restwert":
        _nur_bei_kauf(v, datensatz)
    elif tabelle == "bordcomputer":
        eco_coach(v, datensatz, eintrag_id)
