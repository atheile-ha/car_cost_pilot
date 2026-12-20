"""Benutzer, Rechte, Vorgänge, Feldfilter und Änderungsprüfung.

Einzige Stelle, an der Rechte entschieden werden. Was nicht ausdrücklich erlaubt
ist, wird abgelehnt oder weggelassen. Das Modul schreibt nichts ins Log.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any

from . import pruefungen, zugriff
from .fehler import NICHT_VORHANDEN, KeinZugriff, NichtGefunden, UngueltigeDaten


# ------------------------------------------------------------- Benutzer und Rechte
@dataclass(frozen=True, slots=True)
class Benutzer:
    """Angemeldeter Benutzer; ID und Admin-Status stammen aus Home Assistant."""

    id: str
    admin: bool

    def __post_init__(self) -> None:
        pruefungen.benutzer_id(self.id)
        if type(self.admin) is not bool:
            raise UngueltigeDaten("Die Admin-Angabe muss ein Wahrheitswert sein.")


@dataclass(frozen=True, slots=True)
class Rechte:
    """Die drei Rechte eines Benutzers."""

    verwalten: bool
    erfassen: bool
    finanzdetails: bool

    @property
    def zugriff(self) -> bool:
        """Mindestens ein Recht."""
        return self.verwalten or self.erfassen or self.finanzdetails


KEINE = Rechte(False, False, False)


def rechte_ermitteln(benutzer: Benutzer, eintrag: Mapping[str, Any] | None) -> Rechte:
    """Admins haben alle Rechte; sonst zählt im Eintrag nur genau `True`."""
    if benutzer.admin:
        return Rechte(True, True, True)
    if eintrag is None:
        return KEINE
    return Rechte(
        False,
        eintrag.get("erfassen") is True,
        eintrag.get("finanzdetails") is True,
    )


def rechte_laden(v: Any, benutzer: Benutzer) -> Rechte:
    """Rechte frisch aus der Datenbank lesen; läuft im Datenbank-Thread."""
    eintrag = None if benutzer.admin else zugriff.berechtigung_lesen(v, benutzer.id)
    return rechte_ermitteln(benutzer, eintrag)


# -------------------------------------------------------- Anforderungen, Vorgänge
class Anforderung(Enum):
    """Welche Rechte ein Vorgang verlangt."""

    JEDER = "jeder"
    ERFASSEN = "erfassen"
    FINANZDETAILS = "finanzdetails"
    ERFASSEN_ODER_FINANZDETAILS = "erfassen_oder_finanzdetails"
    ERFASSEN_UND_FINANZDETAILS = "erfassen_und_finanzdetails"
    VERWALTEN = "verwalten"


_ERFUELLT = MappingProxyType(
    {
        Anforderung.JEDER: lambda r: True,
        Anforderung.ERFASSEN: lambda r: r.erfassen,
        Anforderung.FINANZDETAILS: lambda r: r.finanzdetails,
        Anforderung.ERFASSEN_ODER_FINANZDETAILS: (
            lambda r: r.erfassen or r.finanzdetails
        ),
        Anforderung.ERFASSEN_UND_FINANZDETAILS: (
            lambda r: r.erfassen and r.finanzdetails
        ),
        Anforderung.VERWALTEN: lambda r: r.verwalten,
    }
)


def erfuellt(rechte: Rechte, anforderung: Anforderung) -> bool:
    """Ob die Rechte die Anforderung erfüllen."""
    return _ERFUELLT[anforderung](rechte)


VORGAENGE: Mapping[str, Anforderung] = MappingProxyType(
    {
        "rechte_eigene": Anforderung.JEDER,
        "fahrzeuge_lesen": Anforderung.ERFASSEN_ODER_FINANZDETAILS,
        "auswahllisten_lesen": Anforderung.ERFASSEN_ODER_FINANZDETAILS,
        "eigene_einstellungen": Anforderung.ERFASSEN_ODER_FINANZDETAILS,
        "kennzahlen_lesen": Anforderung.ERFASSEN_ODER_FINANZDETAILS,
        "checkheft_lesen": Anforderung.ERFASSEN_ODER_FINANZDETAILS,
        "belege_lesen": Anforderung.ERFASSEN_ODER_FINANZDETAILS,
        "belege_schreiben": Anforderung.ERFASSEN,
        "kostenposten_lesen": Anforderung.ERFASSEN_ODER_FINANZDETAILS,
        "kostenposten_schreiben": Anforderung.ERFASSEN,
        "offene_posten_bestaetigen": Anforderung.ERFASSEN_UND_FINANZDETAILS,
        "kosten_lesen": Anforderung.FINANZDETAILS,
        "haushalt_lesen": Anforderung.FINANZDETAILS,
        "finanzstammdaten_lesen": Anforderung.FINANZDETAILS,
        "excel_bericht": Anforderung.FINANZDETAILS,
        "stammdaten_schreiben": Anforderung.VERWALTEN,
        "einstellungen_verwalten": Anforderung.VERWALTEN,
        "berechtigungen_verwalten": Anforderung.VERWALTEN,
        "protokoll_lesen": Anforderung.VERWALTEN,
        "papierkorb_verwalten": Anforderung.VERWALTEN,
        "export_import": Anforderung.VERWALTEN,
        "migration": Anforderung.VERWALTEN,
    }
)


def darf(rechte: Rechte, vorgang: str) -> bool:
    """Ob der Vorgang erlaubt ist; unbekannte Vorgänge nie."""
    anforderung = VORGAENGE.get(vorgang)
    return anforderung is not None and erfuellt(rechte, anforderung)


def pruefen(rechte: Rechte, vorgang: str) -> None:
    """`KeinZugriff`, wenn der Vorgang nicht erlaubt ist."""
    if not darf(rechte, vorgang):
        raise KeinZugriff


# --------------------------------------------------------- Feldfilter Datensätze
FINANZFELDER_BESITZ = frozenset(
    {
        "finanzierung",
        "kaufpreis_cent",
        "verkaufspreis_cent",
        "rate_cent",
        "sonderzahlung_cent",
        "versicherung_inklusive",
        "vereinbarte_laufleistung_km",
        "laufleistung_bezug",
        "km_modell",
        "staffel_id",
        "satz_mehr_eur_km",
        "satz_minder_eur_km",
        "bruttolistenpreis_cent",
        "zinssatz",
    }
)
KONFIGURATIONSFELDER_FAHRZEUG = frozenset(
    {
        "pflichtfelder",
        "quelle_kraftstoff",
        "quelle_strom",
        "anzeige_bezug",
        "min_strecke_extremwerte_km",
        "mindest_km_verlauf",
    }
)
AUSWAHLLISTEN = frozenset(
    {
        "auswahl_tags",
        "auswahl_unterarten",
        "auswahl_kraftstoffsorten",
        "auswahl_kategorien",
    }
)

_BELEGE = frozenset({"tankung", "ladung", "bordcomputer"})
_FINANZSTAMMDATEN = frozenset({"staffel", "regel", "restwert"})
_TABELLEN = (
    _BELEGE
    | _FINANZSTAMMDATEN
    | {
        "fahrzeug",
        "besitz",
        "kostenposten",
        "einstellung",
        "berechtigung",
        "protokoll",
    }
)


def _ohne(datensatz: Mapping[str, Any], felder: Collection[str]) -> dict:
    return {name: wert for name, wert in datensatz.items() if name not in felder}


def _eigen(benutzer: Benutzer, datensatz: Mapping[str, Any]) -> bool:
    return datensatz.get("erstellt_von") == benutzer.id


def datensatz_filtern(
    benutzer: Benutzer,
    rechte: Rechte,
    tabelle: str,
    datensatz: Mapping[str, Any],
) -> dict | None:
    """Sichtbare Felder als neues `dict`; `None`, wenn nichts sichtbar ist."""
    if not rechte.zugriff or tabelle not in _TABELLEN:
        return None
    if rechte.verwalten:
        return dict(datensatz)
    if tabelle == "fahrzeug":
        return _ohne(
            datensatz, () if rechte.erfassen else KONFIGURATIONSFELDER_FAHRZEUG
        )
    if tabelle == "besitz":
        return _ohne(datensatz, () if rechte.finanzdetails else FINANZFELDER_BESITZ)
    if tabelle in _BELEGE:
        sichtbar = True
    elif tabelle in _FINANZSTAMMDATEN:
        sichtbar = rechte.finanzdetails
    elif tabelle == "kostenposten":
        sichtbar = rechte.finanzdetails or _eigen(benutzer, datensatz)
    elif tabelle == "einstellung":
        sichtbar = rechte.erfassen and datensatz.get("schluessel") in AUSWAHLLISTEN
    else:  # Berechtigungen und Protokoll nur für Verwaltende
        sichtbar = False
    return dict(datensatz) if sichtbar else None


def liste_filtern(
    benutzer: Benutzer,
    rechte: Rechte,
    tabelle: str,
    datensaetze: Iterable[Mapping[str, Any]],
) -> list[dict]:
    """Sichtbare Einträge in unveränderter Reihenfolge."""
    gefiltert = (
        datensatz_filtern(benutzer, rechte, tabelle, eintrag) for eintrag in datensaetze
    )
    return [eintrag for eintrag in gefiltert if eintrag is not None]


def checkheft_filtern(
    benutzer: Benutzer,
    rechte: Rechte,
    kostenposten: Mapping[str, Any],
) -> dict | None:
    """Kostenposten für das Checkheft; ohne Finanzdetails ohne Beträge."""
    if rechte.finanzdetails:
        return dict(kostenposten)
    if not rechte.erfassen:
        return None
    ergebnis = _ohne(kostenposten, ("betrag_cent",))
    if ergebnis.get("positionen") is not None:
        ergebnis["positionen"] = [
            {"bezeichnung": position["bezeichnung"]}
            for position in ergebnis["positionen"]
        ]
    return ergebnis


# ---------------------------------------------------- Feldfilter Rechenergebnisse
_KOSTENFELDER_JAHR = frozenset(
    {
        "kategorien",
        "wertverlust_cent",
        "unterhalt_cent",
        "unterhalt_ohne_wertverlust_cent",
        "energie_cent",
        "gesamt_cent",
        "gesamt_ohne_wertverlust_cent",
        "je_km",
        "je_monat",
    }
)

HINWEIS_ANFORDERUNGEN: Mapping[str, Anforderung] = MappingProxyType(
    {
        **dict.fromkeys(
            (
                "restwert_fehlt",
                "restwert_veraltet",
                "restwert_ignoriert",
                "restwert_doppelt",
                "verkaufspreis_fehlt",
                "einnahme_positiv",
                "fremdwaehrung_abweichung",
                "nachzahlung_nicht_berechnet",
            ),
            Anforderung.FINANZDETAILS,
        ),
        **dict.fromkeys(
            (
                "km_nicht_monoton",
                "segment_km_ungueltig",
                "tankung_vor_referenz",
                "anzeige_bezug_reset",
                "stromverbrauch_nicht_berechnet",
                "tankvolumen_fehlt",
            ),
            Anforderung.ERFASSEN_ODER_FINANZDETAILS,
        ),
    }
)


def _hinweis_sichtbar(code: str, rechte: Rechte) -> bool:
    anforderung = HINWEIS_ANFORDERUNGEN.get(code)
    return anforderung is not None and erfuellt(rechte, anforderung)


def _kennzahlen(werte: Mapping[str, Any], rechte: Rechte) -> dict:
    ergebnis = _ohne(werte, () if rechte.finanzdetails else ("kosten",))
    ergebnis["hinweise"] = [
        hinweis
        for hinweis in werte["hinweise"]
        if _hinweis_sichtbar(hinweis["code"], rechte)
    ]
    return ergebnis


def _vergleich(werte: Iterable[Mapping[str, Any]], rechte: Rechte) -> list[dict]:
    return [_kennzahlen(eintrag, rechte) for eintrag in werte]


def _zeilen(werte: Iterable[Mapping[str, Any]], rechte: Rechte) -> list[dict]:
    return [dict(eintrag) for eintrag in werte]


def _kalenderjahre(werte: Iterable[Mapping[str, Any]], rechte: Rechte) -> list[dict]:
    weg = () if rechte.finanzdetails else _KOSTENFELDER_JAHR
    return [_ohne(jahr, weg) for jahr in werte]


def _haushalt(werte: Mapping[str, Any], rechte: Rechte) -> dict:
    fahrzeuge = [
        {**eintrag, "kennzahlen": _kennzahlen(eintrag["kennzahlen"], rechte)}
        for eintrag in werte["fahrzeuge"]
    ]
    return {**werte, "fahrzeuge": fahrzeuge}


_ERGEBNISFILTER = MappingProxyType(
    {
        "kennzahlen": (Anforderung.ERFASSEN_ODER_FINANZDETAILS, _kennzahlen),
        "vergleich": (Anforderung.ERFASSEN_ODER_FINANZDETAILS, _vergleich),
        "tankungsliste": (Anforderung.ERFASSEN_ODER_FINANZDETAILS, _zeilen),
        "verlauf": (Anforderung.FINANZDETAILS, _zeilen),
        "kalenderjahre": (Anforderung.ERFASSEN_ODER_FINANZDETAILS, _kalenderjahre),
        "haushalt": (Anforderung.FINANZDETAILS, _haushalt),
    }
)


def ergebnis_filtern(art: str, ergebnis: Any, rechte: Rechte) -> dict | list | None:
    """Ergebnis des Rechenkerns in `dataclasses.asdict`-Form filtern."""
    eintrag = _ERGEBNISFILTER.get(art)
    if eintrag is None:
        return None
    anforderung, filtern = eintrag
    if not erfuellt(rechte, anforderung):
        return None
    return filtern(ergebnis, rechte)


# -------------------------------------------------------------- Änderungsprüfung
_ARTEN = frozenset({"anlegen", "aendern", "loeschen"})
_SYSTEMFELDER_POSTEN = frozenset({"regel_id", "regel_faellig_am", "status"})
_BESTAETIGUNG_FELDER = frozenset({"status", "betrag_cent", "datum", "bemerkung"})
_ERGAENZUNGEN_LADUNG = frozenset({"tags", "merker", "kommentar"})


def _nur_eigene(benutzer: Benutzer, vorher: Mapping[str, Any]) -> None:
    if not _eigen(benutzer, vorher):
        raise KeinZugriff


def _tankung(
    benutzer: Benutzer,
    rechte: Rechte,
    art: str,
    vorher: Mapping[str, Any] | None,
    werte: Mapping[str, Any],
) -> None:
    if art != "anlegen":
        _nur_eigene(benutzer, vorher)


def _bordcomputer(
    benutzer: Benutzer,
    rechte: Rechte,
    art: str,
    vorher: Mapping[str, Any] | None,
    werte: Mapping[str, Any],
) -> None:
    if art == "anlegen":
        if werte.get("art") != "ablesung":
            raise KeinZugriff
        return
    if vorher.get("art") != "ablesung" or werte.get("art", "ablesung") != "ablesung":
        raise KeinZugriff
    _nur_eigene(benutzer, vorher)


def _ladung(
    benutzer: Benutzer,
    rechte: Rechte,
    art: str,
    vorher: Mapping[str, Any] | None,
    werte: Mapping[str, Any],
) -> None:
    if art == "anlegen":
        if werte.get("herkunft") != "manuell":
            raise KeinZugriff
        return
    if vorher.get("herkunft") == "manuell":
        if werte.get("herkunft", "manuell") != "manuell":
            raise KeinZugriff
        _nur_eigene(benutzer, vorher)
    # Daten aus der Integration: nur Ergänzungen, gleich wer sie angelegt hat
    elif art != "aendern" or not werte.keys() <= _ERGAENZUNGEN_LADUNG:
        raise KeinZugriff


def _kostenposten(
    benutzer: Benutzer,
    rechte: Rechte,
    art: str,
    vorher: Mapping[str, Any] | None,
    werte: Mapping[str, Any],
) -> None:
    if art == "anlegen" or _eigen(benutzer, vorher):
        if werte.keys() & _SYSTEMFELDER_POSTEN:
            raise KeinZugriff
        return
    if not rechte.finanzdetails:
        raise NichtGefunden(NICHT_VORHANDEN)
    # Offene Posten einer Regel bestätigen; jedes Speichern bestätigt
    if not (
        art == "aendern"
        and vorher.get("status") == "offen"
        and vorher.get("erstellt_von") is None
        and vorher.get("regel_id") is not None
        and werte.keys() <= _BESTAETIGUNG_FELDER
        and werte.get("status") == "gebucht"
    ):
        raise KeinZugriff


_STAMMDATEN = frozenset(
    {
        "fahrzeug",
        "besitz",
        "staffel",
        "regel",
        "restwert",
        "einstellung",
        "berechtigung",
    }
)
_ERFASSEN_PRUEFUNGEN = MappingProxyType(
    {
        "tankung": _tankung,
        "ladung": _ladung,
        "bordcomputer": _bordcomputer,
        "kostenposten": _kostenposten,
    }
)


def aenderung_pruefen(
    benutzer: Benutzer,
    rechte: Rechte,
    tabelle: str,
    art: str,
    vorher: Mapping[str, Any] | None,
    werte: Mapping[str, Any],
) -> None:
    """Prüft nur die Rechte; Datenregeln prüft danach der Zugriff."""
    if art not in _ARTEN or (vorher is None) != (art == "anlegen"):
        raise UngueltigeDaten("Ungültige Änderung.")
    if tabelle not in _STAMMDATEN and tabelle not in _ERFASSEN_PRUEFUNGEN:
        raise KeinZugriff
    if rechte.verwalten:
        return
    pruefung = _ERFASSEN_PRUEFUNGEN.get(tabelle)
    if not rechte.erfassen or pruefung is None:
        raise KeinZugriff
    # Eine vorgegebene ID übernimmt nur der Import
    if art == "anlegen" and "id" in werte:
        raise KeinZugriff
    pruefung(benutzer, rechte, art, vorher, werte)
