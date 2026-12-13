"""AP4 Teil B (AP1 N3): Fehler der Datenbankschicht ohne Pfade, Ursache nur in `__cause__`.

Eingeschleust werden `PermissionError` mit auffälligem Pfad bei `mkdir`, `iterdir`,
`unlink` und `connect` sowie `sqlite3.OperationalError`. Dazu kommt eine beschädigte
Sperre nach dem Rücksetzen. Alle Werte sind erfunden.
"""

from __future__ import annotations

import contextlib
import json
import os
import sqlite3
from pathlib import Path

import pytest

from custom_components.car_cost_pilot.kern.daten import migrationen
from custom_components.car_cost_pilot.kern.daten.fehler import (
    DatenbankFehler,
    MigrationAngehalten,
    MigrationsFehler,
    StartpruefungFehler,
)
from custom_components.car_cost_pilot.kern.daten.migrationen import (
    SCHRITTE,
    Migration,
    migration_freigeben,
    migrieren,
    zuruecksetzen,
)
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen import roh, user_version
from .hilfen_uhr import FesteUhr

AUFFAELLIG = "ORDNER-AUFFAELLIG-3141"
S1 = SCHRITTE[0]


def _zusatz(version: int) -> Migration:
    return Migration(version, f"CREATE TABLE zusatz_v{version} (wert INTEGER) STRICT;")


S2, S3, S4 = _zusatz(2), _zusatz(3), _zusatz(4)


@pytest.fixture
def pfad(tmp_path) -> Path:
    ordner = tmp_path / AUFFAELLIG / "car_cost_pilot"
    ordner.mkdir(parents=True)
    return ordner / "car_cost_pilot.db"


def _verweigert(*args, **kwargs):
    raise PermissionError(13, "Zugriff verweigert", f"/{AUFFAELLIG}/car_cost_pilot.db")


def _sqlite_fehler(*args, **kwargs):
    raise sqlite3.OperationalError(f"unable to open database /{AUFFAELLIG}/x.db")


def _pruefe_fehler(fehler: BaseException, pfad: Path) -> None:
    """Meldung ohne Pfad und ohne Ursache; Ursache hängt als `__cause__` an."""
    meldung = str(fehler)
    assert meldung.strip()
    for verboten in (AUFFAELLIG, str(pfad), pfad.name, "Zugriff verweigert"):
        assert verboten not in meldung, verboten
    assert "unable to open" not in meldung
    assert isinstance(fehler.__cause__, (OSError, sqlite3.Error))


def _dateien(pfad: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted(pfad.parent.iterdir())}


def _vorhanden(pfad: Path) -> None:
    datenbank = Datenbank(pfad, uhr=FesteUhr())
    datenbank.oeffnen()
    datenbank.schliessen()


# --------------------------------------------------------------------- oeffnen
def test_oeffnen_mkdir_verweigert(tmp_path, monkeypatch):
    pfad = tmp_path / AUFFAELLIG / "car_cost_pilot" / "car_cost_pilot.db"
    monkeypatch.setattr(Path, "mkdir", _verweigert)
    datenbank = Datenbank(pfad, uhr=FesteUhr())
    with pytest.raises(StartpruefungFehler) as fehler:
        datenbank.oeffnen()
    monkeypatch.undo()
    datenbank.schliessen()
    _pruefe_fehler(fehler.value, pfad)
    assert not pfad.exists()


@pytest.mark.parametrize("ausloeser", [_verweigert, _sqlite_fehler])
def test_oeffnen_connect_fehler_bei_vorhandener_datei(pfad, monkeypatch, ausloeser):
    _vorhanden(pfad)
    vorher = _dateien(pfad)
    monkeypatch.setattr(sqlite3, "connect", ausloeser)
    datenbank = Datenbank(pfad, uhr=FesteUhr())
    with pytest.raises(StartpruefungFehler) as fehler:
        datenbank.oeffnen()
    monkeypatch.undo()
    datenbank.schliessen()
    _pruefe_fehler(fehler.value, pfad)
    assert _dateien(pfad) == vorher


@pytest.mark.parametrize("ausloeser", [_verweigert, _sqlite_fehler])
def test_oeffnen_connect_fehler_bei_neuer_datei(pfad, monkeypatch, ausloeser):
    monkeypatch.setattr(sqlite3, "connect", ausloeser)
    datenbank = Datenbank(pfad, uhr=FesteUhr())
    with pytest.raises(DatenbankFehler) as fehler:
        datenbank.oeffnen()
    monkeypatch.undo()
    datenbank.schliessen()
    assert isinstance(fehler.value, (StartpruefungFehler, MigrationsFehler))
    assert not isinstance(fehler.value, MigrationAngehalten)
    _pruefe_fehler(fehler.value, pfad)
    assert not pfad.exists()


def test_oeffnen_reicht_migrationsfehler_unveraendert_weiter(pfad):
    _vorhanden(pfad)
    verbindung = sqlite3.connect(pfad)
    verbindung.execute("PRAGMA user_version = 99")
    verbindung.close()
    datenbank = Datenbank(pfad, uhr=FesteUhr())
    with pytest.raises(MigrationsFehler) as fehler:
        datenbank.oeffnen()
    datenbank.schliessen()
    assert not isinstance(fehler.value, MigrationAngehalten)


