"""AP1: Regeln, die der Code beim Anlegen und Ändern durchsetzt (`pruefungen.py`)."""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb, zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten

from .hilfen import ELEKTRO, PHEV, eintrag, fahrzeug, kontext, rufe

STUFE = {"ab_km": 10000, "aufschlag_cent": 1000}
SCHRITT = {"schritt_ueber_km": 19999, "schritt_cent": 500, "schritt_km": 1000}

# (Tabelle, Spalte, gültige Werte, ungültige Werte, zusätzliche Werte des Eintrags)
FAELLE = [
    (
        "tankung",
        "tags",
        [["urlaub"], ["urlaub", "anhaenger"], []],
        [["urlaub", "urlaub"], [""], [1], "urlaub", {"a": 1}],
        {},
    ),
    (
        "ladung",
        "tags",
        [["urlaub", "anhaenger"]],
        [["x", "x"], [""], [None]],
        {},
    ),
    (
        "kostenposten",
        "tags",
        [["werkstatt_a"]],
        [["a", "a"], [""], [3.5]],
        {},
    ),
    (
        "tankung",
        "merker",
        [
            ["anzeige_geschaetzt"],
            ["km_geschaetzt"],
            ["tankinhalt_geschaetzt"],
            ["reset"],
            ["anzeige_geschaetzt", "km_geschaetzt", "tankinhalt_geschaetzt", "reset"],
            [],
        ],
        [["unbekannt"], ["reset", "reset"], ["Reset"], "reset", [1]],
        {},
    ),
    (
        "ladung",
        "merker",
        [["anzeige_geschaetzt"], ["km_geschaetzt"], ["reset"], []],
        [["tankinhalt_geschaetzt"], ["km_geschaetzt", "km_geschaetzt"], ["soc"]],
        {},
    ),
    (
        "kostenposten",
        "positionen",
        [
            [
                {"bezeichnung": "Motoröl", "betrag_cent": 5000},
                {"bezeichnung": "Filter", "betrag_cent": 2000},
            ],
            [{"bezeichnung": "Komplett", "betrag_cent": 7000}],
            [
                {"bezeichnung": "Teil", "betrag_cent": 9000},
                {"bezeichnung": "Gutschrift", "betrag_cent": -2000},
            ],
            None,
        ],
        [
            [],
            [{"bezeichnung": "Teil", "betrag_cent": 6999}],
            [{"bezeichnung": "Teil", "betrag_cent": 3500}] * 3,
            [{"bezeichnung": "Teil"}],
            [{"betrag_cent": 7000}],
            [{"bezeichnung": "Teil", "betrag_cent": "7000"}],
            [{"bezeichnung": "Teil", "betrag_cent": 7000.0}],
            [{"bezeichnung": 12, "betrag_cent": 7000}],
            ["Teil 70 Euro"],
            {"bezeichnung": "Teil", "betrag_cent": 7000},
        ],
        {"betrag_cent": 7000},
    ),
    (
        "regel",
        "betraege",
        [
            [{"ab": "2030-01-01", "betrag_cent": 50000}],
            [
                {"ab": "2030-01-01", "betrag_cent": 50000},
                {"ab": "2031-01-01", "betrag_cent": 52000},
            ],
        ],
        [
            [],
            [
                {"ab": "2031-01-01", "betrag_cent": 50000},
                {"ab": "2030-01-01", "betrag_cent": 52000},
            ],
            [
                {"ab": "2030-01-01", "betrag_cent": 50000},
                {"ab": "2030-01-01", "betrag_cent": 52000},
            ],
            [{"ab": "2030-02-30", "betrag_cent": 50000}],
            [{"ab": "01.01.2030", "betrag_cent": 50000}],
            [{"ab": "2030-01-01", "betrag_cent": "500"}],
            [{"ab": "2030-01-01", "betrag_cent": 500.5}],
            [{"ab": "2030-01-01"}],
            [{"betrag_cent": 50000}],
            [50000],
        ],
        {},
    ),
    (
        "staffel",
        "stufen",
        [
            [STUFE],
            [STUFE, {"ab_km": 15000, "aufschlag_cent": 2000}],
            [STUFE, {"ab_km": 20000, "aufschlag_cent": 3000, **SCHRITT}],
        ],
        [
            [{"ab_km": 15000, "aufschlag_cent": 2000}, STUFE],
            [STUFE, {"ab_km": 10000, "aufschlag_cent": 2000}],
            [{"ab_km": 10000}],
            [{"aufschlag_cent": 1000}],
            [{"ab_km": "10000", "aufschlag_cent": 1000}],
            [{"ab_km": 10000, "aufschlag_cent": 10.5}],
            [{**STUFE, "schritt_ueber_km": 19999}],
            [{**STUFE, "schritt_ueber_km": 19999, "schritt_cent": 500}],
            [{**STUFE, "schritt_km": 1000}],
            [10000],
        ],
        {},
    ),
    (
        "fahrzeug",
        "quelle_kraftstoff",
        [
            {"typ": "manuell"},
            {"typ": "integration", "domain": "lade_beispiel", "fahrzeug_id": "auto1"},
            None,
        ],
        [
            {"typ": "integration", "domain": "lade_beispiel"},
            {"typ": "integration", "fahrzeug_id": "auto1"},
            {"typ": "integration", "domain": 5, "fahrzeug_id": "auto1"},
            {"typ": "automatisch"},
            {},
            ["manuell"],
            "manuell",
        ],
        {},
    ),
    (
        "fahrzeug",
        "quelle_strom",
        [
            {"typ": "manuell"},
            {"typ": "integration", "domain": "lade_beispiel", "fahrzeug_id": "auto2"},
        ],
        [{"typ": "integration"}, {"typ": None}, [1]],
        {},
    ),
    (
        "fahrzeug",
        "pflichtfelder",
        [{}, {"tankung": ["anzeige_verbrauch"]}],
        [[], ["tankung"], "tankung"],
        {},
    ),
    (
        "tankung",
        "kurs_eur",
        ["1.0345", "1", "0.5", "12.123456"],
        ["0", "0.000", "-1.2", "1,03", "abc", "", "1e3", " 1.2"],
        {"waehrung": "CHF", "original_betrag_cent": 7850},
    ),
    (
        "tankung",
        "anzeige_verbrauch",
        ["6.5", "0", "12"],
        ["-6.5", "6,5", "sechs", "", "6.5 l"],
        {},
    ),
    (
        "besitz",
        "zinssatz",
        ["0.0099", "0", "3"],
        ["-0.5", "1,5", "x"],
        {},
    ),
    (
        "besitz",
        "satz_mehr_eur_km",
        ["0.0712", "0"],
        ["-0.07", "0,07", "sieben"],
        {
            "art": "leasing_miete",
            "rate_cent": 29_900,
            "kaufpreis_cent": None,
            "km_modell": "satz",
        },
    ),
    (
        "besitz",
        "satz_minder_eur_km",
        ["0.0356"],
        ["-0.03", "0.03.5"],
        {
            "art": "leasing_miete",
            "rate_cent": 29_900,
            "kaufpreis_cent": None,
            "km_modell": "satz",
        },
    ),
    (
        "bordcomputer",
        "verbrauch",
        ["6.5", "16.8", "0"],
        ["-1", "6,5", "viel"],
        {"einheit": "l_100km"},
    ),
    (
        "bordcomputer",
        "drive_score",
        ["78", "81.5"],
        ["-3", "gut", "7,5"],
        {"verbrauch": None, "einheit": None},
    ),
    (
        "tankung",
        "waehrung",
        ["EUR", "CHF", "PLN"],
        ["chf", "EU", "EURO", "€", "C1F", ""],
        {"original_betrag_cent": 7850, "kurs_eur": "1.0345"},
    ),
    (
        "ladung",
        "waehrung",
        ["EUR", "NOK"],
        ["eur", "E"],
        {},
    ),
    (
        "tankung",
        "land",
        ["DE", "AT", "CH"],
        ["de", "DEU", "D", "", "A1"],
        {},
    ),
    (
        "tankung",
        "zeitpunkt",
        ["2030-03-01T10:15:00+01:00", "2030-03-01T09:15:00+00:00"],
        [
            "2030-03-01T10:15:00",
            "2030-03-01",
            "01.03.2030 10:15",
            "kein zeitpunkt",
            "2030-02-30T10:15:00+01:00",
        ],
        {},
    ),
    (
        "ladung",
        "start",
        ["2030-03-01T18:00:00+01:00"],
        ["2030-03-01T18:00:00", "2030-03-01", "abends"],
        {},
    ),
    (
        "ladung",
        "ende",
        [
            "2030-03-01T22:00:00+01:00",
            "2030-03-01T18:00:00+01:00",
            "2030-03-01T17:30:00+00:00",
            None,
        ],
        [
            "2030-03-01T17:59:00+01:00",
            "2030-03-01T16:30:00+00:00",
            "2030-03-01T22:00:00",
            "spaeter",
        ],
        {},
    ),
]


