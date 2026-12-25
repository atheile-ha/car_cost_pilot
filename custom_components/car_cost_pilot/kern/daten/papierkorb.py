"""Papierkorb: Löschen, Wiederherstellen, endgültiges Löschen und Bereinigen."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from . import protokoll, pruefungen, zugriff
from .fehler import NichtGefunden, UngueltigeDaten, regelverstoss

STANDARD_TAGE = 30
# Abhängige Tabellen zuerst, damit beim Bereinigen Verwendungen vorher wegfallen.
_REIHENFOLGE = (
    "tankung",
    "ladung",
    "kostenposten",
    "restwert",
    "bordcomputer",
    "besitz",
    "regel",
    "staffel",
    "fahrzeug",
)
# Spalte der Kurzbezeichnung je Tabelle
_KURZ = {
    "tankung": "zeitpunkt",
    "ladung": "start",
    "kostenposten": "bezeichnung",
    "restwert": "datum",
    "bordcomputer": "datum",
    "besitz": "beginn",
    "regel": "bezeichnung",
    "staffel": "name",
    "fahrzeug": "name",
}


def loeschen(
    v: sqlite3.Connection, tabelle: str, id: str, kontext: zugriff.Kontext
) -> None:
    """In den Papierkorb legen; abhängige Einträge bleiben unverändert."""
    vorher = zugriff.lesen(v, tabelle, id)
    zugriff.schreiben(
        v,
        tabelle,
        id,
        {"geloescht_am": protokoll.utc_text(kontext.zeitpunkt)},
        kontext,
    )
    nachher = zugriff.lesen(v, tabelle, id, mit_geloeschten=True)
    protokoll.eintragen(v, "loeschen", tabelle, id, vorher, nachher, kontext)


def _im_papierkorb(v: sqlite3.Connection, tabelle: str, id: str) -> dict:
    datensatz = zugriff.lesen(v, tabelle, id, mit_geloeschten=True)
    if datensatz["geloescht_am"] is None:
        raise UngueltigeDaten("Der Datensatz liegt nicht im Papierkorb.")
    return datensatz


def wiederherstellen(
    v: sqlite3.Connection, tabelle: str, id: str, kontext: zugriff.Kontext
) -> None:
    """Aus dem Papierkorb zurückholen, sofern keine Regel dagegen spricht."""
    vorher = _im_papierkorb(v, tabelle, id)
    pruefungen.wiederherstellen(v, tabelle, vorher, id)
    zugriff.schreiben(v, tabelle, id, {"geloescht_am": None}, kontext)
    nachher = zugriff.lesen(v, tabelle, id)
    protokoll.eintragen(v, "wiederherstellen", tabelle, id, vorher, nachher, kontext)


def auflisten(v: sqlite3.Connection) -> list[dict]:
    """Alle Einträge im Papierkorb."""
    eintraege = []
    for tabelle in _REIHENFOLGE:
        kurz = _KURZ[tabelle]
        if tabelle == "fahrzeug":
            fahrzeug = "t.name"
            verbindung = ""
        else:
            fahrzeug = "f.name"
            verbindung = " LEFT JOIN fahrzeug f ON f.id = t.fahrzeug_id"
        if tabelle == "staffel":
            fahrzeug, verbindung = "NULL", ""
        zeilen = v.execute(
            f"SELECT t.id, t.geloescht_am, t.{kurz}, {fahrzeug} FROM {tabelle} t"
            f"{verbindung} WHERE t.geloescht_am IS NOT NULL"
            " ORDER BY t.geloescht_am, t.id"
        ).fetchall()
        eintraege += [
            {
                "tabelle": tabelle,
                "id": eintrag_id,
                "geloescht_am": geloescht_am,
                "bezeichnung": bezeichnung,
                "fahrzeug": name,
            }
            for eintrag_id, geloescht_am, bezeichnung, name in zeilen
        ]
    return eintraege


def _abhaengige(v: sqlite3.Connection, fahrzeug_id: str) -> list[tuple[str, str]]:
    return [
        (tabelle, zeile[0])
        for tabelle, beschreibung in zugriff.TABELLEN.items()
        if "fahrzeug_id" in beschreibung.spalten
        for zeile in v.execute(
            f"SELECT id FROM {tabelle} WHERE fahrzeug_id = ?", (fahrzeug_id,)
        ).fetchall()
    ]


def endgueltig_loeschen(
    v: sqlite3.Connection, tabelle: str, id: str, kontext: zugriff.Kontext
) -> None:
    """Unwiderruflich löschen und die Protokollinhalte schwärzen.

    Ein Fahrzeug nimmt alle abhängigen Einträge mit.
    """
    _im_papierkorb(v, tabelle, id)
    betroffen = _abhaengige(v, id) if tabelle == "fahrzeug" else []
    betroffen.append((tabelle, id))
    with regelverstoss():
        v.execute(f"DELETE FROM {tabelle} WHERE id = ?", (id,))
    for name, eintrag_id in betroffen:
        protokoll.schwaerzen(v, name, eintrag_id)
        protokoll.eintragen(v, "loeschen", name, eintrag_id, None, None, kontext)


def bereinigen(v: sqlite3.Connection, kontext: zugriff.Kontext) -> int:
    """Endgültig löschen, was die Frist im Papierkorb erreicht hat."""
    tage = zugriff.einstellung_lesen(v, "papierkorb_tage", STANDARD_TAGE)
    grenze = kontext.zeitpunkt - timedelta(days=tage)
    anzahl = 0
    for eintrag in auflisten(v):
        if datetime.fromisoformat(eintrag["geloescht_am"]) > grenze:
            continue
        try:
            endgueltig_loeschen(v, eintrag["tabelle"], eintrag["id"], kontext)
        except (UngueltigeDaten, NichtGefunden):
            # Noch verwendet, oder bereits mit seinem Fahrzeug entfernt.
            continue
        anzahl += 1
    return anzahl
