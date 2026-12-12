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
    """Eingaben verletzen eine Regel."""


class NichtGefunden(DatenbankFehler):
    """Der Datensatz ist nicht vorhanden."""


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
    ) as err:
        raise UngueltigeDaten("Die Daten verletzen eine Regel.") from err