def _fall_id(fall) -> str:
    return f"{fall[0]}-{fall[1]}"


FALL_IDS = [_fall_id(fall) for fall in FAELLE]


@pytest.mark.parametrize(
    ("tabelle", "spalte", "gueltig", "ungueltig", "zusatz"), FAELLE, ids=FALL_IDS
)
def test_regel_beim_anlegen(db, tabelle, spalte, gueltig, ungueltig, zusatz):
    for wert in gueltig:
        eintrag(db, tabelle, **zusatz, **{spalte: wert})
    for wert in ungueltig:
        with pytest.raises(UngueltigeDaten) as fehler:
            eintrag(db, tabelle, **zusatz, **{spalte: wert})
        assert spalte in str(fehler.value)


@pytest.mark.parametrize(
    ("tabelle", "spalte", "gueltig", "ungueltig", "zusatz"), FAELLE, ids=FALL_IDS
)
def test_regel_beim_aendern(db, tabelle, spalte, gueltig, ungueltig, zusatz):
    eintrag_id = eintrag(db, tabelle, **zusatz, **{spalte: gueltig[0]})
    vorher = rufe(db, zugriff.lesen, tabelle, eintrag_id)
    for wert in ungueltig:
        with pytest.raises(UngueltigeDaten):
            rufe(db, zugriff.aendern, tabelle, eintrag_id, {spalte: wert}, kontext())
    assert rufe(db, zugriff.lesen, tabelle, eintrag_id) == vorher
    for wert in gueltig:
        rufe(db, zugriff.aendern, tabelle, eintrag_id, {spalte: wert}, kontext())
        assert rufe(db, zugriff.lesen, tabelle, eintrag_id)[spalte] == wert


