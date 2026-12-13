"""Technischer Zustand der Datenbank: nur Kennzahlen, keine Inhalte und keine Pfade."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from . import migrationen, papierkorb, protokoll, zugriff

_WEITERE_TABELLEN = ("einstellung", "berechtigung", "protokoll")


def _anzahl(v: sqlite3.Connection, tabelle: str, bedingung: str = "1") -> int:
    """Zeilen zählen; Tabelle und Bedingung sind feste Texte dieses Moduls."""
    return v.execute(f"SELECT count(*) FROM {tabelle} WHERE {bedingung}").fetchone()[0]


def _kib(datei: Path) -> int:
    return round(datei.stat().st_size / 1024) if datei.exists() else 0


def sqlite_version() -> str:
    """Version der SQLite-Bibliothek; braucht keine Verbindung."""
    return sqlite3.sqlite_version


def zustand(v: sqlite3.Connection, pfad: Path) -> dict:
    """Kennzahlen zu Datei, Tabellen, Regeln und Einstellungen."""
    regeln = zugriff.auflisten(v, "regel")
    sperre = v.execute(
        "SELECT count(*) FROM einstellung WHERE schluessel = ?",
        (zugriff.SPERRE_MIGRATION,),
    ).fetchone()[0]
    return {
        "sqlite_version": sqlite_version(),
        "datenbank": {
            "schema_version": v.execute("PRAGMA user_version").fetchone()[0],
            "journal_mode": v.execute("PRAGMA journal_mode").fetchone()[0],
            "groesse_kib": _kib(pfad),
            "wal_kib": _kib(pfad.with_name(f"{pfad.name}-wal")),
            "sicherungskopien": len(migrationen.sicherungskopien(pfad)),
            "migration_angehalten": sperre > 0,
        },
        "tabellen": {
            tabelle: {
                "gesamt": _anzahl(v, tabelle),
                "papierkorb": _anzahl(v, tabelle, "geloescht_am IS NOT NULL"),
            }
            for tabelle in zugriff.TABELLEN
        },
        "weitere": {tabelle: _anzahl(v, tabelle) for tabelle in _WEITERE_TABELLEN},
        "kostenposten_offen": _anzahl(
            v, "kostenposten", "status = 'offen' AND geloescht_am IS NULL"
        ),
        "regeln": {
            "aktiv": len(regeln),
            "automatisch": sum(r["modus"] == "automatisch" for r in regeln),
            "bestaetigung": sum(r["modus"] == "bestaetigung" for r in regeln),
        },
        "einstellungen": {
            "papierkorb_tage": zugriff.einstellung_lesen(
                v, "papierkorb_tage", papierkorb.STANDARD_TAGE
            ),
            "protokoll_monate": zugriff.einstellung_lesen(
                v, "protokoll_monate", protokoll.STANDARD_MONATE
            ),
        },
    }
