"""Migration mit Sicherungskopie, Zurücksetzen und Sperre danach.

Alle Funktionen blockieren und gehören nicht in den Event-Loop. `zuruecksetzen`
und `migration_freigeben` nur bei geschlossener Datenbank aufrufen.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from collections.abc import Callable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from . import protokoll, zugriff
from .fehler import MigrationAngehalten, MigrationsFehler

_LOG = logging.getLogger(__name__)
_SCHEMA_ORDNER = Path(__file__).parent / "schema"
_HOECHSTENS_KOPIEN = 2

Uhr = Callable[[], datetime]


@dataclass(frozen=True)
class Migration:
    """Ein Schritt: führt die Datenbank auf `version`."""

    version: int
    skript: str


def _schritte_laden() -> tuple[Migration, ...]:
    return tuple(
        Migration(int(datei.name[:4]), datei.read_text(encoding="utf-8"))
        for datei in sorted(_SCHEMA_ORDNER.glob("[0-9][0-9][0-9][0-9]_*.sql"))
    )


SCHRITTE = _schritte_laden()


def jetzt() -> datetime:
    """Standarduhr der Schicht."""
    return datetime.now(UTC)


@contextmanager
def _fehlergrenze() -> Iterator[None]:
    """Fehler von Dateisystem und SQLite ohne Pfade als `MigrationsFehler` melden."""
    try:
        yield
    except (OSError, sqlite3.Error) as err:
        _LOG.error("Datenbankfehler bei der Migration (%s)", type(err).__name__)
        raise MigrationsFehler("Die Migration ist fehlgeschlagen.") from err


@contextmanager
def _verbunden(pfad: Path | str) -> Iterator[sqlite3.Connection]:
    with _fehlergrenze(), closing(sqlite3.connect(pfad, isolation_level=None)) as v:
        v.execute("PRAGMA foreign_keys = ON")
        yield v


@contextmanager
def _transaktion(v: sqlite3.Connection) -> Iterator[None]:
    v.execute("BEGIN IMMEDIATE")
    try:
        yield
        v.execute("COMMIT")
    except BaseException:
        v.rollback()
        raise


def _anweisungen(skript: str) -> Iterator[str]:
    """Skript in einzelne Anweisungen teilen.

    `executescript` schließt eine offene Transaktion ab und scheidet deshalb aus.
    """
    puffer = ""
    for stueck in re.split("(;)", skript):
        puffer += stueck
        if stueck == ";" and sqlite3.complete_statement(puffer):
            yield puffer
            puffer = ""
    if puffer.strip():
        yield puffer


def _version(v: sqlite3.Connection) -> int:
    return v.execute("PRAGMA user_version").fetchone()[0]


def _sperre(v: sqlite3.Connection) -> int | None:
    """Version, deren Migration angehalten ist.

    Eine beschädigte Sperre gilt nicht als fehlende Sperre.
    """
    zeile = v.execute(
        "SELECT wert FROM einstellung WHERE schluessel = ?",
        (zugriff.SPERRE_MIGRATION,),
    ).fetchone()
    if zeile is None:
        return None
    try:
        version = json.loads(zeile[0])["version"]
    except (ValueError, KeyError, TypeError) as err:
        raise MigrationsFehler("Die Sperre der Migration ist beschädigt.") from err
    if type(version) is not int:
        raise MigrationsFehler("Die Sperre der Migration ist beschädigt.")
    return version


def _protokollieren(
    v: sqlite3.Connection, version: int, vorher: dict, nachher: dict, uhr: Uhr
) -> None:
    protokoll.eintragen(
        v,
        "migration",
        "schema",
        str(version),
        vorher,
        nachher,
        zugriff.Kontext(benutzer=None, zeitpunkt=uhr()),
    )


def sicherungskopien(pfad: Path) -> list[tuple[int, Path]]:
    """Vorhandene Sicherungskopien, aufsteigend nach Version."""
    muster = re.compile(re.escape(pfad.stem) + r"\.vor_v(\d+)\.db")
    return sorted(
        (int(treffer.group(1)), datei)
        for datei in pfad.parent.iterdir()
        if (treffer := muster.fullmatch(datei.name))
    )


def _sichern(v: sqlite3.Connection, pfad: Path, version: int) -> None:
    ziel = pfad.with_name(f"{pfad.stem}.vor_v{version}.db")
    ziel.unlink(missing_ok=True)
    with closing(sqlite3.connect(ziel)) as kopie:
        v.backup(kopie)
    for _, alte in sicherungskopien(pfad)[:-_HOECHSTENS_KOPIEN]:
        alte.unlink()


def _schritt_ausfuehren(v: sqlite3.Connection, schritt: Migration, uhr: Uhr) -> None:
    version = int(schritt.version)
    with _transaktion(v):
        for anweisung in _anweisungen(schritt.skript):
            v.execute(anweisung)
        v.execute(f"PRAGMA user_version = {version}")
        _protokollieren(v, version, {"version": version - 1}, {"version": version}, uhr)
    _LOG.info("Schema auf Version %s migriert", version)


def migrieren(
    pfad: Path, schritte: Sequence[Migration] = SCHRITTE, uhr: Uhr | None = None
) -> int:
    """Offene Schritte ausführen und die erreichte Version liefern.

    Jeder Schritt ist für sich atomar. Vor jedem Schritt an einer bestehenden
    Datenbank entsteht eine Sicherungskopie.
    """
    uhr = uhr or jetzt
    with _verbunden(pfad) as v:
        stand = _version(v)
        if stand > max((s.version for s in schritte), default=0):
            raise MigrationsFehler("Die Datenbank ist neuer als die Integration.")
        offen = [s for s in schritte if s.version > stand]
        # Die Sperre wird auch ohne offene Schritte gelesen, damit eine beschädigte
        # Sperre auffällt.
        sperre = _sperre(v) if stand else None
        if offen and sperre is not None:
            raise MigrationAngehalten("Die Migration ist angehalten.")
        for schritt in offen:
            if stand:
                _sichern(v, Path(pfad), schritt.version)
            _schritt_ausfuehren(v, schritt, uhr)
        return _version(v)


def zuruecksetzen(pfad: Path, uhr: Uhr | None = None) -> int:
    """Jüngste Sicherungskopie wiederherstellen und die Migration anhalten.

    Eingaben seit der Migration gehen dabei verloren.
    """
    uhr = uhr or jetzt
    pfad = Path(pfad)
    with _fehlergrenze():
        kopien = sicherungskopien(pfad)
        if not kopien:
            raise MigrationsFehler("Es ist keine Sicherungskopie vorhanden.")
        version, kopie = kopien[-1]
        # Sperre und Protokoll entstehen in einer Arbeitsdatei, damit die Datenbank
        # in einem Zug ersetzt wird.
        arbeit = pfad.with_name(f"{pfad.name}.ruecksetzen")
        try:
            with _verbunden(arbeit) as v:
                with closing(sqlite3.connect(kopie)) as quelle:
                    quelle.backup(v)
                with _transaktion(v):
                    v.execute(
                        "INSERT OR REPLACE INTO einstellung"
                        " (schluessel, wert, geaendert_am) VALUES (?, ?, ?)",
                        (
                            zugriff.SPERRE_MIGRATION,
                            json.dumps({"version": version}),
                            protokoll.utc_text(uhr()),
                        ),
                    )
                    _protokollieren(
                        v, version, {"version": version}, {"version": version - 1}, uhr
                    )
                with closing(sqlite3.connect(pfad)) as ziel:
                    v.backup(ziel)
                stand = _version(v)
        finally:
            arbeit.unlink(missing_ok=True)
    _LOG.warning("Schema auf Version %s zurückgesetzt", stand)
    return stand


def migration_freigeben(pfad: Path, uhr: Uhr | None = None) -> None:
    """Sperre nach einem Zurücksetzen aufheben."""
    uhr = uhr or jetzt
    with _verbunden(pfad) as v:
        version = _sperre(v)
        if version is None:
            return
        with _transaktion(v):
            v.execute(
                "DELETE FROM einstellung WHERE schluessel = ?",
                (zugriff.SPERRE_MIGRATION,),
            )
            _protokollieren(
                v, version, {"angehalten": version}, {"angehalten": None}, uhr
            )
