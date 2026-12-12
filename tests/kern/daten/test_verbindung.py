"""AP1: Verbindung im eigenen Thread, Startprüfung, Pause für Sicherungen."""

from __future__ import annotations

import contextlib
import sqlite3
import threading
import time
from concurrent.futures import Future
from datetime import timedelta
from pathlib import Path

import pytest

from custom_components.car_cost_pilot.kern.daten import migrationen
from custom_components.car_cost_pilot.kern.daten.fehler import (
    DatenbankFehler,
    MigrationAngehalten,
    MigrationsFehler,
    StartpruefungFehler,
)
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen import WARTEZEIT, als_utc, roh, user_version
from .hilfen_uhr import FesteUhr

EINSTELLUNG = "INSERT INTO einstellung (schluessel, wert) VALUES (?, ?)"


def _schreiben(schluessel: str, wert: str = "1"):
    def auftrag(v):
        v.execute(EINSTELLUNG, (schluessel, wert))
        return schluessel

    return auftrag


def _schluessel(pfad: Path) -> list[str]:
    return [z[0] for z in roh(pfad, "SELECT schluessel FROM einstellung ORDER BY 1")]


def _wal(pfad: Path) -> Path:
    return pfad.with_name(pfad.name + "-wal")


def _schliessen_ohne_fehler(datenbank: Datenbank) -> None:
    with contextlib.suppress(Exception):
        datenbank.schliessen()


# ------------------------------------------------------------------- Öffnen
def test_oeffnen_legt_ordner_und_datei_an(db_pfad, uhr):
    assert not db_pfad.parent.exists()
    datenbank = Datenbank(db_pfad, uhr=uhr)
    datenbank.oeffnen()
    datenbank.schliessen()
    assert db_pfad.is_file()
    assert user_version(db_pfad) == max(s.version for s in migrationen.SCHRITTE)


def test_oeffnen_setzt_fremdschluessel_und_wal(db):
    def pragmas(v):
        return (
            v.execute("PRAGMA foreign_keys").fetchone()[0],
            v.execute("PRAGMA journal_mode").fetchone()[0],
        )

    assert db.ausfuehren(pragmas).result(timeout=WARTEZEIT) == (1, "wal")


def test_uhr_ist_optional(db_pfad):
    datenbank = Datenbank(db_pfad)
    datenbank.oeffnen()
    datenbank.schliessen()
    assert db_pfad.is_file()


def test_wiederholtes_oeffnen_behaelt_daten(db_pfad, uhr):
    erste = Datenbank(db_pfad, uhr=uhr)
    erste.oeffnen()
    erste.ausfuehren(_schreiben("bleibt")).result(timeout=WARTEZEIT)
    erste.schliessen()
    zweite = Datenbank(db_pfad, uhr=uhr)
    zweite.oeffnen()
    gelesen = zweite.ausfuehren(
        lambda v: v.execute("SELECT schluessel FROM einstellung").fetchall()
    ).result(timeout=WARTEZEIT)
    zweite.schliessen()
    assert gelesen == [("bleibt",)]


# ---------------------------------------------------------------- Startprüfung
def test_kaputte_datei_startpruefung_ohne_aenderung(db_pfad, uhr):
    db_pfad.parent.mkdir(parents=True)
    inhalt = b"keine datenbank, nur erfundener inhalt " * 200
    db_pfad.write_bytes(inhalt)
    datenbank = Datenbank(db_pfad, uhr=uhr)
    try:
        with pytest.raises(StartpruefungFehler) as fehler:
            datenbank.oeffnen()
    finally:
        _schliessen_ohne_fehler(datenbank)
    assert db_pfad.read_bytes() == inhalt
    assert str(db_pfad) not in str(fehler.value)
    assert db_pfad.name not in str(fehler.value)