def test_fehlermeldung_nennt_spalte_ohne_wert(db):
    with pytest.raises(UngueltigeDaten) as fehler:
        eintrag(db, "tankung", tags=["GEHEIM-TAG-4711", "GEHEIM-TAG-4711"])
    assert "tags" in str(fehler.value)
    assert "GEHEIM" not in str(fehler.value)
    with pytest.raises(UngueltigeDaten) as fehler:
        eintrag(db, "tankung", kommentar="Notiz-0815", land="ZZZ-AUFFAELLIG")
    assert "land" in str(fehler.value)
    assert "AUFFAELLIG" not in str(fehler.value)
    assert "Notiz-0815" not in str(fehler.value)


# ------------------------------------------------- Positionen und Gesamtbetrag
def test_betrag_aendern_muss_zu_positionen_passen(db):
    posten = eintrag(
        db,
        "kostenposten",
        betrag_cent=7000,
        positionen=[{"bezeichnung": "Komplett", "betrag_cent": 7000}],
    )
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.aendern,
            "kostenposten",
            posten,
            {"betrag_cent": 8000},
            kontext(),
        )
    rufe(
        db,
        zugriff.aendern,
        "kostenposten",
        posten,
        {
            "betrag_cent": 8000,
            "positionen": [
                {"bezeichnung": "Teil", "betrag_cent": 7000},
                {"bezeichnung": "Arbeit", "betrag_cent": 1000},
            ],
        },
        kontext(),
    )
    assert rufe(db, zugriff.lesen, "kostenposten", posten)["betrag_cent"] == 8000


def test_ladungsende_aendern_prueft_gegen_gespeicherten_start(db):
    ladung = eintrag(db, "ladung", start="2030-03-01T18:00:00+01:00")
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.aendern,
            "ladung",
            ladung,
            {"ende": "2030-03-01T17:00:00+01:00"},
            kontext(),
        )


