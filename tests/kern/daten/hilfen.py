"""Hilfen für die Tests der Datenbankschicht (AP1). Alle Werte sind erfunden."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from custom_components.car_cost_pilot.kern.daten import zugriff

from .hilfen_uhr import ZEIT

WARTEZEIT = 10


def kontext(
    benutzer: str | None = "benutzer-a",
    zeitpunkt: datetime = ZEIT,
    quelle: str = "manuell",
) -> zugriff.Kontext:
    return zugriff.Kontext(benutzer=benutzer, zeitpunkt=zeitpunkt, quelle=quelle)


def rufe(db, funktion, *args, **kwargs):
    """Funktion der Schicht im Datenbank-Thread ausführen und auf das Ergebnis warten."""
    return db.ausfuehren(lambda v: funktion(v, *args, **kwargs)).result(
        timeout=WARTEZEIT
    )


def als_utc(text: str) -> datetime:
    """ISO-8601-Zeitpunkt lesen; muss eine Zeitzone mit Abstand 0 haben."""
    zeitpunkt = datetime.fromisoformat(text)
    assert zeitpunkt.utcoffset() == timedelta(0)
    return zeitpunkt


def grundwerte(tabelle: str, fahrzeug_id: str | None = None, **abweichungen) -> dict:
    """Gültige Werte je Tabelle für `zugriff.anlegen`."""
    werte = {
        "fahrzeug": {
            "name": "Testwagen Blau",
            "hersteller": "Beispielwerke",
            "modell": "Kompakt 1.0",
            "antrieb": "verbrenner",
            "kraftstoffart": "benzin",
        },
        "staffel": {
            "name": "Musterstaffel",
            "gueltig_ab": "2030-01-01",
            "stufen": [{"ab_km": 10000, "aufschlag_cent": 1000}],
        },
        "besitz": {
            "fahrzeug_id": fahrzeug_id,
            "art": "kauf",
            "bezugsweg": "freier_markt",
            "beginn": "2030-01-01",
            "km_beginn": 1000,
            "kaufpreis_cent": 1_500_000,
        },
        "regel": {
            "fahrzeug_id": fahrzeug_id,
            "kategorie": "versicherung",
            "bezeichnung": "Haftpflicht",
            "betraege": [{"ab": "2030-01-01", "betrag_cent": 50000}],
            "intervall_monate": 12,
            "faelligkeitstag": 1,
            "start": "2030-01-01",
            "modus": "automatisch",
        },
        "tankung": {
            "fahrzeug_id": fahrzeug_id,
            "zeitpunkt": "2030-03-01T10:15:00+01:00",
            "km": 1500,
            "menge_ml": 45123,
            "betrag_cent": 8123,
        },
        "ladung": {
            "fahrzeug_id": fahrzeug_id,
            "herkunft": "manuell",
            "start": "2030-03-01T18:00:00+01:00",
            "km": 1500,
            "wh_gemessen": 30125,
            "betrag_cent": 900,
        },
        "kostenposten": {
            "fahrzeug_id": fahrzeug_id,
            "datum": "2030-03-01",
            "kategorie": "wartung",
            "bezeichnung": "Inspektion",
            "betrag_cent": 25000,
        },
        "restwert": {
            "fahrzeug_id": fahrzeug_id,
            "datum": "2030-03-01",
            "wert_cent": 1_200_000,
            "quelle_art": "schaetzung",
        },
        "bordcomputer": {
            "fahrzeug_id": fahrzeug_id,
            "art": "ablesung",
            "datum": "2030-03-01",
            "km": 1500,
            "verbrauch": "6.5",
            "einheit": "l_100km",
        },
    }[tabelle]
    werte.update(abweichungen)
    return werte


ELEKTRO = {"antrieb": "elektro", "kraftstoffart": "strom", "akku_netto_wh": 58_000}
PHEV = {"antrieb": "phev", "kraftstoffart": "benzin", "akku_netto_wh": 12_000}


def fahrzeug(db, k=None, **abweichungen) -> str:
    return rufe(
        db,
        zugriff.anlegen,
        "fahrzeug",
        grundwerte("fahrzeug", **abweichungen),
        k or kontext(),
    )


def _kaufbesitz_sicherstellen(db, fz: str, k=None) -> None:
    """Restwerte setzen einen Besitz `kauf` voraus (AP05 D5), höchstens einen (D6)."""
    if not rufe(db, zugriff.auflisten, "besitz", fahrzeug_id=fz):
        rufe(
            db,
            zugriff.anlegen,
            "besitz",
            grundwerte("besitz", fz),
            k or kontext(),
        )


def eintrag(db, tabelle: str, fz: str | None = None, k=None, **abweichungen) -> str:
    """Eintrag anlegen; Kindtabellen erhalten bei Bedarf ein eigenes Fahrzeug."""
    if tabelle not in ("fahrzeug", "staffel") and fz is None:
        # Ladungen brauchen ein Fahrzeug mit Stecker.
        art = abweichungen.pop("_fahrzeug", PHEV if tabelle == "ladung" else {})
        fz = fahrzeug(db, **art)
    if tabelle == "fahrzeug":
        return fahrzeug(db, k, **abweichungen)
    if tabelle == "restwert":
        _kaufbesitz_sicherstellen(db, fz, k)
    return rufe(
        db,
        zugriff.anlegen,
        tabelle,
        grundwerte(tabelle, fz, **abweichungen),
        k or kontext(),
    )


def roh(pfad: Path, sql: str, parameter=()) -> list[tuple]:
    """Datei ohne die Schicht lesen (nur bei geschlossener Datenbank)."""
    verbindung = sqlite3.connect(pfad)
    try:
        return verbindung.execute(sql, parameter).fetchall()
    finally:
        verbindung.close()


def protokoll_roh(pfad: Path) -> list[dict]:
    zeilen = roh(
        pfad,
        "SELECT id, zeitpunkt, benutzer, aktion, tabelle, eintrag_id, vorher, nachher"
        " FROM protokoll ORDER BY id",
    )
    namen = (
        "id",
        "zeitpunkt",
        "benutzer",
        "aktion",
        "tabelle",
        "eintrag_id",
        "vorher",
        "nachher",
    )
    ergebnis = []
    for zeile in zeilen:
        eintrag_ = dict(zip(namen, zeile, strict=True))
        for spalte in ("vorher", "nachher"):
            text = eintrag_[spalte]
            eintrag_[spalte] = None if text is None else json.loads(text)
        ergebnis.append(eintrag_)
    return ergebnis


def user_version(pfad: Path) -> int:
    return roh(pfad, "PRAGMA user_version")[0][0]