def _beschaedigte_datenbank(pfad: Path, uhr) -> bytes:
    datenbank = Datenbank(pfad, uhr=uhr)
    datenbank.oeffnen()

    def fuellen(v):
        for nummer in range(400):
            v.execute(EINSTELLUNG, (f"schluessel_{nummer:04d}", '"' + "x" * 200 + '"'))

    datenbank.ausfuehren(fuellen).result(timeout=WARTEZEIT)
    datenbank.schliessen()
    daten = bytearray(pfad.read_bytes())
    seite = 4096
    for nummer in range(5, 9):
        daten[nummer * seite + 8 : (nummer + 1) * seite] = b"\xa5" * (seite - 8)
    pfad.write_bytes(bytes(daten))
    # Vorbedingung: die Datei ist für SQLite tatsächlich beschädigt.
    ergebnis = [("fehler",)]
    with contextlib.suppress(sqlite3.DatabaseError):
        ergebnis = roh(pfad, "PRAGMA quick_check")
    assert ergebnis != [("ok",)]
    return pfad.read_bytes()


def test_beschaedigte_datenbank_startpruefung_ohne_aenderung(db_pfad, uhr):
    inhalt = _beschaedigte_datenbank(db_pfad, uhr)
    datenbank = Datenbank(db_pfad, uhr=uhr)
    try:
        with pytest.raises(StartpruefungFehler):
            datenbank.oeffnen()
    finally:
        _schliessen_ohne_fehler(datenbank)
    assert db_pfad.read_bytes() == inhalt


def test_zu_alte_sqlite_version(db_pfad, uhr, monkeypatch):
    vorhanden = Datenbank(db_pfad, uhr=uhr)
    vorhanden.oeffnen()
    vorhanden.schliessen()
    inhalt = db_pfad.read_bytes()
    monkeypatch.setattr(sqlite3, "sqlite_version_info", (3, 36, 0))
    monkeypatch.setattr(sqlite3, "sqlite_version", "3.36.0")
    datenbank = Datenbank(db_pfad, uhr=uhr)
    try:
        with pytest.raises(StartpruefungFehler):
            datenbank.oeffnen()
    finally:
        _schliessen_ohne_fehler(datenbank)
    assert db_pfad.read_bytes() == inhalt


def test_mindestversion_3_37_genuegt(db_pfad, uhr, monkeypatch):
    monkeypatch.setattr(sqlite3, "sqlite_version_info", (3, 37, 0))
    monkeypatch.setattr(sqlite3, "sqlite_version", "3.37.0")
    datenbank = Datenbank(db_pfad, uhr=uhr)
    datenbank.oeffnen()
    datenbank.schliessen()


def test_neuere_datenbank_wird_nicht_geoeffnet(db_pfad, uhr):
    vorhanden = Datenbank(db_pfad, uhr=uhr)
    vorhanden.oeffnen()
    vorhanden.schliessen()
    verbindung = sqlite3.connect(db_pfad)
    verbindung.execute("PRAGMA user_version = 99")
    verbindung.close()
    inhalt = db_pfad.read_bytes()
    datenbank = Datenbank(db_pfad, uhr=uhr)
    try:
        with pytest.raises(MigrationsFehler):
            datenbank.oeffnen()
    finally:
        _schliessen_ohne_fehler(datenbank)
    assert db_pfad.read_bytes() == inhalt


def test_oeffnen_bei_angehaltener_migration(db_pfad, uhr, monkeypatch):
    zusatz = migrationen.Migration(
        max(s.version for s in migrationen.SCHRITTE) + 1,
        "CREATE TABLE zusatz_probe (wert INTEGER) STRICT;",
    )
    schritte = [*migrationen.SCHRITTE, zusatz]
    db_pfad.parent.mkdir(parents=True)
    migrationen.migrieren(db_pfad, uhr=uhr)
    migrationen.migrieren(db_pfad, schritte=schritte, uhr=uhr)
    migrationen.zuruecksetzen(db_pfad, uhr=uhr)
    inhalt = db_pfad.read_bytes()

    # Die Integration bringt hier einen weiteren Schritt mit: Liste der Schritte und
    # Vorgabewert von `migrieren` werden für diesen Test ersetzt.
    original = migrationen.SCHRITTE
    monkeypatch.setattr(migrationen, "SCHRITTE", schritte)
    vorgaben = migrationen.migrieren.__defaults__ or ()
    monkeypatch.setattr(
        migrationen.migrieren,
        "__defaults__",
        tuple(schritte if w is original else w for w in vorgaben),
    )
    datenbank = Datenbank(db_pfad, uhr=uhr)
    try:
        with pytest.raises(MigrationAngehalten):
            datenbank.oeffnen()
    finally:
        _schliessen_ohne_fehler(datenbank)
    assert db_pfad.read_bytes() == inhalt


