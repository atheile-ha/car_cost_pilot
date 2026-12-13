"""AP3 Teil B (AP1 N2, N4) und Teil C (Bezug der vereinbarten Laufleistung) im Zugriff.

Sollwerte aus `arbeitspakete/AP03.md`, Abschnitte „Teil B“ und „Teil C“.
"""

from __future__ import annotations

import json

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb, protokoll, zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten

from .hilfen import eintrag, fahrzeug, grundwerte, kontext, roh, rufe

BENUTZER = "5e" * 16
ANDERER = "7d" * 16
ADMIN = "ad" * 16


# ======================================================== Teil B: schreiben
class _KeineSql:
    """Verbindung, deren Benutzung den Test scheitern lässt."""

    def __getattr__(self, name):
        raise AssertionError(f"SQL ausgeführt: {name}")


UNBEKANNTE_TABELLEN = [
    "protokoll",
    "einstellung",
    "berechtigung",
    "sqlite_master",
    "unbekannt",
    "Fahrzeug",
    "",
    "fahrzeug; DROP TABLE fahrzeug",
]
VERBOTENE_SPALTEN = [
    "id",
    "erstellt_am",
    "erstellt_von",
    "geaendert_am",
    "geaendert_von",
    "quelle",
    "gibt_es_nicht",
    "km_beginn",  # Spalte einer anderen Tabelle
    "name = 'x', notiz",
    "notiz) --",
    "Name",
    "",
]


def test_attrappe_ohne_sql_meldet_jede_benutzung():
    """Voraussetzung: Die Attrappe erkennt ausgeführtes SQL wirklich."""
    with pytest.raises(AssertionError, match="execute"):
        _KeineSql().execute("SELECT 1")
    with pytest.raises(AssertionError):
        zugriff.schreiben(_KeineSql(), "fahrzeug", "fz-1", {"notiz": "x"}, kontext())


@pytest.mark.parametrize("tabelle", UNBEKANNTE_TABELLEN)
def test_schreiben_unbekannte_tabelle_ohne_sql(tabelle):
    with pytest.raises(UngueltigeDaten):
        zugriff.schreiben(_KeineSql(), tabelle, "fz-1", {"notiz": "x"}, kontext())


@pytest.mark.parametrize("spalte", VERBOTENE_SPALTEN)
def test_schreiben_verbotene_spalte_ohne_sql(spalte):
    with pytest.raises(UngueltigeDaten):
        zugriff.schreiben(_KeineSql(), "fahrzeug", "fz-1", {spalte: "x"}, kontext())


@pytest.mark.parametrize("spalte", VERBOTENE_SPALTEN)
def test_schreiben_verbotene_spalte_neben_erlaubter(spalte):
    with pytest.raises(UngueltigeDaten):
        zugriff.schreiben(
            _KeineSql(),
            "fahrzeug",
            "fz-1",
            {"notiz": "x", "geloescht_am": None, spalte: "x"},
            kontext(),
        )


@pytest.mark.parametrize("spalte", VERBOTENE_SPALTEN)
def test_schreiben_verbotene_spalte_datenbank_unveraendert(db, spalte):
    fz = fahrzeug(db)
    vorher = rufe(db, zugriff.lesen, "fahrzeug", fz)
    eintraege = rufe(db, protokoll.lesen)
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.schreiben, "fahrzeug", fz, {spalte: "x"}, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz) == vorher
    assert rufe(db, protokoll.lesen) == eintraege


@pytest.mark.parametrize("tabelle", UNBEKANNTE_TABELLEN)
def test_schreiben_unbekannte_tabelle_datenbank_unveraendert(db, tabelle):
    fz = fahrzeug(db)
    vorher = rufe(db, zugriff.lesen, "fahrzeug", fz)
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.schreiben, tabelle, fz, {"notiz": "x"}, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz) == vorher


