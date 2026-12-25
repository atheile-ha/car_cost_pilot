"""AP7c, Pflichtprüfungen 1 und 26 (Datenbankteil): Migrationen 0003 und 0004.

`schema_ap07b_k1.sql` (Version 2) und `schema_ap07c_v3.sql` (Version 3) sind
verfolgte Kopien der Schemas im jeweiligen Stand. Alle Werte sind erfunden.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from custom_components.car_cost_pilot.kern.daten.fehler import MigrationsFehler
from custom_components.car_cost_pilot.kern.daten.migrationen import (
    SCHRITTE,
    Migration,
    migrieren,
)

from .hilfen import roh, user_version
from .hilfen_uhr import FesteUhr
from .test_migration_fuellstand import (
    FAHRZEUG_A,
    FAHRZEUG_B,
    ZEIT,
    _fahrzeug,
    _tankung,
    altbestand_anlegen,
)

SCHEMA_K1 = Path(__file__).with_name("schema_ap07b_k1.sql")
SCHEMA_V3 = Path(__file__).with_name("schema_ap07c_v3.sql")
BIS_V2 = [s for s in SCHRITTE if s.version <= 2]
BIS_V3 = [s for s in SCHRITTE if s.version <= 3]
BIS_V4 = [s for s in SCHRITTE if s.version <= 4]
BILD_A = "70000000-0000-4000-8000-000000000001"
EINSTELLUNGEN_K1 = {
    "auswahl_kraftstoffsorten": {
        "benzin": ["Super E5"],
        "diesel": ["Diesel B7"],
        "lpg": [],
        "cng": [],
    },
    "auswahl_tags": ["Urlaub"],
    "papierkorb_tage": 45,
}


def _schritt(version: int) -> Migration:
    return next(s for s in SCHRITTE if s.version == version)


def _spalten(pfad: Path, tabelle: str) -> list[str]:
    return [z[1] for z in roh(pfad, f"PRAGMA table_info({tabelle})")]


def _tabellen(pfad: Path) -> list[str]:
    return [
        z[0]
        for z in roh(
            pfad,
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name",
        )
    ]


def _tankungen(pfad: Path, spalten: list[str]) -> list[tuple]:
    return roh(pfad, f"SELECT {', '.join(spalten)} FROM tankung ORDER BY id")


def _schema_laden(pfad: Path, schema: Path) -> None:
    v = sqlite3.connect(pfad)
    try:
        v.executescript(schema.read_text(encoding="utf-8"))
    finally:
        v.close()


def _inhalt_gleich(a: Path, b: Path) -> None:
    assert _tabellen(a) == _tabellen(b)
    for tabelle in _tabellen(a):
        info = f"PRAGMA table_info({tabelle})"
        assert roh(a, info) == roh(b, info), tabelle


@pytest.fixture
def pfad_k1(tmp_path) -> Path:
    ziel = tmp_path / "car_cost_pilot.db"
    altbestand_anlegen(ziel, EINSTELLUNGEN_K1, schema=SCHEMA_K1)
    return ziel


@pytest.fixture
def pfad_v3(tmp_path) -> Path:
    ziel = tmp_path / "car_cost_pilot.db"
    altbestand_anlegen(ziel, EINSTELLUNGEN_K1, schema=SCHEMA_V3)
    return ziel


# ------------------------------------------------------- Stand der Fixtures
def test_p1_fixture_k1_entspricht_dem_stand_nach_schritt_zwei(tmp_path):
    migriert = tmp_path / "migriert.db"
    migrieren(migriert, schritte=BIS_V2, uhr=FesteUhr())
    geladen = tmp_path / "geladen.db"
    _schema_laden(geladen, SCHEMA_K1)
    assert user_version(geladen) == 2
    _inhalt_gleich(migriert, geladen)


def test_p26_fixture_v3_entspricht_dem_stand_nach_schritt_drei(tmp_path):
    migriert = tmp_path / "migriert.db"
    migrieren(migriert, schritte=BIS_V3, uhr=FesteUhr())
    geladen = tmp_path / "geladen.db"
    _schema_laden(geladen, SCHEMA_V3)
    assert user_version(geladen) == 3
    _inhalt_gleich(migriert, geladen)


# ------------------------------------------------------------ Migration 0003
def test_p1_schritt_drei_legt_spalte_und_tabelle_an(pfad_k1):
    spalten = _spalten(pfad_k1, "tankung")
    vorher = _tankungen(pfad_k1, spalten)
    assert "benutzer_einstellung" not in _tabellen(pfad_k1)

    assert migrieren(pfad_k1, schritte=BIS_V3, uhr=FesteUhr()) == 3

    assert user_version(pfad_k1) == 3
    assert _spalten(pfad_k1, "tankung") == [*spalten, "fuellstand_vorher_prozent"]
    assert _tankungen(pfad_k1, spalten) == vorher
    assert roh(pfad_k1, "SELECT DISTINCT fuellstand_vorher_prozent FROM tankung") == [
        (None,)
    ]
    assert _spalten(pfad_k1, "benutzer_einstellung") == [
        "benutzer_id",
        "schluessel",
        "wert",
        "geaendert_am",
    ]
    assert roh(pfad_k1, "SELECT COUNT(*) FROM benutzer_einstellung") == [(0,)]


def test_p1_einstellungen_bleiben_beim_schritt_drei(pfad_k1):
    vorher = roh(pfad_k1, "SELECT schluessel, wert FROM einstellung ORDER BY 1")
    migrieren(pfad_k1, schritte=BIS_V3, uhr=FesteUhr())
    assert roh(pfad_k1, "SELECT schluessel, wert FROM einstellung ORDER BY 1") == vorher


def test_p1_sicherungskopie_vor_v3(pfad_k1):
    migrieren(pfad_k1, schritte=BIS_V3, uhr=FesteUhr())
    kopie = pfad_k1.with_name("car_cost_pilot.vor_v3.db")
    assert kopie.is_file()
    assert user_version(kopie) == 2
    assert "fuellstand_vorher_prozent" not in _spalten(kopie, "tankung")
    assert "benutzer_einstellung" not in _tabellen(kopie)


def test_p1_fehler_im_schritt_drei_rollt_alles_zurueck(pfad_k1):
    kaputt = Migration(
        3, _schritt(3).skript + "\nINSERT INTO gibt_es_nicht VALUES (1);"
    )
    with pytest.raises(MigrationsFehler):
        migrieren(pfad_k1, schritte=[*BIS_V2, kaputt], uhr=FesteUhr())
    assert user_version(pfad_k1) == 2
    assert "fuellstand_vorher_prozent" not in _spalten(pfad_k1, "tankung")
    assert "benutzer_einstellung" not in _tabellen(pfad_k1)


def test_p1_zweiter_lauf_aendert_nichts(pfad_k1):
    migrieren(pfad_k1, schritte=BIS_V3, uhr=FesteUhr())
    inhalt = pfad_k1.read_bytes()
    assert migrieren(pfad_k1, schritte=BIS_V3, uhr=FesteUhr()) == 3
    assert pfad_k1.read_bytes() == inhalt


@pytest.fixture(params=["frisch", "migriert"])
def ziel(request, tmp_path) -> Path:
    datei = tmp_path / "car_cost_pilot.db"
    if request.param == "migriert":
        altbestand_anlegen(datei, EINSTELLUNGEN_K1, schema=SCHEMA_K1)
    final = SCHRITTE[-1].version
    assert migrieren(datei, uhr=FesteUhr()) == final
    if request.param == "frisch":
        v = sqlite3.connect(datei)
        _fahrzeug(v, FAHRZEUG_A, "Testwagen Alpha")
        v.commit()
        v.close()
    return datei


def test_p1_frisch_und_migriert_haben_dieselben_spalten(tmp_path):
    frisch = tmp_path / "frisch.db"
    alt = tmp_path / "alt" / "car_cost_pilot.db"
    altbestand_anlegen(alt, EINSTELLUNGEN_K1, schema=SCHEMA_K1)
    for datei in (frisch, alt):
        migrieren(datei, uhr=FesteUhr())
    _inhalt_gleich(frisch, alt)
    assert "benutzer_einstellung" in _tabellen(frisch)


@pytest.mark.parametrize(
    ("voll", "vorher", "erlaubt"),
    [
        (0, 0, True),
        (0, 99, True),
        (0, None, True),
        (1, None, True),
        (0, -1, False),
        (0, 100, False),
        (1, 50, False),
        (1, 0, False),
        (0, "viel", False),
    ],
)
def test_p1_pruefregel_des_fuellstands_vorher(ziel, voll, vorher, erlaubt):
    v = sqlite3.connect(ziel)
    try:
        werte = {"voll": voll, "fuellstand_vorher_prozent": vorher}
        if erlaubt:
            _tankung(v, 90, FAHRZEUG_A, "2025-05-01", 12_000, **werte)
        else:
            with pytest.raises(sqlite3.IntegrityError):
                _tankung(v, 90, FAHRZEUG_A, "2025-05-01", 12_000, **werte)
    finally:
        v.close()


def test_p1_vorher_und_nachher_zugleich_in_der_datenbank_moeglich(ziel):
    """Die Reihenfolge `vorher < nachher` prüft der Code, nicht die Datenbank."""
    v = sqlite3.connect(ziel)
    try:
        _tankung(
            v,
            91,
            FAHRZEUG_A,
            "2025-05-02",
            12_100,
            voll=0,
            fuellstand_prozent=60,
            fuellstand_vorher_prozent=10,
        )
    finally:
        v.close()


@pytest.mark.parametrize(
    ("wert", "erlaubt"),
    [('"dunkel"', True), ('{"a": 1}', True), ("kein json", False), (None, False)],
)
def test_p1_regel_der_benutzereinstellung(ziel, wert, erlaubt):
    v = sqlite3.connect(ziel)
    try:
        sql = (
            "INSERT INTO benutzer_einstellung (benutzer_id, schluessel, wert, "
            "geaendert_am) VALUES (?, ?, ?, ?)"
        )
        if erlaubt:
            v.execute(sql, ("benutzer-1", "darstellung", wert, ZEIT))
        else:
            with pytest.raises(sqlite3.IntegrityError):
                v.execute(sql, ("benutzer-1", "darstellung", wert, ZEIT))
    finally:
        v.close()


def test_p1_benutzereinstellung_je_benutzer_und_schluessel_nur_einmal(ziel):
    v = sqlite3.connect(ziel)
    try:
        sql = (
            "INSERT INTO benutzer_einstellung (benutzer_id, schluessel, wert, "
            "geaendert_am) VALUES (?, ?, ?, ?)"
        )
        v.execute(sql, ("benutzer-1", "darstellung", '"hell"', ZEIT))
        v.execute(sql, ("benutzer-2", "darstellung", '"hell"', ZEIT))
        with pytest.raises(sqlite3.IntegrityError):
            v.execute(sql, ("benutzer-1", "darstellung", '"dunkel"', ZEIT))
    finally:
        v.close()


# ------------------------------------------------------------ Migration 0004
def _bild(v: sqlite3.Connection, fahrzeug: str, klein: bytes, gross: bytes) -> None:
    v.execute(
        "INSERT INTO fahrzeugbild (fahrzeug_id, klein, gross, geaendert_am) "
        "VALUES (?, ?, ?, ?)",
        (fahrzeug, klein, gross, ZEIT),
    )


def test_p26_schritt_vier_legt_tabelle_an_und_laesst_daten_unveraendert(pfad_v3):
    spalten = _spalten(pfad_v3, "tankung")
    vorher = _tankungen(pfad_v3, spalten)
    assert "fahrzeugbild" not in _tabellen(pfad_v3)

    assert migrieren(pfad_v3, schritte=BIS_V4, uhr=FesteUhr()) == 4

    assert user_version(pfad_v3) == 4
    assert _tankungen(pfad_v3, spalten) == vorher
    assert _spalten(pfad_v3, "fahrzeugbild") == [
        "fahrzeug_id",
        "klein",
        "gross",
        "geaendert_am",
        "geaendert_von",
    ]
    assert roh(pfad_v3, "SELECT COUNT(*) FROM fahrzeugbild") == [(0,)]


def test_p26_sicherungskopie_vor_v4(pfad_v3):
    migrieren(pfad_v3, uhr=FesteUhr())
    kopie = pfad_v3.with_name("car_cost_pilot.vor_v4.db")
    assert kopie.is_file()
    assert user_version(kopie) == 3
    assert "fahrzeugbild" not in _tabellen(kopie)


def test_p26_fehler_im_schritt_vier_rollt_zurueck(pfad_v3):
    kaputt = Migration(
        4, _schritt(4).skript + "\nINSERT INTO gibt_es_nicht VALUES (1);"
    )
    with pytest.raises(MigrationsFehler):
        migrieren(pfad_v3, schritte=[*BIS_V3, kaputt], uhr=FesteUhr())
    assert user_version(pfad_v3) == 3
    assert "fahrzeugbild" not in _tabellen(pfad_v3)


def test_p26_zweiter_lauf_aendert_nichts(pfad_v3):
    migrieren(pfad_v3, schritte=BIS_V4, uhr=FesteUhr())
    inhalt = pfad_v3.read_bytes()
    assert migrieren(pfad_v3, schritte=BIS_V4, uhr=FesteUhr()) == 4
    assert pfad_v3.read_bytes() == inhalt


def test_p26_migration_von_version_zwei_in_einem_lauf(pfad_k1):
    assert migrieren(pfad_k1, uhr=FesteUhr()) == SCHRITTE[-1].version
    assert {"fahrzeugbild", "benutzer_einstellung"} <= set(_tabellen(pfad_k1))


@pytest.mark.parametrize(
    ("klein", "gross", "erlaubt"),
    [
        (1, 1, True),
        (61_440, 409_600, True),
        (0, 10, False),
        (10, 0, False),
        (61_441, 10, False),
        (10, 409_601, False),
    ],
)
def test_p26_groessengrenzen_der_bildspalten(ziel, klein, gross, erlaubt):
    v = sqlite3.connect(ziel)
    try:
        if erlaubt:
            _bild(v, FAHRZEUG_A, b"k" * klein, b"g" * gross)
        else:
            with pytest.raises(sqlite3.IntegrityError):
                _bild(v, FAHRZEUG_A, b"k" * klein, b"g" * gross)
    finally:
        v.close()


def test_p26_bild_nur_mit_beiden_teilen_und_nur_einmal_je_fahrzeug(ziel):
    v = sqlite3.connect(ziel)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            v.execute(
                "INSERT INTO fahrzeugbild (fahrzeug_id, klein, gross, geaendert_am) "
                "VALUES (?, NULL, ?, ?)",
                (FAHRZEUG_A, b"g", ZEIT),
            )
        _bild(v, FAHRZEUG_A, b"k", b"g")
        with pytest.raises(sqlite3.IntegrityError):
            _bild(v, FAHRZEUG_A, b"k2", b"g2")
    finally:
        v.close()


def test_p26_bild_folgt_dem_fahrzeug_beim_endgueltigen_loeschen(ziel):
    v = sqlite3.connect(ziel)
    try:
        v.execute("PRAGMA foreign_keys = ON")
        _bild(v, FAHRZEUG_A, b"k", b"g")
        with pytest.raises(sqlite3.IntegrityError):
            _bild(v, "unbekannt", b"k", b"g")
        v.execute("DELETE FROM fahrzeug WHERE id = ?", (FAHRZEUG_A,))
        assert v.execute("SELECT COUNT(*) FROM fahrzeugbild").fetchone() == (0,)
    finally:
        v.close()


def _alle_zeilen(pfad: Path) -> dict[str, list[tuple]]:
    return {
        tabelle: roh(pfad, f"SELECT * FROM {tabelle} ORDER BY rowid")
        for tabelle in _tabellen(pfad)
    }


def test_p26_zeile_fuer_zeile_zwei_fahrzeuge_ohne_bild(pfad_v3):
    """Bestand mit zwei Fahrzeugen: alle Zeilen bleiben gleich, keines hat ein Bild."""
    vorher = _alle_zeilen(pfad_v3)
    assert [z[0] for z in vorher["fahrzeug"]] == [FAHRZEUG_A, FAHRZEUG_B]
    assert all(vorher[t] for t in ("besitz", "restwert", "regel", "tankung"))

    migrieren(pfad_v3, uhr=FesteUhr())

    nachher = _alle_zeilen(pfad_v3)
    assert nachher.pop("fahrzeugbild") == []
    # Die Migration schreibt je Lauf Protokollzeilen der Aktion „migration“.
    alt = vorher.pop("protokoll")
    neu = nachher.pop("protokoll")
    assert neu[: len(alt)] == alt
    zusatz = roh(pfad_v3, "SELECT aktion FROM protokoll ORDER BY rowid")[len(alt) :]
    assert zusatz
    assert {z[0] for z in zusatz} == {"migration"}
    assert nachher == vorher
    ohne_bild = roh(
        pfad_v3,
        "SELECT f.id FROM fahrzeug f LEFT JOIN fahrzeugbild b "
        "ON b.fahrzeug_id = f.id WHERE b.fahrzeug_id IS NULL ORDER BY f.id",
    )
    assert ohne_bild == [(FAHRZEUG_A,), (FAHRZEUG_B,)]