# ------------------------------------------------------------------- Thread
def test_alle_zugriffe_im_selben_eigenen_thread(db_pfad, uhr, monkeypatch):
    threads = []
    echtes_connect = sqlite3.connect

    def aufzeichnen(*args, **kwargs):
        threads.append(threading.get_ident())
        return echtes_connect(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", aufzeichnen)
    datenbank = Datenbank(db_pfad, uhr=uhr)
    datenbank.oeffnen()
    try:
        arbeiter = {
            datenbank.ausfuehren(lambda v: threading.get_ident()).result(
                timeout=WARTEZEIT
            )
            for _ in range(20)
        }
    finally:
        datenbank.schliessen()
    assert len(arbeiter) == 1
    assert arbeiter != {threading.get_ident()}
    assert threads
    assert set(threads) == arbeiter


def test_ausfuehren_blockiert_nicht(db):
    freigabe = threading.Event()
    beginn = time.monotonic()
    future = db.ausfuehren(lambda v: freigabe.wait(WARTEZEIT))
    assert isinstance(future, Future)
    assert time.monotonic() - beginn < 1
    assert not future.done()
    freigabe.set()
    assert future.result(timeout=WARTEZEIT) is True


def test_eingangsreihenfolge(db):
    reihenfolge = []
    freigabe = threading.Event()
    db.ausfuehren(lambda v: freigabe.wait(WARTEZEIT))
    futures = [
        db.ausfuehren(lambda v, n=nummer: reihenfolge.append(n)) for nummer in range(50)
    ]
    freigabe.set()
    for future in futures:
        future.result(timeout=WARTEZEIT)
    assert reihenfolge == list(range(50))


def test_auftrag_ist_eine_transaktion(db_pfad, db):
    def zwei_schritte_dann_fehler(v):
        v.execute(EINSTELLUNG, ("erster", "1"))
        v.execute(EINSTELLUNG, ("zweiter", "2"))
        raise RuntimeError("Abbruch im Auftrag")

    future = db.ausfuehren(zwei_schritte_dann_fehler)
    with pytest.raises(RuntimeError, match="Abbruch im Auftrag"):
        future.result(timeout=WARTEZEIT)
    db.ausfuehren(_schreiben("dritter")).result(timeout=WARTEZEIT)
    db.schliessen()
    assert _schluessel(db_pfad) == ["dritter"]


def test_auftrag_mit_datenbankfehler_wird_zurueckgerollt(db_pfad, db):
    def doppelt(v):
        v.execute(EINSTELLUNG, ("einmalig", "1"))
        v.execute(EINSTELLUNG, ("einmalig", "2"))

    with pytest.raises((sqlite3.IntegrityError, DatenbankFehler)):
        db.ausfuehren(doppelt).result(timeout=WARTEZEIT)
    db.schliessen()
    assert _schluessel(db_pfad) == []


def test_ergebnis_wird_geliefert_und_gespeichert(db_pfad, db):
    assert db.ausfuehren(_schreiben("gespeichert")).result(timeout=WARTEZEIT) == (
        "gespeichert"
    )
    db.schliessen()
    assert _schluessel(db_pfad) == ["gespeichert"]


# ---------------------------------------------------------------- Schließen
def _ausfuehren_nach_schliessen(datenbank: Datenbank) -> None:
    beginn = time.monotonic()
    with pytest.raises(DatenbankFehler):
        datenbank.ausfuehren(lambda v: 1).result(timeout=WARTEZEIT)
    assert time.monotonic() - beginn < 1


def test_nach_schliessen_liefert_ausfuehren_fehler(db_pfad, uhr):
    datenbank = Datenbank(db_pfad, uhr=uhr)
    datenbank.oeffnen()
    datenbank.schliessen()
    _ausfuehren_nach_schliessen(datenbank)


def test_mehrfaches_schliessen_unschaedlich(db_pfad, uhr):
    datenbank = Datenbank(db_pfad, uhr=uhr)
    datenbank.oeffnen()
    datenbank.schliessen()
    datenbank.schliessen()
    _ausfuehren_nach_schliessen(datenbank)


def test_schliessen_wartet_auf_laufende_auftraege(db_pfad, uhr):
    datenbank = Datenbank(db_pfad, uhr=uhr)
    datenbank.oeffnen()

    def langsam(v):
        time.sleep(0.3)
        v.execute(EINSTELLUNG, ("langsam", "1"))

    future = datenbank.ausfuehren(langsam)
    datenbank.schliessen()
    assert future.done()
    assert future.exception() is None
    assert _schluessel(db_pfad) == ["langsam"]


def test_schliessen_leert_wal(db_pfad, uhr):
    datenbank = Datenbank(db_pfad, uhr=uhr)
    datenbank.oeffnen()
    datenbank.ausfuehren(_schreiben("wal_probe")).result(timeout=WARTEZEIT)
    datenbank.schliessen()
    wal = _wal(db_pfad)
    assert not wal.exists() or wal.stat().st_size == 0
    assert _schluessel(db_pfad) == ["wal_probe"]


# ------------------------------------------------------- Pause für Sicherung
def test_sicherung_leert_wal_und_haelt_auftraege_an(db_pfad, db):
    db.ausfuehren(_schreiben("vor_sicherung")).result(timeout=WARTEZEIT)
    db.sicherung_vorbereiten()
    try:
        wal = _wal(db_pfad)
        assert not wal.exists() or wal.stat().st_size == 0
        assert _schluessel(db_pfad) == ["vor_sicherung"]
        reihenfolge = []
        futures = [
            db.ausfuehren(lambda v, n=nummer: reihenfolge.append(n))
            for nummer in range(5)
        ]
        schreiben = db.ausfuehren(_schreiben("waehrend_sicherung"))
        time.sleep(0.3)
        assert not any(f.done() for f in [*futures, schreiben])
        assert _schluessel(db_pfad) == ["vor_sicherung"]
    finally:
        db.sicherung_beenden()
    schreiben.result(timeout=WARTEZEIT)
    assert reihenfolge == list(range(5))


def test_sicherung_bei_geschlossener_datenbank(db_pfad, uhr):
    datenbank = Datenbank(db_pfad, uhr=uhr)
    with pytest.raises(DatenbankFehler):
        datenbank.sicherung_vorbereiten()
    datenbank.oeffnen()
    datenbank.schliessen()
    with pytest.raises(DatenbankFehler):
        datenbank.sicherung_vorbereiten()


def test_sicherung_endet_nach_hoechstdauer(db):
    db.sicherung_vorbereiten(hoechstdauer=timedelta(milliseconds=300))
    beginn = time.monotonic()
    future = db.ausfuehren(lambda v: time.monotonic())
    ausgefuehrt = future.result(timeout=WARTEZEIT)
    assert ausgefuehrt - beginn >= 0.2
    db.sicherung_beenden()


def test_sicherung_wartet_auf_laufenden_auftrag(db):
    freigabe = threading.Event()
    laufend = db.ausfuehren(lambda v: freigabe.wait(WARTEZEIT))
    fertig = threading.Event()

    def vorbereiten():
        db.sicherung_vorbereiten()
        fertig.set()

    helfer = threading.Thread(target=vorbereiten)
    helfer.start()
    try:
        assert not fertig.wait(0.3)
        freigabe.set()
        assert fertig.wait(WARTEZEIT)
        assert laufend.done()
    finally:
        freigabe.set()
        helfer.join(WARTEZEIT)
        db.sicherung_beenden()


def test_uhr_wird_fuer_zeitangaben_genutzt(db_pfad):
    uhr = FesteUhr()
    datenbank = Datenbank(db_pfad, uhr=uhr)
    datenbank.oeffnen()
    datenbank.schliessen()
    zeitpunkte = [z[0] for z in roh(db_pfad, "SELECT zeitpunkt FROM protokoll")]
    assert zeitpunkte
    assert all(als_utc(z) == uhr.zeit for z in zeitpunkte)
