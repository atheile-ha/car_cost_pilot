"""Hilfen für die Tests der Rechteprüfung und Feldfilter (AP3). Alle Werte sind erfunden.

Die Sollwerte stehen in `arbeitspakete/AP03.md` (Tabellen „Anforderungen und Vorgänge“,
„Feldfilter für Datensätze“, „Filter für Rechenergebnisse“ und „Änderungsprüfung“).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

from custom_components.car_cost_pilot.kern.daten import berechtigung

from .test_schema_0001 import SPALTEN

# Erfundene HA-Benutzer-IDs (32 Zeichen aus [0-9a-f]).
ADMIN_ID = "ad" * 16
ERFASSER_ID = "e1" * 16
FINANZ_ID = "f1" * 16
BEIDE_ID = "ef" * 16
OHNE_ID = "0a" * 16
LEER_ID = "0b" * 16
FREMD_ID = "c3" * 16


@dataclass(frozen=True)
class Profil:
    """Rechteprofil aus der Pflichtprüfung „Rechtematrix“ (AP03.md)."""

    name: str
    benutzer_id: str
    admin: bool
    eintrag: dict | None
    # Sollwerte (verwalten, erfassen, finanzdetails)
    soll: tuple[bool, bool, bool]

    @property
    def benutzer(self) -> berechtigung.Benutzer:
        return berechtigung.Benutzer(id=self.benutzer_id, admin=self.admin)

    @property
    def rechte(self) -> berechtigung.Rechte:
        return berechtigung.rechte_ermitteln(self.benutzer, self.eintrag)


def _eintrag(erfassen: bool, finanzdetails: bool) -> dict:
    return {
        "benutzer_id": "",
        "erfassen": erfassen,
        "finanzdetails": finanzdetails,
        "geaendert_am": "2030-03-01T09:15:00+00:00",
        "geaendert_von": ADMIN_ID,
    }


ADMIN_OHNE_EINTRAG = Profil("admin_ohne_eintrag", ADMIN_ID, True, None, (True,) * 3)
ADMIN_MIT_EINTRAG_00 = Profil(
    "admin_mit_eintrag_00", ADMIN_ID, True, _eintrag(False, False), (True,) * 3
)
KEIN_EINTRAG = Profil("kein_eintrag", OHNE_ID, False, None, (False,) * 3)
EINTRAG_00 = Profil("eintrag_00", LEER_ID, False, _eintrag(False, False), (False,) * 3)
NUR_ERFASSEN = Profil(
    "nur_erfassen", ERFASSER_ID, False, _eintrag(True, False), (False, True, False)
)
NUR_FINANZDETAILS = Profil(
    "nur_finanzdetails", FINANZ_ID, False, _eintrag(False, True), (False, False, True)
)
ERFASSEN_UND_FINANZDETAILS = Profil(
    "erfassen_und_finanzdetails",
    BEIDE_ID,
    False,
    _eintrag(True, True),
    (False, True, True),
)

PROFILE = (
    ADMIN_OHNE_EINTRAG,
    ADMIN_MIT_EINTRAG_00,
    KEIN_EINTRAG,
    EINTRAG_00,
    NUR_ERFASSEN,
    NUR_FINANZDETAILS,
    ERFASSEN_UND_FINANZDETAILS,
)
PROFIL_NAMEN = [p.name for p in PROFILE]
ADMINS = (ADMIN_OHNE_EINTRAG, ADMIN_MIT_EINTRAG_00)
OHNE_RECHT = (KEIN_EINTRAG, EINTRAG_00)


def profil(name: str) -> Profil:
    return next(p for p in PROFILE if p.name == name)


# ------------------------------------------------------------- Feste Listen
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
HINWEISE_NUR_FINANZDETAILS = frozenset(
    {
        "restwert_fehlt",
        "restwert_veraltet",
        "restwert_ignoriert",
        "restwert_doppelt",
        "verkaufspreis_fehlt",
        "einnahme_positiv",
        "fremdwaehrung_abweichung",
        "nachzahlung_nicht_berechnet",
    }
)
HINWEISE_ERFASSEN_ODER_FINANZDETAILS = frozenset(
    {
        "km_nicht_monoton",
        "segment_km_ungueltig",
        "tankung_vor_referenz",
        "anzeige_bezug_reset",
        "stromverbrauch_nicht_berechnet",
        "tankvolumen_fehlt",
    }
)


# --------------------------------------------------------------- Datensätze
_BEISPIELWERTE = {
    "fahrzeug": {
        "name": "Testwagen Grün",
        "hersteller": "Beispielwerke",
        "modell": "Kombi 2.0",
        "antrieb": "phev",
        "kraftstoffart": "benzin",
        "kennzeichen": "XX-QQ 4711",
        "fin": "TESTFIN0000000001",
        "akku_netto_wh": 12_000,
        "quelle_kraftstoff": {"typ": "manuell"},
        "quelle_strom": {
            "typ": "integration",
            "domain": "lade_beispiel",
            "fahrzeug_id": "wagen-1",
        },
        "pflichtfelder": {"tankung": ["anzeige_verbrauch"]},
        "anzeige_bezug": "tankung",
        "min_strecke_extremwerte_km": 100,
        "mindest_km_verlauf": 2000,
    },
    "besitz": {
        "art": "leasing_miete",
        "bezugsweg": "freier_markt",
        "finanzierung": "netto",
        "beginn": "2030-01-01",
        "km_beginn": 12,
        "rate_cent": 29_900,
        "sonderzahlung_cent": 150_000,
        "versicherung_inklusive": 0,
        "vereinbarte_laufleistung_km": 15_000,
        "laufleistung_bezug": "jahr",
        "km_modell": "satz",
        "satz_mehr_eur_km": "0.0712",
        "satz_minder_eur_km": "0.0356",
        "bruttolistenpreis_cent": 4_200_000,
        "zinssatz": "3.99",
    },
    "staffel": {"stufen": [{"ab_km": 10_000, "aufschlag_cent": 1000}]},
    "regel": {"betraege": [{"ab": "2030-01-01", "betrag_cent": 50_000}]},
    "tankung": {"betrag_cent": 8123, "menge_ml": 45_123, "tags": [], "merker": []},
    "ladung": {"herkunft": "manuell", "betrag_cent": 900, "tags": [], "merker": []},
    "kostenposten": {
        "datum": "2030-03-01",
        "kategorie": "wartung",
        "bezeichnung": "Inspektion",
        "betrag_cent": 7000,
        "positionen": [
            {"bezeichnung": "Motoröl", "betrag_cent": 5000},
            {"bezeichnung": "Filter", "betrag_cent": 2000},
        ],
        "tags": ["urlaub"],
        "status": "gebucht",
    },
    "restwert": {"wert_cent": 1_200_000, "quelle_art": "schaetzung"},
    "bordcomputer": {"art": "ablesung", "verbrauch": "6.5", "einheit": "l_100km"},
}


def datensatz(tabelle: str, **abweichungen) -> dict:
    """Vollständiger Datensatz einer Tabelle mit allen Spalten des Schemas."""
    zeile: dict = {}
    for spalte in sorted(SPALTEN[tabelle]):
        zeile[spalte] = f"{tabelle}-{spalte}"
    zeile.update(copy.deepcopy(_BEISPIELWERTE.get(tabelle, {})))
    if "erstellt_von" in zeile:
        zeile["erstellt_von"] = FREMD_ID
        zeile["geloescht_am"] = None
    zeile.update(abweichungen)
    return zeile


def einstellung(schluessel: str, wert=None) -> dict:
    return {
        "schluessel": schluessel,
        "wert": ["urlaub", "arbeit"] if wert is None else wert,
        "geaendert_am": "2030-03-01T09:15:00+00:00",
        "geaendert_von": ADMIN_ID,
    }


def protokolleintrag() -> dict:
    return {
        "id": 7,
        "zeitpunkt": "2030-03-01T09:15:00+00:00",
        "benutzer": ADMIN_ID,
        "aktion": "aendern",
        "tabelle": "besitz",
        "eintrag_id": "bz-1",
        "vorher": {"kaufpreis_cent": 1},
        "nachher": {"kaufpreis_cent": 2},
    }


def berechtigungseintrag() -> dict:
    return {**_eintrag(True, False), "benutzer_id": ERFASSER_ID}


# ------------------------------------------------------------ Rekursive Suche
def alle_schluessel(wert) -> set:
    """Alle Schlüssel in beliebig verschachtelten Dicts, Listen und Tupeln."""
    gefunden: set = set()
    if isinstance(wert, dict):
        for schluessel, inhalt in wert.items():
            gefunden.add(schluessel)
            gefunden |= alle_schluessel(inhalt)
    elif isinstance(wert, list | tuple):
        for inhalt in wert:
            gefunden |= alle_schluessel(inhalt)
    return gefunden


def alle_hinweis_codes(wert) -> list[str]:
    """Codes aller Hinweise (Dicts mit `code` und `bezug_id`) an beliebiger Stelle."""
    gefunden: list[str] = []
    if isinstance(wert, dict):
        if set(wert) == {"code", "bezug_id"}:
            gefunden.append(wert["code"])
        for inhalt in wert.values():
            gefunden.extend(alle_hinweis_codes(inhalt))
    elif isinstance(wert, list | tuple):
        for inhalt in wert:
            gefunden.extend(alle_hinweis_codes(inhalt))
    return gefunden


def als_listen(wert):
    """Tupel in Listen umwandeln, damit Vergleiche nicht vom Containertyp abhängen."""
    if isinstance(wert, dict):
        return {k: als_listen(v) for k, v in wert.items()}
    if isinstance(wert, list | tuple):
        return [als_listen(v) for v in wert]
    return wert
