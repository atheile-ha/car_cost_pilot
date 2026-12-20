"""AP1: Migration mit Sicherungskopie, Rücksetzen und Sperre nach dem Rücksetzen."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest

from custom_components.car_cost_pilot.kern.daten.fehler import (
    MigrationAngehalten,
    MigrationsFehler,
)
from custom_components.car_cost_pilot.kern.daten.migrationen import (
    SCHRITTE,
    Migration,
    migration_freigeben,
    migrieren,
    zuruecksetzen,
)

from .hilfen import als_utc, protokoll_roh, roh, user_version
from .hilfen_uhr import FesteUhr

SCHEMA_ORDNER = (
    Path(__file__).resolve().parents[3]
    / "custom_components"
    / "car_cost_pilot"
    / "kern"
    / "daten"
    / "schema"
)


def _zusatz(version: int) -> Migration:
    return Migration(version, f"CREATE TABLE zusatz_v{version} (wert INTEGER) STRICT;")


S1 = SCHRITTE[0]
S2 = _zusatz(2)
S3 = _zusatz(3)
S4 = _zusatz(4)


@pytest.fixture
def pfad(tmp_path) -> Path:
    return tmp_path / "car_cost_pilot.db"


def _tabellen(pfad: Path) -> set[str]:
    return {
        z[0] for z in roh(pfad, "SELECT name FROM sqlite_master WHERE type = 'table'")
    }


def _kopien(pfad: Path) -> list[str]:
    return sorted(p.name for p in pfad.parent.glob("car_cost_pilot.vor_v*.db"))


def _daten_einfuegen(pfad: Path, schluessel: str = "probe") -> None:
    verbindung = sqlite3.connect(pfad)
    verbindung.execute(
        "INSERT INTO einstellung (schluessel, wert) VALUES (?, ?)", (schluessel, "1")
    )
    verbindung.commit()
    verbindung.close()


def _sperre(pfad: Path):
    zeilen = roh(
        pfad,
        "SELECT wert FROM einstellung WHERE schluessel = 'migration_angehalten'",
    )
    return json.loads(zeilen[0][0]) if zeilen else None


def _migrationseintraege(pfad: Path) -> list[dict]:
    return [e for e in protokoll_roh(pfad) if e["aktion"] == "migration"]


# ------------------------------------------------------------------ Schritte
def test_schritte_aus_dem_schemaordner():
    dateien = sorted(SCHEMA_ORDNER.glob("*.sql"))
    assert dateien
    versionen = [int(re.match(r"(\d{4})_\w+\.sql$", d.name).group(1)) for d in dateien]
    assert [s.version for s in SCHRITTE] == versionen
    assert versionen == sorted(versionen)
    assert versionen[0] == 1
    assert S1.skript == dateien[0].read_text(encoding="utf-8")


def test_migration_hat_version_und_skript():
    schritt = Migration(7, "SELECT 1;")
    assert schritt.version == 7
    assert schritt.skript == "SELECT 1;"


# ------------------------------------------------------------ neue Datenbank
def test_neue_datenbank_ohne_kopie(pfad):
    uhr = FesteUhr()
    assert migrieren(pfad, uhr=uhr) == max(s.version for s in SCHRITTE)
    assert user_version(pfad) == max(s.version for s in SCHRITTE)
    assert {"fahrzeug", "protokoll", "einstellung"} <= _tabellen(pfad)
    assert _kopien(pfad) == []


def test_neue_datenbank_mehrere_schritte_ohne_kopie(pfad):
    assert migrieren(pfad, schritte=[S1, S2, S3], uhr=FesteUhr()) == 3
    assert _kopien(pfad) == []
    assert {"zusatz_v2", "zusatz_v3"} <= _tabellen(pfad)


def test_protokolleintrag_je_schritt(pfad):
    uhr = FesteUhr()
    migrieren(pfad, schritte=[S1, S2], uhr=uhr)
    eintraege = _migrationseintraege(pfad)
    assert len(eintraege) == 2
    for nummer, eintrag in enumerate(eintraege, start=1):
        assert eintrag["tabelle"] == "schema"
        assert eintrag["eintrag_id"] == str(nummer)
        assert eintrag["vorher"] == {"version": nummer - 1}
        assert eintrag["nachher"] == {"version": nummer}
        assert not eintrag["benutzer"]
        assert als_utc(eintrag["zeitpunkt"]) == uhr.zeit


def test_uhr_optional(pfad):
    migrieren(pfad)
    assert user_version(pfad) == SCHRITTE[-1].version
    als_utc(_migrationseintraege(pfad)[0]["zeitpunkt"])


def test_wiederholte_migration_ohne_wirkung(pfad):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    inhalt = pfad.read_bytes()
    assert migrieren(pfad, schritte=[S1], uhr=FesteUhr()) == 1
    assert pfad.read_bytes() == inhalt
    assert _kopien(pfad) == []
    assert len(_migrationseintraege(pfad)) == 1


# --------------------------------------------------------- bestehende Datenbank
def test_bestehende_datenbank_erhaelt_kopie(pfad):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    _daten_einfuegen(pfad)
    assert migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr()) == 2
    kopie = pfad.with_name("car_cost_pilot.vor_v2.db")
    assert _kopien(pfad) == [kopie.name]
    assert user_version(kopie) == 1
    assert "zusatz_v2" not in _tabellen(kopie)
    assert roh(kopie, "SELECT schluessel FROM einstellung") == [("probe",)]
    assert user_version(pfad) == 2


def test_hoechstens_zwei_kopien_schrittweise(pfad):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2, S3], uhr=FesteUhr())
    assert _kopien(pfad) == ["car_cost_pilot.vor_v2.db", "car_cost_pilot.vor_v3.db"]
    migrieren(pfad, schritte=[S1, S2, S3, S4], uhr=FesteUhr())
    assert _kopien(pfad) == ["car_cost_pilot.vor_v3.db", "car_cost_pilot.vor_v4.db"]
    assert user_version(pfad.with_name("car_cost_pilot.vor_v4.db")) == 3


def test_hoechstens_zwei_kopien_in_einem_lauf(pfad):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    assert migrieren(pfad, schritte=[S1, S2, S3, S4], uhr=FesteUhr()) == 4
    assert _kopien(pfad) == ["car_cost_pilot.vor_v3.db", "car_cost_pilot.vor_v4.db"]
    assert user_version(pfad.with_name("car_cost_pilot.vor_v3.db")) == 2


def test_andere_dateien_bleiben_unberuehrt(pfad):
    fremd = pfad.with_name("andere_datei.db")
    fremd.write_bytes(b"fremder inhalt")
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2, S3, S4], uhr=FesteUhr())
    assert fremd.read_bytes() == b"fremder inhalt"


# ------------------------------------------------------------ atomar je Schritt
FEHLERHAFT = Migration(
    2,
    "CREATE TABLE halb_fertig (wert INTEGER) STRICT;\n"
    "INSERT INTO halb_fertig (wert) VALUES (1);\n"
    "INSERT INTO gibt_es_nicht (wert) VALUES (1);",
)


def test_fehler_im_schritt_ohne_teilaenderung(pfad):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    _daten_einfuegen(pfad)
    with pytest.raises(MigrationsFehler):
        migrieren(pfad, schritte=[S1, FEHLERHAFT], uhr=FesteUhr())
    assert user_version(pfad) == 1
    assert "halb_fertig" not in _tabellen(pfad)
    assert roh(pfad, "SELECT schluessel FROM einstellung") == [("probe",)]
    assert len(_migrationseintraege(pfad)) == 1


def test_fehler_im_spaeteren_schritt_behaelt_vorige(pfad):
    with pytest.raises(MigrationsFehler):
        migrieren(pfad, schritte=[S1, FEHLERHAFT], uhr=FesteUhr())
    assert user_version(pfad) == 1
    assert "fahrzeug" in _tabellen(pfad)
    assert "halb_fertig" not in _tabellen(pfad)


def test_fehler_im_ersten_schritt_laesst_datenbank_leer(pfad):
    kaputt = Migration(
        1,
        "CREATE TABLE erste (wert INTEGER) STRICT;\nDAS IST KEIN SQL;",
    )
    with pytest.raises(MigrationsFehler):
        migrieren(pfad, schritte=[kaputt], uhr=FesteUhr())
    assert user_version(pfad) == 0
    assert "erste" not in _tabellen(pfad)


def test_fehlermeldung_ohne_sql_und_pfad(pfad):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    with pytest.raises(MigrationsFehler) as fehler:
        migrieren(pfad, schritte=[S1, FEHLERHAFT], uhr=FesteUhr())
    meldung = str(fehler.value)
    for verboten in ("gibt_es_nicht", "INSERT", "CREATE", str(pfad), pfad.name):
        assert verboten not in meldung


# ------------------------------------------------------------ neuere Datenbank
def test_neuere_datenbank_bleibt_unveraendert(pfad):
    migrieren(pfad, schritte=[S1, S2, S3], uhr=FesteUhr())
    inhalt = pfad.read_bytes()
    kopien = _kopien(pfad)
    with pytest.raises(MigrationsFehler) as fehler:
        migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    assert not isinstance(fehler.value, MigrationAngehalten)
    assert pfad.read_bytes() == inhalt
    assert _kopien(pfad) == kopien


# ------------------------------------------------------------------ Rücksetzen
def _auf_v2_mit_kopie(pfad: Path) -> None:
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    _daten_einfuegen(pfad, "vor_migration")
    migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())


def test_zuruecksetzen_stellt_kopie_wieder_her(pfad):
    _auf_v2_mit_kopie(pfad)
    _daten_einfuegen(pfad, "nach_migration")
    uhr = FesteUhr()
    uhr.weiter(days=3)
    assert zuruecksetzen(pfad, uhr=uhr) == 1
    assert user_version(pfad) == 1
    assert "zusatz_v2" not in _tabellen(pfad)
    # Eingaben seit der Migration gehen verloren.
    schluessel = {z[0] for z in roh(pfad, "SELECT schluessel FROM einstellung")}
    assert "vor_migration" in schluessel
    assert "nach_migration" not in schluessel
    assert _kopien(pfad) == ["car_cost_pilot.vor_v2.db"]
    assert _sperre(pfad) == {"version": 2}
    letzter = _migrationseintraege(pfad)[-1]
    assert letzter["vorher"] == {"version": 2}
    assert letzter["nachher"] == {"version": 1}
    assert als_utc(letzter["zeitpunkt"]) == uhr.zeit


def test_zuruecksetzen_nimmt_hoechste_kopie(pfad):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    migrieren(pfad, schritte=[S1, S2, S3], uhr=FesteUhr())
    assert zuruecksetzen(pfad, uhr=FesteUhr()) == 2
    assert user_version(pfad) == 2
    assert "zusatz_v2" in _tabellen(pfad)
    assert "zusatz_v3" not in _tabellen(pfad)
    assert _sperre(pfad) == {"version": 3}


def test_zuruecksetzen_ohne_kopie(pfad):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    inhalt = pfad.read_bytes()
    with pytest.raises(MigrationsFehler):
        zuruecksetzen(pfad, uhr=FesteUhr())
    assert pfad.read_bytes() == inhalt


def test_zuruecksetzen_uhr_optional(pfad):
    _auf_v2_mit_kopie(pfad)
    assert zuruecksetzen(pfad) == 1


# ------------------------------------------------------- Sperre nach Rücksetzen
def test_sperre_verhindert_erneute_migration(pfad):
    _auf_v2_mit_kopie(pfad)
    zuruecksetzen(pfad, uhr=FesteUhr())
    inhalt = pfad.read_bytes()
    with pytest.raises(MigrationAngehalten):
        migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr())
    assert pfad.read_bytes() == inhalt
    assert _kopien(pfad) == ["car_cost_pilot.vor_v2.db"]


def test_vorherige_integrationsversion_laeuft_trotz_sperre(pfad):
    _auf_v2_mit_kopie(pfad)
    zuruecksetzen(pfad, uhr=FesteUhr())
    assert migrieren(pfad, schritte=[S1], uhr=FesteUhr()) == 1
    assert user_version(pfad) == 1


def test_freigeben_hebt_sperre_auf(pfad):
    _auf_v2_mit_kopie(pfad)
    zuruecksetzen(pfad, uhr=FesteUhr())
    anzahl = len(protokoll_roh(pfad))
    migration_freigeben(pfad, uhr=FesteUhr())
    assert _sperre(pfad) is None
    assert len(protokoll_roh(pfad)) == anzahl + 1
    assert migrieren(pfad, schritte=[S1, S2], uhr=FesteUhr()) == 2
    assert "zusatz_v2" in _tabellen(pfad)


def test_freigeben_uhr_optional(pfad):
    _auf_v2_mit_kopie(pfad)
    zuruecksetzen(pfad)
    migration_freigeben(pfad)
    assert _sperre(pfad) is None


def test_freigeben_ohne_sperre_ohne_wirkung(pfad):
    migrieren(pfad, schritte=[S1], uhr=FesteUhr())
    vorher = protokoll_roh(pfad)
    migration_freigeben(pfad, uhr=FesteUhr())
    assert _sperre(pfad) is None
    assert protokoll_roh(pfad) == vorher
    assert user_version(pfad) == 1


# ------------------------------------------------- Skript ohne letztes Semikolon
def test_letzte_anweisung_ohne_semikolon_wird_ausgefuehrt(pfad):
    schritt = Migration(
        2,
        "CREATE TABLE ohne_ende_a (wert INTEGER) STRICT;\n"
        "CREATE TABLE ohne_ende_b (wert INTEGER) STRICT\n",
    )
    assert migrieren(pfad, schritte=[S1, schritt], uhr=FesteUhr()) == 2
    assert {"ohne_ende_a", "ohne_ende_b"} <= _tabellen(pfad)
