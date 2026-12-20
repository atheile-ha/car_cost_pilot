"""AP7b-K A1 (Pflichtprüfung 1): Migration 0002 auf eine Datenbank im Stand AP7a.

`schema_ap07a.sql` ist die unveränderte Kopie des Schemas aus dem Tag `ap07a`.
Alle Werte sind erfunden.
"""

from __future__ import annotations

import json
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

BIS_V2 = [s for s in SCHRITTE if s.version <= 2]
SCHEMA_AP07A = Path(__file__).with_name("schema_ap07a.sql")
ZEIT = "2025-01-05T10:00:00+00:00"
FAHRZEUG_A = "10000000-0000-4000-8000-000000000001"
FAHRZEUG_B = "10000000-0000-4000-8000-000000000002"
SORTEN = ["Super E5", "Super E10", "Diesel B7"]
EINSTELLUNGEN = {
    "auswahl_kraftstoffsorten": SORTEN,
    "auswahl_tags": ["Urlaub", "Arbeit"],
    "auswahl_unterarten": {"wartung": ["Inspektion"]},
    "auswahl_kategorien": [
        {"schluessel": s, "name": None, "aktiv": True}
        for s in (
            "versicherung",
            "behoerde",
            "wartung",
            "pflege",
            "leasing_miete",
            "dienstwagen",
            "sonstiges",
            "einnahme",
            "einnahme_energie",
        )
    ],
    "papierkorb_tage": 45,
}


def _zeile(v: sqlite3.Connection, tabelle: str, **werte) -> None:
    spalten = ", ".join(werte)
    platzhalter = ", ".join("?" * len(werte))
    v.execute(
        f"INSERT INTO {tabelle} ({spalten}) VALUES ({platzhalter})",
        tuple(werte.values()),
    )


def _fahrzeug(v, kennung: str, name: str) -> None:
    _zeile(
        v,
        "fahrzeug",
        id=kennung,
        name=name,
        hersteller="Beispielwerke",
        modell="Kompakt 1.2",
        antrieb="verbrenner",
        kraftstoffart="benzin",
        erstellt_am=ZEIT,
    )


def _tankung(v, nummer: int, fahrzeug: str, tag: str, km: int, **abweichungen) -> None:
    _zeile(
        v,
        "tankung",
        **{
            "id": f"20000000-0000-4000-8000-{nummer:012d}",
            "fahrzeug_id": fahrzeug,
            "zeitpunkt": f"{tag}T12:00:00+01:00",
            "km": km,
            "menge_ml": 40_000,
            "betrag_cent": 7_000,
            "erstellt_am": ZEIT,
        }
        | abweichungen,
    )