# --------------------------------------------- Tankungen und Ladungen je Antrieb
@pytest.mark.parametrize(
    "art",
    [
        {},
        {"antrieb": "verbrenner", "kraftstoffart": "diesel"},
        {"antrieb": "hev", "kraftstoffart": "benzin"},
        PHEV,
        {"antrieb": "verbrenner", "kraftstoffart": "lpg"},
    ],
)
def test_tankung_bei_verbrennungskraftstoff(db, art):
    eintrag(db, "tankung", _fahrzeug=art)


def test_keine_tankung_bei_elektro(db):
    with pytest.raises(UngueltigeDaten):
        eintrag(db, "tankung", _fahrzeug=ELEKTRO)


@pytest.mark.parametrize("art", [ELEKTRO, PHEV])
def test_ladung_bei_elektro_und_phev(db, art):
    eintrag(db, "ladung", _fahrzeug=art)


@pytest.mark.parametrize(
    "art",
    [
        {},
        {"antrieb": "hev", "kraftstoffart": "benzin"},
        {"antrieb": "verbrenner", "kraftstoffart": "diesel"},
    ],
)
def test_keine_ladung_ohne_stecker(db, art):
    with pytest.raises(UngueltigeDaten):
        eintrag(db, "ladung", _fahrzeug=art)


def test_tankung_nicht_auf_elektrofahrzeug_umhaengen(db):
    tankung = eintrag(db, "tankung")
    elektro = fahrzeug(db, **ELEKTRO)
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.aendern,
            "tankung",
            tankung,
            {"fahrzeug_id": elektro},
            kontext(),
        )


def test_ladung_nicht_auf_verbrenner_umhaengen(db):
    ladung = eintrag(db, "ladung")
    verbrenner = fahrzeug(db)
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.aendern,
            "ladung",
            ladung,
            {"fahrzeug_id": verbrenner},
            kontext(),
        )


@pytest.mark.parametrize("tabelle", ["tankung", "ladung"])
def test_unbekanntes_fahrzeug_abgelehnt(db, tabelle):
    unbekannt = "00000000-0000-4000-8000-0000000000ff"
    with pytest.raises(UngueltigeDaten):
        eintrag(db, tabelle, unbekannt)
    assert rufe(db, zugriff.auflisten, tabelle, mit_geloeschten=True) == []


def test_phev_mit_tankung_und_ladung(db):
    fz = fahrzeug(db, **PHEV)
    eintrag(db, "tankung", fz)
    eintrag(db, "ladung", fz)


# --------------------------------------------------------------- Eco Coach
def _eco(db, fz, datum="2030-03-01", **abweichungen):
    return eintrag(
        db,
        "bordcomputer",
        fz,
        art="eco_coach",
        datum=datum,
        km=None,
        verbrauch="5.8",
        einheit="l_100km",
        drive_score="77",
        **abweichungen,
    )


@pytest.mark.parametrize("datum", ["2030-03-02", "2030-03-31", "2030-02-28"])
def test_eco_coach_nur_monatserster(db, datum):
    with pytest.raises(UngueltigeDaten):
        _eco(db, fahrzeug(db), datum=datum)


def test_eco_coach_ein_wert_je_monat(db):
    fz = fahrzeug(db)
    anderes = fahrzeug(db)
    erster = _eco(db, fz)
    with pytest.raises(UngueltigeDaten):
        _eco(db, fz)
    _eco(db, fz, datum="2030-04-01")
    _eco(db, anderes)
    rufe(db, papierkorb.loeschen, "bordcomputer", erster, kontext())
    _eco(db, fz)


def test_eco_coach_aendern_auf_belegten_monat(db):
    fz = fahrzeug(db)
    _eco(db, fz)
    april = _eco(db, fz, datum="2030-04-01")
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.aendern,
            "bordcomputer",
            april,
            {"datum": "2030-03-01"},
            kontext(),
        )
    rufe(db, zugriff.aendern, "bordcomputer", april, {"drive_score": "90"}, kontext())


def test_ablesungen_ohne_monatsregel(db):
    fz = fahrzeug(db)
    eintrag(db, "bordcomputer", fz, datum="2030-03-05")
    eintrag(db, "bordcomputer", fz, datum="2030-03-05", km=1600)