def test_schreiben_geloescht_am_weiterhin_erlaubt(db):
    fz = fahrzeug(db)
    zeitpunkt = "2030-03-05T08:00:00+00:00"
    rufe(db, zugriff.schreiben, "fahrzeug", fz, {"geloescht_am": zeitpunkt}, kontext())
    gelesen = rufe(db, zugriff.lesen, "fahrzeug", fz, mit_geloeschten=True)
    assert gelesen["geloescht_am"] == zeitpunkt
    rufe(db, zugriff.schreiben, "fahrzeug", fz, {"geloescht_am": None}, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["geloescht_am"] is None


def test_schreiben_aenderbare_spalte_erlaubt(db):
    fz = fahrzeug(db)
    rufe(db, zugriff.schreiben, "fahrzeug", fz, {"notiz": "intern"}, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["notiz"] == "intern"


@pytest.mark.parametrize(
    "tabelle",
    [
        "fahrzeug",
        "staffel",
        "besitz",
        "regel",
        "tankung",
        "ladung",
        "kostenposten",
        "restwert",
        "bordcomputer",
    ],
)
def test_papierkorb_ueber_schreiben_je_tabelle(db, tabelle):
    eintrag_id = eintrag(db, tabelle)
    rufe(db, papierkorb.loeschen, tabelle, eintrag_id, kontext())
    gelesen = rufe(db, zugriff.lesen, tabelle, eintrag_id, mit_geloeschten=True)
    assert gelesen["geloescht_am"] is not None
    rufe(db, papierkorb.wiederherstellen, tabelle, eintrag_id, kontext())
    assert rufe(db, zugriff.lesen, tabelle, eintrag_id)["geloescht_am"] is None


# =========================================== Teil B: Berechtigungsfunktionen
def test_berechtigung_lesen_ohne_eintrag_none(db):
    assert rufe(db, zugriff.berechtigung_lesen, BENUTZER) is None


@pytest.mark.parametrize(
    ("erfassen", "finanzdetails"),
    [(True, False), (False, True), (True, True), (False, False)],
)
def test_berechtigung_lesen_liefert_wahrheitswerte(db, erfassen, finanzdetails):
    rufe(db, zugriff.berechtigung_setzen, BENUTZER, erfassen, finanzdetails, kontext())
    gelesen = rufe(db, zugriff.berechtigung_lesen, BENUTZER)
    assert type(gelesen["erfassen"]) is bool
    assert type(gelesen["finanzdetails"]) is bool
    assert gelesen["erfassen"] is erfassen
    assert gelesen["finanzdetails"] is finanzdetails


UNGUELTIGE_RECHTE = [1, 0, "ja", None, "true", 1.0, [True]]


@pytest.mark.parametrize("wert", UNGUELTIGE_RECHTE)
@pytest.mark.parametrize("position", ["erfassen", "finanzdetails"])
def test_berechtigung_setzen_nur_echte_wahrheitswerte(db, position, wert):
    werte = {"erfassen": True, "finanzdetails": True, position: wert}
    with pytest.raises(UngueltigeDaten) as fehler:
        rufe(
            db,
            zugriff.berechtigung_setzen,
            BENUTZER,
            werte["erfassen"],
            werte["finanzdetails"],
            kontext(),
        )
    assert rufe(db, zugriff.berechtigung_lesen, BENUTZER) is None
    assert rufe(db, protokoll.lesen, "berechtigung") == []
    assert BENUTZER not in str(fehler.value)


@pytest.mark.parametrize("wert", UNGUELTIGE_RECHTE)
def test_berechtigung_ungueltiger_wert_aendert_bestehenden_eintrag_nicht(db, wert):
    rufe(db, zugriff.berechtigung_setzen, BENUTZER, True, False, kontext())
    vorher = rufe(db, zugriff.berechtigung_lesen, BENUTZER)
    eintraege = rufe(db, protokoll.lesen, "berechtigung")
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.berechtigung_setzen, BENUTZER, wert, True, kontext())
    assert rufe(db, zugriff.berechtigung_lesen, BENUTZER) == vorher
    assert rufe(db, protokoll.lesen, "berechtigung") == eintraege


UNGUELTIGE_BENUTZER_IDS = [
    "",
    "5e" * 15 + "5",  # 31 Zeichen
    "5e" * 16 + "5",  # 33 Zeichen
    "5E" * 16,  # Großbuchstaben
    "5e" * 15 + " 5",  # Leerzeichen
    "5e" * 15 + "-5",  # Sonderzeichen
    "5e" * 15 + "_5",
    "5e" * 15 + "'5",
    "5e" * 15 + "x5",
    "5e" * 16 + "\n",
    "benutzer-x",
    None,
    42,
]


@pytest.mark.parametrize("benutzer_id", UNGUELTIGE_BENUTZER_IDS)
def test_berechtigung_setzen_ungueltige_benutzer_id(db, benutzer_id):
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.berechtigung_setzen, benutzer_id, True, True, kontext())
    assert rufe(db, protokoll.lesen, "berechtigung") == []
    assert _anzahl_berechtigungen(db) == 0


def _anzahl_berechtigungen(db) -> int:
    return rufe(
        db, lambda v: v.execute("SELECT count(*) FROM berechtigung").fetchone()[0]
    )


def test_berechtigung_fuer_admin_zulaessig(db):
    rufe(db, zugriff.berechtigung_setzen, ADMIN, False, False, kontext())
    gelesen = rufe(db, zugriff.berechtigung_lesen, ADMIN)
    assert (gelesen["erfassen"], gelesen["finanzdetails"]) == (False, False)


def test_protokoll_berechtigung_mit_true_false(db, db_pfad):
    k = kontext(benutzer=ADMIN)
    rufe(db, zugriff.berechtigung_setzen, BENUTZER, True, False, k)
    rufe(db, zugriff.berechtigung_setzen, BENUTZER, False, True, k)
    rufe(db, zugriff.berechtigung_entfernen, BENUTZER, k)
    eintraege = rufe(db, protokoll.lesen, "berechtigung", BENUTZER)
    assert [e["aktion"] for e in eintraege] == ["anlegen", "aendern", "loeschen"]
    assert eintraege[0]["vorher"] is None
    assert eintraege[0]["nachher"]["erfassen"] is True
    assert eintraege[0]["nachher"]["finanzdetails"] is False
    assert eintraege[1]["vorher"]["erfassen"] is True
    assert eintraege[1]["nachher"]["erfassen"] is False
    assert eintraege[1]["nachher"]["finanzdetails"] is True
    assert eintraege[2]["vorher"]["finanzdetails"] is True
    db.schliessen()
    texte = roh(
        db_pfad,
        "SELECT vorher, nachher FROM protokoll WHERE tabelle = 'berechtigung'"
        " ORDER BY id",
    )
    for vorher, nachher in texte:
        for text in (vorher, nachher):
            if text is None:
                continue
            daten = json.loads(text)
            assert type(daten["erfassen"]) is bool
            assert type(daten["finanzdetails"]) is bool
    assert "true" in texte[0][1]
    assert "false" in texte[0][1]