def altbestand_anlegen(
    pfad: Path, einstellungen: dict | None = None, schema: Path = SCHEMA_AP07A
) -> None:
    """Datenbank im Stand AP7a (oder eines späteren Schemas) mit Zeilen im damaligen Format."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    v = sqlite3.connect(pfad)
    try:
        v.executescript(schema.read_text(encoding="utf-8"))
        _fahrzeug(v, FAHRZEUG_A, "Testwagen Alpha")
        _fahrzeug(v, FAHRZEUG_B, "Testwagen Beta")
        _zeile(
            v,
            "besitz",
            id="30000000-0000-4000-8000-000000000001",
            fahrzeug_id=FAHRZEUG_A,
            art="kauf",
            bezugsweg="freier_markt",
            beginn="2025-01-10",
            km_beginn=10_000,
            kaufpreis_cent=1_500_000,
            erstellt_am=ZEIT,
        )
        _zeile(
            v,
            "restwert",
            id="40000000-0000-4000-8000-000000000001",
            fahrzeug_id=FAHRZEUG_A,
            datum="2025-06-01",
            wert_cent=1_200_000,
            quelle_art="schaetzung",
            erstellt_am=ZEIT,
        )
        _zeile(
            v,
            "regel",
            id="50000000-0000-4000-8000-000000000001",
            fahrzeug_id=FAHRZEUG_A,
            kategorie="versicherung",
            bezeichnung="Haftpflicht Beispiel",
            betraege=json.dumps([{"ab": "2025-01-01", "betrag_cent": 40_000}]),
            intervall_monate=1,
            faelligkeitstag=28,
            start="2025-01-01",
            ende="2025-03-31",
            modus="bestaetigung",
            erzeugt_bis="2025-03-31",
            erstellt_am=ZEIT,
        )
        _zeile(
            v,
            "kostenposten",
            id="60000000-0000-4000-8000-000000000001",
            fahrzeug_id=FAHRZEUG_A,
            datum="2025-02-15",
            kategorie="wartung",
            bezeichnung="Werkstattbesuch Beispiel",
            betrag_cent=25_000,
            tags=json.dumps(["Urlaub"]),
            erstellt_am=ZEIT,
        )
        _tankung(v, 1, FAHRZEUG_A, "2025-02-10", 10_500)
        _tankung(v, 2, FAHRZEUG_A, "2025-03-10", 11_100, kraftstoffsorte="Super E10")
        _tankung(v, 3, FAHRZEUG_A, "2025-03-20", 11_300, voll=0, menge_ml=15_000)
        _tankung(
            v,
            4,
            FAHRZEUG_A,
            "2025-04-10",
            11_700,
            waehrung="CHF",
            original_betrag_cent=6_600,
            kurs_eur="1.05",
        )
        _tankung(v, 5, FAHRZEUG_B, "2025-02-01", 21_000, geloescht_am=ZEIT)
        for schluessel, wert in (einstellungen or EINSTELLUNGEN).items():
            _zeile(
                v,
                "einstellung",
                schluessel=schluessel,
                wert=json.dumps(wert, ensure_ascii=False),
            )
        v.commit()
    finally:
        v.close()


def _schritt_zwei() -> Migration:
    return next(s for s in SCHRITTE if s.version == 2)


def _spalten(pfad: Path, tabelle: str) -> list[str]:
    return [z[1] for z in roh(pfad, f"PRAGMA table_info({tabelle})")]


def _einstellungen(pfad: Path) -> dict[str, str]:
    return dict(roh(pfad, "SELECT schluessel, wert FROM einstellung"))


def _tankungen(pfad: Path, spalten: list[str]) -> list[tuple]:
    return roh(pfad, f"SELECT {', '.join(spalten)} FROM tankung ORDER BY id")


def _ohne_kommentare(sql: str) -> list[str]:
    zeilen = (z.split("--")[0].split() for z in sql.splitlines())
    return [" ".join(z) for z in zeilen if z]


@pytest.fixture
def pfad(tmp_path) -> Path:
    ziel = tmp_path / "car_cost_pilot.db"
    altbestand_anlegen(ziel)
    return ziel


def test_erster_schritt_steht_wieder_im_stand_ap07a():
    erwartet = SCHEMA_AP07A.read_text(encoding="utf-8")
    assert _ohne_kommentare(SCHRITTE[0].skript) == _ohne_kommentare(erwartet)


def test_migration_legt_spalte_an_und_laesst_tankungen_unveraendert(pfad):
    spalten = _spalten(pfad, "tankung")
    vorher = _tankungen(pfad, spalten)
    assert "fuellstand_prozent" not in spalten

    assert migrieren(pfad, schritte=BIS_V2, uhr=FesteUhr()) == 2

    assert user_version(pfad) == 2
    assert _spalten(pfad, "tankung") == [*spalten, "fuellstand_prozent"]
    assert _tankungen(pfad, spalten) == vorher
    assert roh(pfad, "SELECT DISTINCT fuellstand_prozent FROM tankung") == [(None,)]


def test_sortenliste_wird_zu_vier_gruppen_andere_einstellungen_bleiben(pfad):
    vorher = _einstellungen(pfad)
    migrieren(pfad, schritte=BIS_V2, uhr=FesteUhr())
    nachher = _einstellungen(pfad)

    assert json.loads(nachher["auswahl_kraftstoffsorten"]) == {
        art: SORTEN for art in ("benzin", "diesel", "lpg", "cng")
    }
    for schluessel in set(vorher) - {"auswahl_kraftstoffsorten"}:
        assert nachher[schluessel] == vorher[schluessel], schluessel


def test_einstellung_im_neuen_format_bleibt(tmp_path):
    ziel = tmp_path / "car_cost_pilot.db"
    neu = {"benzin": ["Super E5"], "diesel": ["Diesel B7"], "lpg": [], "cng": []}
    altbestand_anlegen(ziel, {"auswahl_kraftstoffsorten": neu})
    vorher = _einstellungen(ziel)["auswahl_kraftstoffsorten"]
    assert migrieren(ziel, schritte=BIS_V2, uhr=FesteUhr()) == 2
    assert _einstellungen(ziel)["auswahl_kraftstoffsorten"] == vorher


def test_sicherungskopie_im_alten_stand(pfad):
    migrieren(pfad, schritte=BIS_V2, uhr=FesteUhr())
    kopie = pfad.with_name("car_cost_pilot.vor_v2.db")
    assert kopie.is_file()
    assert user_version(kopie) == 1
    assert "fuellstand_prozent" not in _spalten(kopie, "tankung")


def test_fehler_im_schritt_rollt_alles_zurueck(pfad):
    vorher = _einstellungen(pfad)
    kaputt = Migration(
        2, _schritt_zwei().skript + "\nINSERT INTO gibt_es_nicht VALUES (1);"
    )
    with pytest.raises(MigrationsFehler):
        migrieren(pfad, schritte=[SCHRITTE[0], kaputt], uhr=FesteUhr())
    assert user_version(pfad) == 1
    assert "fuellstand_prozent" not in _spalten(pfad, "tankung")
    assert _einstellungen(pfad) == vorher


def test_zweiter_lauf_aendert_nichts(pfad):
    migrieren(pfad, schritte=BIS_V2, uhr=FesteUhr())
    inhalt = pfad.read_bytes()
    assert migrieren(pfad, schritte=BIS_V2, uhr=FesteUhr()) == 2
    assert pfad.read_bytes() == inhalt


# ------------------------------------------------------- frisch gleich migriert
@pytest.fixture(params=["frisch", "migriert"])
def ziel(request, tmp_path) -> Path:
    datei = tmp_path / "car_cost_pilot.db"
    if request.param == "migriert":
        altbestand_anlegen(datei)
    assert migrieren(datei, schritte=BIS_V2, uhr=FesteUhr()) == 2
    if request.param == "frisch":
        v = sqlite3.connect(datei)
        _fahrzeug(v, FAHRZEUG_A, "Testwagen Alpha")
        v.commit()
        v.close()
    return datei


def test_frisch_und_migriert_haben_dieselben_spalten(tmp_path):
    frisch = tmp_path / "frisch.db"
    alt = tmp_path / "alt" / "car_cost_pilot.db"
    altbestand_anlegen(alt)
    for datei in (frisch, alt):
        migrieren(datei, schritte=BIS_V2, uhr=FesteUhr())
    tabellen = "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
    assert roh(frisch, tabellen) == roh(alt, tabellen)
    for (tabelle,) in roh(frisch, tabellen):
        info = f"PRAGMA table_info({tabelle})"
        assert roh(frisch, info) == roh(alt, info), tabelle


@pytest.mark.parametrize(
    ("voll", "fuellstand", "erlaubt"),
    [
        (0, 1, True),
        (0, 100, True),
        (0, None, True),
        (1, None, True),
        (0, 0, False),
        (0, 101, False),
        (1, 50, False),
    ],
)
def test_pruefregel_des_fuellstands(ziel, voll, fuellstand, erlaubt):
    v = sqlite3.connect(ziel)
    try:
        werte = {"voll": voll, "fuellstand_prozent": fuellstand}
        if erlaubt:
            _tankung(v, 90, FAHRZEUG_A, "2025-05-01", 12_000, **werte)
        else:
            with pytest.raises(sqlite3.IntegrityError):
                _tankung(v, 90, FAHRZEUG_A, "2025-05-01", 12_000, **werte)
    finally:
        v.close()
