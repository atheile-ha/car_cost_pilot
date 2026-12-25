"""Ausnahmen der Datenbankschicht.

Die Meldungen enthalten weder SQL noch eingegebene Werte noch Dateipfade.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager


class DatenbankFehler(Exception):
    """Basis aller Fehler der Datenbankschicht."""


class StartpruefungFehler(DatenbankFehler):
    """Die Datenbank darf nicht geöffnet werden."""


class MigrationsFehler(DatenbankFehler):
    """Eine Migration oder ein Zurücksetzen ist nicht möglich."""


class MigrationAngehalten(MigrationsFehler):
    """Nach einem Zurücksetzen läuft keine Migration, bis sie freigegeben ist."""


class UngueltigeDaten(DatenbankFehler):
    """Eingaben verletzen eine Regel; `spalte` nennt die Angabe, wenn bekannt.

    `grund` ist ein fester Schlüssel, den die Oberfläche übersetzt.
    """

    def __init__(
        self, meldung: str, spalte: str | None = None, grund: str | None = None
    ) -> None:
        super().__init__(meldung)
        self.spalte = spalte
        self.grund = grund


class SicherungLaeuft(DatenbankFehler):
    """Während einer Sicherungspause wird nicht gewartet."""


class NichtGefunden(DatenbankFehler):
    """Der Datensatz ist nicht vorhanden."""


# Eine Meldung für fehlende und für nicht sichtbare Datensätze
NICHT_VORHANDEN = "Der Datensatz ist nicht vorhanden."


class KeinZugriff(DatenbankFehler):
    """Die Rechte reichen nicht; die Meldung nennt weder Vorgang noch Datensatz."""

    def __init__(self) -> None:
        super().__init__("Keine Berechtigung.")


def sqlite_meldung(err: Exception) -> str | None:
    """Meldung von SQLite für das Protokoll, gekürzt; sonst `None`."""
    return str(err)[:200] if isinstance(err, sqlite3.Error) else None


@contextmanager
def regelverstoss() -> Iterator[None]:
    """Fehler beim Schreiben von Eingaben als `UngueltigeDaten` melden."""
    try:
        yield
    except (
        sqlite3.IntegrityError,
        sqlite3.ProgrammingError,
        OverflowError,
        TypeError,
        UnicodeError,
    ) as err:
        raise UngueltigeDaten("Die Daten verletzen eine Regel.") from err