def test_mehrere_benutzer_getrennt(db):
    rufe(db, zugriff.berechtigung_setzen, BENUTZER, True, False, kontext())
    rufe(db, zugriff.berechtigung_setzen, ANDERER, False, True, kontext())
    assert rufe(db, zugriff.berechtigung_lesen, BENUTZER)["erfassen"] is True
    assert rufe(db, zugriff.berechtigung_lesen, ANDERER)["erfassen"] is False


# ========================================== Teil C: Bezug der Laufleistung
def _leasing(**abweichungen) -> dict:
    werte = {
        "art": "leasing_miete",
        "kaufpreis_cent": None,
        "rate_cent": 29_900,
        "vereinbarte_laufleistung_km": 15_000,
        "laufleistung_bezug": "jahr",
    }
    werte.update(abweichungen)
    return werte


@pytest.mark.parametrize("bezug", ["jahr", "laufzeit"])
def test_laufleistung_bezug_anlegen_und_lesen(db, bezug):
    besitz = eintrag(db, "besitz", **_leasing(laufleistung_bezug=bezug))
    gelesen = rufe(db, zugriff.lesen, "besitz", besitz)
    assert gelesen["laufleistung_bezug"] == bezug
    assert gelesen["vereinbarte_laufleistung_km"] == 15_000


def test_laufleistung_bezug_aendern(db):
    besitz = eintrag(db, "besitz", **_leasing())
    rufe(
        db,
        zugriff.aendern,
        "besitz",
        besitz,
        {"laufleistung_bezug": "laufzeit", "vereinbarte_laufleistung_km": 45_000},
        kontext(),
    )
    gelesen = rufe(db, zugriff.lesen, "besitz", besitz)
    assert gelesen["laufleistung_bezug"] == "laufzeit"
    assert gelesen["vereinbarte_laufleistung_km"] == 45_000
    rufe(
        db,
        zugriff.aendern,
        "besitz",
        besitz,
        {"laufleistung_bezug": None, "vereinbarte_laufleistung_km": None},
        kontext(),
    )
    gelesen = rufe(db, zugriff.lesen, "besitz", besitz)
    assert gelesen["laufleistung_bezug"] is None
    assert gelesen["vereinbarte_laufleistung_km"] is None


def test_laufleistung_bezug_ohne_laufleistung_beim_kauf(db):
    besitz = eintrag(db, "besitz")
    gelesen = rufe(db, zugriff.lesen, "besitz", besitz)
    assert gelesen["laufleistung_bezug"] is None
    assert gelesen["vereinbarte_laufleistung_km"] is None


@pytest.mark.parametrize(
    "abweichung",
    [
        {"laufleistung_bezug": "monat"},
        {"laufleistung_bezug": "Jahr"},
        {"laufleistung_bezug": ""},
        {"laufleistung_bezug": None},
        {"vereinbarte_laufleistung_km": None},
    ],
)
def test_laufleistung_bezug_ungueltig_beim_anlegen(db, abweichung):
    fz = fahrzeug(db)
    with pytest.raises(UngueltigeDaten):
        eintrag(db, "besitz", fz, **_leasing(**abweichung))
    assert rufe(db, zugriff.auflisten, "besitz", fahrzeug_id=fz) == []


@pytest.mark.parametrize(
    "werte",
    [
        {"laufleistung_bezug": "monat"},
        {"laufleistung_bezug": None},
        {"vereinbarte_laufleistung_km": None},
    ],
)
def test_laufleistung_bezug_ungueltig_beim_aendern(db, werte):
    besitz = eintrag(db, "besitz", **_leasing())
    vorher = rufe(db, zugriff.lesen, "besitz", besitz)
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.aendern, "besitz", besitz, werte, kontext())
    assert rufe(db, zugriff.lesen, "besitz", besitz) == vorher


def test_laufleistung_bezug_ohne_laufleistung_beim_aendern(db):
    besitz = eintrag(db, "besitz")
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.aendern,
            "besitz",
            besitz,
            {"laufleistung_bezug": "jahr"},
            kontext(),
        )
    assert rufe(db, zugriff.lesen, "besitz", besitz)["laufleistung_bezug"] is None


def test_laufleistung_bezug_nur_bei_besitz(db):
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.anlegen,
            "fahrzeug",
            grundwerte("fahrzeug", laufleistung_bezug="jahr"),
            kontext(),
        )
