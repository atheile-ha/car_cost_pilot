"""AP7c-K2, Pflichtprüfung 3 (Datenbankteil): Migration 0005.

`schema_ap07c_v4.sql` ist die verfolgte Kopie des Schemas im Stand Version 4.
Alle Werte sind erfunden.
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
from .test_migration_ap07c import (
    EINSTELLUNGEN_K1,
    _inhalt_gleich,
    _schema_laden,
    _spalten,
    _tabellen,
)
from .test_migration_fuellstand import (
    FAHRZEUG_A,
    FAHRZEUG_B,
    ZEIT,
    _fahrzeug,
    _zeile,
    altbestand_anlegen,
)

SCHEMA_V4 = Path(__file__).with_name("schema_ap07c_v4.sql")
BIS_V4 = [s for s in SCHRITTE if s.version <= 4]
NEUE_SPALTEN = ["original_betrag_cent", "kurs_eur", "land", "anzeige_verbrauch"]
STAFFEL = "80000000-0000-4000-8000-000000000001"


def _ladung(v, nummer: int, fahrzeug: str, **abweichungen) -> None:
    _zeile(
        v,
        "ladung",
        **{
            "id": f"90000000-0000-4000-8000-{nummer:012d}",
            "fahrzeug_id": fahrzeug,
            "herkunft": "manuell",
            "start": f"2025-03-{nummer:02d}T18:00:00+01:00",
            "km": 11_000 + nummer,
            "wh_gemessen": 8_000,
            "betrag_cent": 240,
            "erstellt_am": ZEIT,
        }
        | abweichungen,
    )


def _besitz(v, nummer: int, fahrzeug: str, **abweichungen) -> None:
    _zeile(
        v,
        "besitz",
        **{
            "id": f"31000000-0000-4000-8000-{nummer:012d}",
            "fahrzeug_id": fahrzeug,
            "art": "kauf",
            "bezugsweg": "freier_markt",
            "beginn": "2025-01-10",
            "km_beginn": 500,
            "kaufpreis_cent": 900_000,
            "erstellt_am": ZEIT,
        }
        | abweichungen,
    )


def _voller_bestand(pfad: Path) -> None:
    """Version 4 mit Zeilen in allen Tabellen."""
    altbestand_anlegen(pfad, EINSTELLUNGEN_K1, schema=SCHEMA_V4)
    v = sqlite3.connect(pfad)
    try:
        _zeile(
            v,
            "staffel",
            id=STAFFEL,
            name="Staffel Beispiel",
            gueltig_ab="2025-01-01",
            stufen='[{"ab_km": 10000, "aufschlag_cent": 1000}]',
            erstellt_am=ZEIT,
        )
        _besitz(
            v,
            2,
            FAHRZEUG_B,
            art="leasing_miete",
            bezugsweg="firmenangehoerige",
            kaufpreis_cent=None,
            rate_cent=30_000,
            km_modell="staffel",
            staffel_id=STAFFEL,
        )
        _ladung(v, 1, FAHRZEUG_A, soc_vor=20, soc_nach=80, ladeart="ac")
        _ladung(
            v,
            2,
            FAHRZEUG_A,
            herkunft="integration",
            quelle_domain="lade_test",
            session_id="s-1",
            revision=1,
        )
        _zeile(
            v,
            "bordcomputer",
            id="a0000000-0000-4000-8000-000000000001",
            fahrzeug_id=FAHRZEUG_A,
            art="ablesung",
            datum="2025-03-01",
            km=11_000,
            verbrauch="6.4",
            einheit="l_100km",
            erstellt_am=ZEIT,
        )
        _zeile(
            v,
            "berechtigung",
            benutzer_id="benutzer-1",
            erfassen=1,
            geaendert_am=ZEIT,
            geaendert_von="benutzer-0",
        )
        v.execute(
            "INSERT INTO protokoll (zeitpunkt, aktion, tabelle, eintrag_id) "
            "VALUES (?, ?, ?, ?)",
            (ZEIT, "anlegen", "fahrzeug", FAHRZEUG_A),
        )
        _zeile(
            v,
            "benutzer_einstellung",
            benutzer_id="benutzer-1",
            schluessel="darstellung",
            wert='"dunkel"',
            geaendert_am=ZEIT,
        )
        v.execute(
            "INSERT INTO fahrzeugbild (fahrzeug_id, klein, gross, geaendert_am) "
            "VALUES (?, ?, ?, ?)",
            (FAHRZEUG_A, b"klein", b"gross", ZEIT),
        )
        v.commit()
    finally:
        v.close()


def _alles(pfad: Path) -> dict[str, tuple[list[str], list[tuple]]]:
    ergebnis = {}
    for tabelle in _tabellen(pfad):
        spalten = _spalten(pfad, tabelle)
        zeilen = roh(pfad, f"SELECT {', '.join(spalten)} FROM {tabelle} ORDER BY 1")
        ergebnis[tabelle] = (spalten, zeilen)
    return ergebnis


@pytest.fixture
def pfad_v4(tmp_path) -> Path:
    ziel = tmp_path / "car_cost_pilot.db"
    _voller_bestand(ziel)
    return ziel


@pytest.fixture(params=["frisch", "migriert"])
def verbindung(request, tmp_path):
    datei = tmp_path / "car_cost_pilot.db"
    if request.param == "migriert":
        _voller_bestand(datei)
    migrieren(datei, uhr=FesteUhr())
    assert user_version(datei) == 5
    v = sqlite3.connect(datei)
    v.execute("PRAGMA foreign_keys = ON")
    if request.param == "frisch":
        _fahrzeug(v, FAHRZEUG_A, "Testwagen Alpha")
        _fahrzeug(v, FAHRZEUG_B, "Testwagen Beta")
        _besitz(v, 1, FAHRZEUG_A)
    yield v
    v.close()


def test_p3_fixture_v4_entspricht_dem_stand_nach_schritt_vier(tmp_path):
    migriert = tmp_path / "migriert.db"
    migrieren(migriert, schritte=BIS_V4, uhr=FesteUhr())
    geladen = tmp_path / "geladen.db"
    _schema_laden(geladen, SCHEMA_V4)
    assert user_version(geladen) == 4
    _inhalt_gleich(migriert, geladen)


def test_p3_werte_bleiben_gleich_und_neue_spalten_sind_leer(pfad_v4):
    vorher = _alles(pfad_v4)
    leer = [t for t, (_, zeilen) in vorher.items() if not zeilen]
    assert not leer

    assert migrieren(pfad_v4, uhr=FesteUhr()) == 5

    for tabelle, (spalten, zeilen) in vorher.items():
        neu = roh(pfad_v4, f"SELECT {', '.join(spalten)} FROM {tabelle} ORDER BY 1")
        if tabelle == "protokoll":
            assert set(zeilen) <= set(neu)
        else:
            assert neu == zeilen, tabelle
    assert _spalten(pfad_v4, "besitz") == vorher["besitz"][0]
    assert _spalten(pfad_v4, "ladung") == [*vorher["ladung"][0], *NEUE_SPALTEN]
    assert roh(pfad_v4, f"SELECT DISTINCT {', '.join(NEUE_SPALTEN)} FROM ladung") == [
        (None, None, None, None)
    ]
    assert "besitz_neu" not in _tabellen(pfad_v4)
    assert roh(pfad_v4, "PRAGMA foreign_key_check") == []


def test_p3_frisch_gleich_migriert(tmp_path, pfad_v4):
    frisch = tmp_path / "frisch.db"
    migrieren(frisch, uhr=FesteUhr())
    migrieren(pfad_v4, uhr=FesteUhr())
    assert user_version(frisch) == 5
    _inhalt_gleich(frisch, pfad_v4)
    objekte = (
        "SELECT type, name FROM sqlite_master WHERE tbl_name IN ('besitz','ladung') "
        "ORDER BY type, name"
    )
    assert roh(frisch, objekte) == roh(pfad_v4, objekte)


def test_p3_sicherungskopie_vor_v5(pfad_v4):
    migrieren(pfad_v4, uhr=FesteUhr())
    kopie = pfad_v4.with_name("car_cost_pilot.vor_v5.db")
    assert kopie.is_file()
    assert user_version(kopie) == 4
    assert not set(NEUE_SPALTEN) & set(_spalten(kopie, "ladung"))


def test_p3_fehler_im_schritt_fuenf_rollt_alles_zurueck(pfad_v4):
    skript = next(s for s in SCHRITTE if s.version == 5).skript
    kaputt = Migration(5, skript + "\nINSERT INTO gibt_es_nicht VALUES (1);")
    vorher = _alles(pfad_v4)
    with pytest.raises(MigrationsFehler):
        migrieren(pfad_v4, schritte=[*BIS_V4, kaputt], uhr=FesteUhr())
    assert user_version(pfad_v4) == 4
    nachher = _alles(pfad_v4)
    for tabelle, stand in vorher.items():
        if tabelle != "protokoll":
            assert nachher[tabelle] == stand, tabelle
    assert set(nachher) == set(vorher)


def test_p3_zweiter_lauf_aendert_nichts(pfad_v4):
    assert migrieren(pfad_v4, uhr=FesteUhr()) == 5
    inhalt = pfad_v4.read_bytes()
    assert migrieren(pfad_v4, uhr=FesteUhr()) == 5
    assert pfad_v4.read_bytes() == inhalt


@pytest.mark.parametrize(
    ("art", "bezugsweg", "erlaubt"),
    [
        ("kauf", "haendlerkauf", True),
        ("kauf", "privatkauf", True),
        ("kauf", "freier_markt", True),
        ("kauf", "firmenangehoerige", True),
        ("leasing_miete", "freier_markt", True),
        ("leasing_miete", "haendlerkauf", False),
        ("leasing_miete", "privatkauf", False),
        ("dienstwagen", "haendlerkauf", False),
        ("dienstwagen", "privatkauf", False),
        ("kauf", "schenkung", False),
    ],
)
def test_p3_pruefregel_des_bezugswegs(verbindung, art, bezugsweg, erlaubt):
    werte = {"art": art, "bezugsweg": bezugsweg, "rate_cent": 100}

    def anlegen():
        _besitz(
            verbindung,
            7,
            FAHRZEUG_A,
            beginn="2020-01-01",
            ende="2020-12-31",
            **werte,
        )

    if erlaubt:
        anlegen()
    else:
        with pytest.raises(sqlite3.IntegrityError):
            anlegen()


def test_p3_ueberlappung_beim_anlegen_und_aendern(verbindung):
    with pytest.raises(sqlite3.IntegrityError):
        _besitz(verbindung, 8, FAHRZEUG_A, beginn="2026-01-01")
    _besitz(verbindung, 9, FAHRZEUG_A, beginn="2020-01-01", ende="2020-12-31")
    with pytest.raises(sqlite3.IntegrityError):
        verbindung.execute(
            "UPDATE besitz SET ende = '2025-12-31' WHERE beginn = '2020-01-01'"
        )


def test_p3_loeschen_des_fahrzeugs_nimmt_besitz_und_ladung_mit(verbindung):
    _ladung(verbindung, 9, FAHRZEUG_A)
    verbindung.execute("DELETE FROM fahrzeug WHERE id = ?", (FAHRZEUG_A,))
    for tabelle in ("besitz", "ladung"):
        anzahl = verbindung.execute(
            f"SELECT COUNT(*) FROM {tabelle} WHERE fahrzeug_id = ?", (FAHRZEUG_A,)
        ).fetchone()
        assert anzahl == (0,), tabelle


@pytest.mark.parametrize(("wert", "erlaubt"), [(None, True), (0, True), (-1, False)])
def test_p3_original_betrag_nicht_negativ(verbindung, wert, erlaubt):
    if erlaubt:
        _ladung(verbindung, 11, FAHRZEUG_A, original_betrag_cent=wert)
    else:
        with pytest.raises(sqlite3.IntegrityError):
            _ladung(verbindung, 11, FAHRZEUG_A, original_betrag_cent=wert)