# ------------------------------------------------------------------- migrieren
@pytest.mark.parametrize("ausloeser", [_verweigert, _sqlite_fehler])
def test_migrieren_connect_fehler(pfad, monkeypatch, ausloeser):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    vorher = _dateien(pfad)
    monkeypatch.setattr(sqlite3, "connect", ausloeser)
    with pytest.raises(MigrationsFehler) as fehler:
        migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    monkeypatch.undo()
    _pruefe_fehler(fehler.value, pfad)
    assert _dateien(pfad) == vorher


def test_migrieren_unlink_verweigert(pfad, monkeypatch):
    """Aufräumen der Kopien schlägt fehl: kein halber Schritt, Meldung ohne Pfad."""
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2, S3], uhr=FesteUhr())
    for ziel, name in ((Path, "unlink"), (os, "unlink"), (os, "remove")):
        monkeypatch.setattr(ziel, name, _verweigert)
    with pytest.raises(MigrationsFehler) as fehler:
        migrieren(pfad, schritte=[S1, S2, S3, S4], uhr=FesteUhr())
    monkeypatch.undo()
    _pruefe_fehler(fehler.value, pfad)
    version = user_version(pfad)
    tabellen = {
        z[0] for z in roh(pfad, "SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert (version, "zusatz_v4" in tabellen) in ((3, False), (4, True))


def test_zuruecksetzen_auflisten_verweigert(pfad, monkeypatch):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    vorher = _dateien(pfad)
    monkeypatch.setattr(Path, "iterdir", _verweigert)
    monkeypatch.setattr(Path, "glob", _verweigert)
    with pytest.raises(MigrationsFehler) as fehler:
        zuruecksetzen(pfad, uhr=FesteUhr())
    monkeypatch.undo()
    _pruefe_fehler(fehler.value, pfad)
    assert _dateien(pfad) == vorher


@pytest.mark.parametrize("ausloeser", [_verweigert, _sqlite_fehler])
def test_zuruecksetzen_connect_fehler(pfad, monkeypatch, ausloeser):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    vorher = _dateien(pfad)
    monkeypatch.setattr(sqlite3, "connect", ausloeser)
    with pytest.raises(MigrationsFehler) as fehler:
        zuruecksetzen(pfad, uhr=FesteUhr())
    monkeypatch.undo()
    _pruefe_fehler(fehler.value, pfad)
    assert _dateien(pfad) == vorher


@pytest.mark.parametrize("ausloeser", [_verweigert, _sqlite_fehler])
def test_migration_freigeben_connect_fehler(pfad, monkeypatch, ausloeser):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    zuruecksetzen(pfad, uhr=FesteUhr())
    vorher = _dateien(pfad)
    monkeypatch.setattr(sqlite3, "connect", ausloeser)
    with pytest.raises(MigrationsFehler) as fehler:
        migration_freigeben(pfad, uhr=FesteUhr())
    monkeypatch.undo()
    _pruefe_fehler(fehler.value, pfad)
    assert _dateien(pfad) == vorher


def test_migration_freigeben_kaputte_datei(pfad):
    pfad.write_bytes(b"erfundener inhalt ohne datenbank " * 200)
    vorher = _dateien(pfad)
    with pytest.raises(MigrationsFehler) as fehler:
        migration_freigeben(pfad, uhr=FesteUhr())
    _pruefe_fehler(fehler.value, pfad)
    assert _dateien(pfad) == vorher


def test_migrieren_kaputte_datei(pfad):
    pfad.write_bytes(b"erfundener inhalt ohne datenbank " * 200)
    vorher = _dateien(pfad)
    with pytest.raises(MigrationsFehler) as fehler:
        migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    _pruefe_fehler(fehler.value, pfad)
    assert _dateien(pfad) == vorher


# --------------------------------------------------------- beschädigte Sperre
def _sperre_roh(pfad: Path, wert: str) -> None:
    verbindung = sqlite3.connect(pfad)
    verbindung.execute("PRAGMA ignore_check_constraints = ON")
    verbindung.execute(
        "INSERT OR REPLACE INTO einstellung (schluessel, wert) VALUES (?, ?)",
        ("migration_angehalten", wert),
    )
    verbindung.commit()
    verbindung.close()


BESCHAEDIGT_KLAR = [
    "kein json",
    '{"stand": 2}',
    '{"version": "2"}',
    '{"version": 2.5}',
    '{"version": null}',
    "[2]",
    "2",
    '"version"',
]


@pytest.mark.parametrize("wert", BESCHAEDIGT_KLAR)
def test_beschaedigte_sperre_ist_migrationsfehler(pfad, wert):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    _sperre_roh(pfad, wert)
    vorher = _dateien(pfad)
    with pytest.raises(MigrationsFehler) as fehler:
        migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    assert not isinstance(fehler.value, MigrationAngehalten)
    for verboten in (AUFFAELLIG, str(pfad), wert):
        assert verboten not in str(fehler.value)
    assert user_version(pfad) == 1
    assert _dateien(pfad) == vorher


@pytest.mark.parametrize("wert", ["true", '{"version": true}'])
def test_sperre_mit_wahrheitswert_migriert_nicht(pfad, wert):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    _sperre_roh(pfad, wert)
    vorher = _dateien(pfad)
    with pytest.raises(MigrationsFehler):
        migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    assert user_version(pfad) == 1
    assert _dateien(pfad) == vorher


def test_beschaedigte_sperre_beim_oeffnen(pfad):
    _vorhanden(pfad)
    # Gültiges JSON (sonst schlägt bereits die Startprüfung an), aber ohne Version.
    _sperre_roh(pfad, '{"stand": 2}')
    vorher = _dateien(pfad)
    datenbank = Datenbank(pfad, uhr=FesteUhr())
    with pytest.raises(MigrationsFehler) as fehler:
        datenbank.oeffnen()
    datenbank.schliessen()
    assert not isinstance(fehler.value, MigrationAngehalten)
    assert _dateien(pfad) == vorher


def test_gueltige_sperre_bleibt_migration_angehalten(pfad):
    """Gegenprobe: eine gültige Sperre wirkt wie in AP1."""
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    _sperre_roh(pfad, json.dumps({"version": 2}))
    with pytest.raises(MigrationAngehalten):
        migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    assert user_version(pfad) == 1


# -------------------------------------------- Sicherung und Schließen (sqlite3)
class _Verbindung(sqlite3.Connection):
    """Verbindung, die beim WAL-Checkpoint einen Fehler mit Pfad auslöst."""

    stoeren = False

    def execute(self, sql, *args, **kwargs):
        if _Verbindung.stoeren and "wal_checkpoint" in sql.lower():
            _sqlite_fehler()
        return super().execute(sql, *args, **kwargs)


@pytest.fixture
def gestoerte_db(pfad, monkeypatch):
    echt = sqlite3.connect

    def verbinden(*args, **kwargs):
        kwargs["factory"] = _Verbindung
        return echt(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", verbinden)
    datenbank = Datenbank(pfad, uhr=FesteUhr())
    datenbank.oeffnen()
    yield datenbank
    _Verbindung.stoeren = False
    with contextlib.suppress(DatenbankFehler):
        datenbank.sicherung_beenden()
    with contextlib.suppress(DatenbankFehler):
        datenbank.schliessen()


def test_sicherung_vorbereiten_sqlite_fehler(gestoerte_db, pfad):
    _Verbindung.stoeren = True
    with pytest.raises(DatenbankFehler) as fehler:
        gestoerte_db.sicherung_vorbereiten()
    _Verbindung.stoeren = False
    _pruefe_fehler(fehler.value, pfad)


def test_schliessen_sqlite_fehler(gestoerte_db, pfad):
    _Verbindung.stoeren = True
    with pytest.raises(DatenbankFehler) as fehler:
        gestoerte_db.schliessen()
    _Verbindung.stoeren = False
    _pruefe_fehler(fehler.value, pfad)


class _PragmaVerbindung(sqlite3.Connection):
    """Verbindung, die beim Umschalten auf WAL einen Fehler mit Pfad auslöst."""

    angelegt: list = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _PragmaVerbindung.angelegt.append(self)

    def execute(self, sql, *args, **kwargs):
        if "journal_mode" in sql.lower():
            _sqlite_fehler()
        return super().execute(sql, *args, **kwargs)


def test_oeffnen_pragma_fehler_schliesst_die_verbindung(pfad, monkeypatch):
    """Fehler nach dem Verbinden: Meldung ohne Pfad, Verbindung wieder geschlossen."""
    _vorhanden(pfad)
    echt = sqlite3.connect
    _PragmaVerbindung.angelegt = []

    def verbinden(*args, **kwargs):
        kwargs["factory"] = _PragmaVerbindung
        return echt(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", verbinden)
    datenbank = Datenbank(pfad, uhr=FesteUhr())
    with pytest.raises(DatenbankFehler) as fehler:
        datenbank.oeffnen()
    monkeypatch.undo()
    datenbank.schliessen()
    _pruefe_fehler(fehler.value, pfad)
    assert _PragmaVerbindung.angelegt
    for verbindung in _PragmaVerbindung.angelegt:
        with pytest.raises(sqlite3.ProgrammingError):
            sqlite3.Connection.execute(verbindung, "SELECT 1")


def test_gestoerte_verbindung_ohne_stoerung_unauffaellig(gestoerte_db):
    """Selbsttest: ohne Störung funktionieren Sicherung und Schließen."""
    gestoerte_db.sicherung_vorbereiten()
    gestoerte_db.sicherung_beenden()


def test_migrationen_modul_unveraendert_nutzbar():
    """Selbsttest: die eingeschleusten Fehler sind die erwarteten Typen."""
    with pytest.raises(PermissionError):
        _verweigert()
    with pytest.raises(sqlite3.OperationalError):
        _sqlite_fehler()
    assert migrationen.SCHRITTE[0] is S1
