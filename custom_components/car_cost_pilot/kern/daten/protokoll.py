"""Änderungsprotokoll: Eintragen, Lesen, Aufbewahrung und Schwärzung."""

from __future__ import annotations

import json
import sqlite3
from calendar import monthrange
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .fehler import regelverstoss

if TYPE_CHECKING:
    from .zugriff import Kontext

STANDARD_MONATE = 24
_SPALTEN = (
    "id",
    "zeitpunkt",
    "benutzer",
    "aktion",
    "tabelle",
    "eintrag_id",
    "vorher",
    "nachher",
)


def utc_text(zeitpunkt: datetime) -> str:
    """Zeitpunkt mit Zeitzone als ISO-8601-Text in UTC."""
    return zeitpunkt.astimezone(UTC).isoformat()


def _als_json(wert: Any) -> str | None:
    return None if wert is None else json.dumps(wert, ensure_ascii=False)


def eintragen(
    v: sqlite3.Connection,
    aktion: str,
    tabelle: str,
    eintrag_id: str,
    vorher: dict | None,
    nachher: dict | None,
    kontext: Kontext,
) -> None:
    """Einen Protokolleintrag in der laufenden Transaktion schreiben."""
    with regelverstoss():
        v.execute(
            "INSERT INTO protokoll"
            " (zeitpunkt, benutzer, aktion, tabelle, eintrag_id, vorher, nachher)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                utc_text(kontext.zeitpunkt),
                kontext.benutzer,
                aktion,
                tabelle,
                eintrag_id,
                _als_json(vorher),
                _als_json(nachher),
            ),
        )


_FILTER = " WHERE (? IS NULL OR tabelle = ?) AND (? IS NULL OR eintrag_id = ?)"


def lesen(
    v: sqlite3.Connection,
    tabelle: str | None = None,
    eintrag_id: str | None = None,
    anzahl: int = -1,
    ab: int = 0,
) -> list[dict]:
    """Einträge in der Reihenfolge ihrer Entstehung; `anzahl` -1 liefert alle."""
    zeilen = v.execute(
        f"SELECT {', '.join(_SPALTEN)} FROM protokoll{_FILTER}"
        " ORDER BY id LIMIT ? OFFSET ?",
        (tabelle, tabelle, eintrag_id, eintrag_id, anzahl, ab),
    ).fetchall()
    eintraege = []
    for zeile in zeilen:
        eintrag = dict(zip(_SPALTEN, zeile, strict=True))
        for spalte in ("vorher", "nachher"):
            if eintrag[spalte] is not None:
                eintrag[spalte] = json.loads(eintrag[spalte])
        eintraege.append(eintrag)
    return eintraege


def zaehlen(
    v: sqlite3.Connection, tabelle: str | None = None, eintrag_id: str | None = None
) -> int:
    """Anzahl der Einträge zum selben Filter wie `lesen`."""
    return v.execute(
        f"SELECT count(*) FROM protokoll{_FILTER}",
        (tabelle, tabelle, eintrag_id, eintrag_id),
    ).fetchone()[0]


def schwaerzen(v: sqlite3.Connection, tabelle: str, eintrag_id: str) -> int:
    """Inhalte aller Einträge eines Datensatzes leeren; die Einträge bleiben."""
    return v.execute(
        "UPDATE protokoll SET vorher = NULL, nachher = NULL"
        " WHERE tabelle = ? AND eintrag_id = ?",
        (tabelle, eintrag_id),
    ).rowcount


def _monate_zurueck(zeitpunkt: datetime, monate: int) -> datetime:
    """Kalendermonate abziehen; fehlt der Tag, gilt der Monatsletzte."""
    jahr, monat = divmod(zeitpunkt.year * 12 + zeitpunkt.month - 1 - monate, 12)
    tag = min(zeitpunkt.day, monthrange(jahr, monat + 1)[1])
    return zeitpunkt.replace(year=jahr, month=monat + 1, day=tag)


def bereinigen(v: sqlite3.Connection, jetzt: datetime) -> int:
    """Einträge entfernen, die älter als die Aufbewahrungsfrist sind."""
    zeile = v.execute(
        "SELECT wert FROM einstellung WHERE schluessel = 'protokoll_monate'"
    ).fetchone()
    monate = json.loads(zeile[0]) if zeile else STANDARD_MONATE
    return v.execute(
        "DELETE FROM protokoll WHERE julianday(zeitpunkt) < julianday(?)",
        (_monate_zurueck(jetzt, monate).isoformat(),),
    ).rowcount
