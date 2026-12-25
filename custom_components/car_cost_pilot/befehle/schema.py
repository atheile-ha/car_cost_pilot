"""Eingabeschemata der Befehle: Typ, Länge und Wertebereich.

Sie werden im Befehl nach der Rechteprüfung angewendet, nicht bei der Registrierung.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

import voluptuous as vol

from ..kern.daten import zugriff
from .grundlagen import EingabeFehler

MAX_TEXT = 2000
MAX_LISTE = 100
_MAX_TIEFE = 8
_MAX_ZAHL = 10**12
_JAHRE = range(1900, 3000)
_FELDNAME = re.compile(r"[a-z0-9_]{1,40}")
PAPIERKORB_TABELLEN = (
    "fahrzeug",
    "besitz",
    "restwert",
    "regel",
    "tankung",
    "kostenposten",
    "ladung",
)
_PROTOKOLL_TABELLEN = (
    *zugriff.TABELLEN,
    "einstellung",
    "berechtigung",
    "schema",
    "benutzer_einstellung",
    "fahrzeugbild",
)


def _regel(bedingung: Callable[[Any], bool]) -> Callable[[Any], Any]:
    def pruefen(wert: Any) -> Any:
        if not bedingung(wert):
            raise vol.Invalid("ungültig")
        return wert

    return pruefen


def _muster(ausdruck: str) -> Callable[[Any], Any]:
    return _regel(lambda w: isinstance(w, str) and bool(re.fullmatch(ausdruck, w)))


def _datum(wert: Any) -> bool:
    if not isinstance(wert, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", wert):
        return False
    try:
        return date.fromisoformat(wert).year in _JAHRE
    except ValueError:
        return False


def _zeitpunkt(wert: Any) -> bool:
    try:
        zeitpunkt = datetime.fromisoformat(wert)
    except (TypeError, ValueError):
        return False
    return zeitpunkt.tzinfo is not None and zeitpunkt.year in _JAHRE


_LISTEN = ("tags", "unterarten", "kraftstoffsorten", "kategorien")
KENNUNG = _muster(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
BENUTZER = _muster(r"[0-9a-f]{32}")
TEXT = _regel(lambda w: isinstance(w, str))
GANZ = _regel(lambda w: type(w) is int and abs(w) <= _MAX_ZAHL)
# Einfacher Wert beliebigen Typs; die Datenschicht prüft ihn und nennt das Feld
EINFACH = _regel(lambda w: isinstance(w, str | int | float))
WAHRHEIT = _regel(lambda w: type(w) is bool)
SCHALTER = _regel(lambda w: type(w) in (bool, int) and w in (0, 1))
DATUM = _regel(_datum)
ZEITPUNKT = _regel(_zeitpunkt)
LISTE = _regel(lambda w: isinstance(w, list))
# `erzeugt_bis` setzt nur der Server; der Benutzer darf es höchstens zurücksetzen.
NUR_NULL = _regel(lambda w: w is None)
ABBILDUNG = _regel(lambda w: isinstance(w, dict))

_SPALTEN = {
    "fahrzeug": {
        TEXT: "typ name hersteller modell antrieb kraftstoffart kennzeichen fin"
        " kraftstoffsorte_standard anzeige_bezug notiz",
        GANZ: "baujahr tankvolumen_ml akku_netto_wh min_strecke_extremwerte_km"
        " mindest_km_verlauf",
        ABBILDUNG: "quelle_kraftstoff quelle_strom pflichtfelder",
    },
    "besitz": {
        KENNUNG: "fahrzeug_id staffel_id",
        TEXT: "art bezugsweg finanzierung laufleistung_bezug km_modell"
        " satz_mehr_eur_km satz_minder_eur_km zinssatz",
        DATUM: "beginn anmeldedatum ende",
        SCHALTER: "ende_geplant versicherung_inklusive",
        GANZ: "km_beginn kaufpreis_cent verkaufspreis_cent rate_cent"
        " sonderzahlung_cent vereinbarte_laufleistung_km bruttolistenpreis_cent",
    },
    "regel": {
        KENNUNG: "fahrzeug_id",
        TEXT: "kategorie unterart bezeichnung modus",
        LISTE: "betraege",
        GANZ: "intervall_monate faelligkeitstag",
        DATUM: "start ende",
        NUR_NULL: "erzeugt_bis",
        SCHALTER: "leistungszeitraum",
    },
    "tankung": {
        KENNUNG: "fahrzeug_id",
        ZEITPUNKT: "zeitpunkt",
        GANZ: "km menge_ml betrag_cent original_betrag_cent fuellstand_prozent",
        EINFACH: "fuellstand_vorher_prozent",
        TEXT: "waehrung kurs_eur kraftstoffsorte land anzeige_verbrauch kommentar",
        SCHALTER: "voll",
        LISTE: "tags merker",
    },
    "kostenposten": {
        KENNUNG: "fahrzeug_id regel_id",
        DATUM: "datum leistung_von leistung_bis regel_faellig_am",
        TEXT: "kategorie unterart bezeichnung durchgefuehrt_von material bemerkung"
        " status",
        GANZ: "betrag_cent km",
        LISTE: "positionen tags",
    },
    "restwert": {
        KENNUNG: "fahrzeug_id",
        DATUM: "datum",
        GANZ: "wert_cent km",
        TEXT: "quelle_art",
    },
}


def _werte(tabelle: str) -> vol.Schema:
    """Nur Spalten aus den festen Listen; Pflichtangaben prüft die Datenschicht."""
    felder = {
        vol.Optional(spalte): vol.Any(None, pruefung)
        for pruefung, spalten in _SPALTEN[tabelle].items()
        for spalte in spalten.split()
    }
    assert {str(feld) for feld in felder} == set(zugriff.TABELLEN[tabelle].spalten)
    return vol.Schema(felder)


def _schema(felder: dict | None = None) -> vol.Schema:
    return vol.Schema(felder or {})


LEER = _schema()
EIGENE_EINSTELLUNG = _schema(
    {
        vol.Required("schluessel"): vol.Any(str, int, float),
        vol.Required("wert"): vol.Any(str, int, float),
    }
)
VORSCHLAEGE = _schema(
    {vol.Required("feld"): TEXT, vol.Optional("fahrzeug_id"): KENNUNG}
)
EINTRAG = _schema({vol.Required("eintrag_id"): KENNUNG})
FAHRZEUG_PFLICHT = _schema({vol.Required("fahrzeug_id"): KENNUNG})
FAHRZEUG_WAHL = _schema({vol.Optional("fahrzeug_id"): KENNUNG})


_ADBLUE = _schema(
    {
        vol.Required("menge_ml"): vol.All(GANZ, vol.Range(min=1)),
        vol.Required("betrag_cent"): vol.All(GANZ, vol.Range(min=0)),
    }
)


def speichern(tabelle: str) -> vol.Schema:
    """Grundform: ohne `eintrag_id` anlegen, mit `eintrag_id` ändern."""
    felder = {
        vol.Optional("eintrag_id"): KENNUNG,
        vol.Required("werte"): _werte(tabelle),
    }
    if tabelle == "tankung":
        felder[vol.Optional("adblue")] = _ADBLUE
    return _schema(felder)


_NICHT_NEGATIV = vol.All(GANZ, vol.Range(min=0))
_LADESTAND = vol.All(GANZ, vol.Range(min=0, max=100))
# Welche Angaben beim Anlegen nötig sind, prüft der Befehl.
LADUNG_SPEICHERN = _schema(
    {
        vol.Optional("eintrag_id"): KENNUNG,
        vol.Required("werte"): vol.Schema(
            {
                vol.Optional("fahrzeug_id"): KENNUNG,
                vol.Optional("start"): ZEITPUNKT,
                vol.Optional("km"): _NICHT_NEGATIV,
                vol.Optional("wh_gemessen"): vol.All(GANZ, vol.Range(min=1)),
                vol.Optional("betrag_cent"): _NICHT_NEGATIV,
                vol.Optional("soc_vor"): vol.Any(None, _LADESTAND),
                vol.Optional("soc_nach"): vol.Any(None, _LADESTAND),
                vol.Optional("ladeart"): vol.Any(None, vol.In(("ac", "dc"))),
                vol.Optional("land"): vol.Any(None, TEXT),
                vol.Optional("waehrung"): TEXT,
                vol.Optional("original_betrag_cent"): vol.Any(None, _NICHT_NEGATIV),
                vol.Optional("kurs_eur"): vol.Any(None, TEXT),
                vol.Optional("anzeige_verbrauch"): vol.Any(None, TEXT),
                vol.Optional("kommentar"): vol.Any(None, TEXT),
                vol.Optional("tags"): vol.Any(None, LISTE),
                vol.Optional("merker"): vol.Any(None, LISTE),
            }
        ),
    }
)
ADBLUE_SPEICHERN = _ADBLUE.extend(
    {
        vol.Required("fahrzeug_id"): KENNUNG,
        vol.Required("zeitpunkt"): ZEITPUNKT,
        vol.Required("km"): _NICHT_NEGATIV,
        vol.Optional("kommentar"): vol.Any(None, TEXT),
    }
)
FAHRZEUGE = _schema({vol.Optional("mit_beendeten", default=True): WAHRHEIT})
TANKUNGEN = _schema(
    {
        vol.Required("fahrzeug_id"): KENNUNG,
        vol.Optional("von"): DATUM,
        vol.Optional("bis"): DATUM,
    }
)
KOSTENPOSTEN = _schema(
    {
        vol.Required("fahrzeug_id"): KENNUNG,
        vol.Optional("status"): vol.In(("offen", "gebucht")),
    }
)
BESTAETIGEN = _schema(
    {
        vol.Required("eintrag_id"): KENNUNG,
        vol.Optional("betrag_cent"): GANZ,
        vol.Optional("datum"): DATUM,
        vol.Optional("bemerkung"): TEXT,
    }
)
BILDER_KLEIN = _schema(
    {vol.Optional("fahrzeug_ids"): vol.All(LISTE, vol.Length(max=50), [KENNUNG])}
)
BILD_SPEICHERN = _schema(
    {
        vol.Required("fahrzeug_id"): KENNUNG,
        vol.Required("klein"): TEXT,
        vol.Required("gross"): TEXT,
    }
)
VERGLEICH = _schema({vol.Optional("fahrzeug_ids"): vol.All(LISTE, [KENNUNG])})
AUSWAHLLISTE = _schema(
    {
        vol.Required("liste"): vol.In(_LISTEN),
        vol.Required("werte"): vol.Any(LISTE, ABBILDUNG),
    }
)
UMBENENNEN = _schema(
    {
        vol.Required("liste"): vol.In(_LISTEN[:3]),
        vol.Optional("gruppe"): TEXT,
        vol.Required("alt"): TEXT,
        vol.Required("neu"): TEXT,
    }
)
EINSTELLUNGEN = _schema(
    {
        vol.Optional("papierkorb_tage"): GANZ,
        vol.Optional("protokoll_monate"): GANZ,
        vol.Optional("standard_land"): _muster("[A-Z]{2}"),
        vol.Optional("standard_waehrung"): _muster("[A-Z]{3}"),
    }
)
BERECHTIGUNG = _schema(
    {
        vol.Required("benutzer_id"): BENUTZER,
        vol.Required("erfassen"): WAHRHEIT,
        vol.Required("finanzdetails"): WAHRHEIT,
    }
)
BENUTZER_WAHL = _schema({vol.Required("benutzer_id"): BENUTZER})
PROTOKOLL = _schema(
    {
        vol.Optional("tabelle"): vol.In(_PROTOKOLL_TABELLEN),
        vol.Optional("eintrag_id"): TEXT,
        vol.Optional("seite", default=1): vol.All(GANZ, vol.Range(min=1, max=10**9)),
        vol.Optional("je_seite", default=50): vol.All(GANZ, vol.Range(min=1, max=200)),
    }
)
PAPIERKORB_EINTRAG = _schema(
    {
        vol.Required("tabelle"): vol.In(PAPIERKORB_TABELLEN),
        vol.Required("eintrag_id"): KENNUNG,
    }
)
ENDGUELTIG = PAPIERKORB_EINTRAG.extend(
    {vol.Required("bestaetigt"): _regel(lambda w: w is True)}
)
IMPORT = _schema({vol.Required("import_id"): TEXT})


# Base64-Fotofelder: bis 400 KB roh, Base64 etwa ein Drittel länger.
BILDFELDER = ("klein", "gross")
_MAX_BILD = 600_000


def _name(feld: Any, sonst: str) -> str:
    """Feldnamen aus der Eingabe nur in unbedenklicher Form nennen."""
    text = str(feld)
    return text if _FELDNAME.fullmatch(text) else sonst


def _grenzen(wert: Any, feld: str, tiefe: int = 0) -> None:
    """Höchstlängen für Texte und Listen in beliebiger Tiefe."""
    if (
        tiefe > _MAX_TIEFE
        or (
            isinstance(wert, str)
            and len(wert) > (_MAX_BILD if feld in BILDFELDER else MAX_TEXT)
        )
        or (isinstance(wert, list | dict) and len(wert) > MAX_LISTE and feld != "werte")
    ):
        raise EingabeFehler(feld)
    if isinstance(wert, dict):
        for schluessel, inhalt in wert.items():
            _grenzen(schluessel, feld, tiefe + 1)
            _grenzen(inhalt, _name(schluessel, feld) if tiefe == 0 else feld, tiefe + 1)
    elif isinstance(wert, list):
        for inhalt in wert:
            _grenzen(inhalt, feld, tiefe + 1)


def eingabe_pruefen(schema: vol.Schema, nachricht: dict) -> dict:
    """Schema anwenden; bei Verstoß nur den Feldnamen melden."""
    daten = {k: w for k, w in nachricht.items() if k not in ("id", "type")}
    for feld, wert in daten.items():
        name = _name(feld, "eingabe")
        if isinstance(wert, list) and len(wert) > MAX_LISTE:
            raise EingabeFehler(name)
        _grenzen(wert, name)
    try:
        return schema(daten)
    except vol.Invalid as err:
        erster = err.errors[0] if isinstance(err, vol.MultipleInvalid) else err
        pfad = [str(teil) for teil in erster.path] or ["eingabe"]
        if pfad[0] == "werte" and len(pfad) > 1:
            pfad = pfad[1:]
        raise EingabeFehler(_name(pfad[0], "eingabe")) from None
