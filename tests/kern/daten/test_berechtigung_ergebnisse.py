"""AP3 Teil A: Filter für Rechenergebnisse auf echten Ergebnissen des Rechenkerns (AP2).

Sollwerte aus `arbeitspakete/AP03.md`, Abschnitt „Filter für Rechenergebnisse“.
Die Fahrzeugdaten sind erfunden (Bausteine der Tests von AP2).
"""

from __future__ import annotations

import copy
import dataclasses
import logging
import time
from datetime import timedelta

import pytest

from custom_components.car_cost_pilot.kern.daten import berechtigung as B
from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz
from custom_components.car_cost_pilot.kern.rechnen import typen

from ..rechnen.bausteine import d, daten, kauf, posten, tankung
from ..rechnen.test_ansichten import fall_jahre, fall_verlauf, haushalt_daten
from ..rechnen.test_architektur import _alle_codes_ausloesen
from ..rechnen.test_kosten import fall_k
from .hilfen_berechtigung import (
    ERFASSER_ID,
    FREMD_ID,
    HINWEISE_ERFASSEN_ODER_FINANZDETAILS,
    HINWEISE_NUR_FINANZDETAILS,
    PROFIL_NAMEN,
    PROFILE,
    alle_hinweis_codes,
    alle_schluessel,
    als_listen,
    datensatz,
    profil,
)

KOSTENFELDER_JAHR = frozenset(
    {
        "kategorien",
        "wertverlust_cent",
        "unterhalt_cent",
        "unterhalt_ohne_wertverlust_cent",
        "energie_cent",
        "gesamt_cent",
        "gesamt_ohne_wertverlust_cent",
        "je_km",
        "je_monat",
    }
)
BLEIBT_JAHR = frozenset(
    {"jahr", "von", "bis", "tage", "km", "liter_ml", "real_l_100km"}
)

# Tabelle „Filter für Rechenergebnisse“: ohne Recht, nur Erfassen, mit Finanzdetails
VOLL = "vollstaendig"
ART_SOLL = {
    "kennzahlen": (None, "ohne_kosten", VOLL),
    "vergleich": (None, "je_eintrag_ohne_kosten", VOLL),
    "tankungsliste": (None, VOLL, VOLL),
    "verlauf": (None, None, VOLL),
    "kalenderjahre": (None, "ohne_kostenfelder", VOLL),
    "haushalt": (None, None, VOLL),
}


def _spalte(name: str) -> int:
    rechte = profil(name).rechte
    if rechte.finanzdetails:
        return 2
    if rechte.erfassen:
        return 1
    return 0


# ------------------------------------------------------------- Testdaten
HEUTE = d("2031-03-31")


def fall_hinweise():
    """Kauf ohne Restwert, Teilbetankung vor der Referenz, sinkender km-Stand,
    positive Einnahme: Hinweise aus beiden Gruppen."""
    return daten(
        [kauf(beginn="2030-01-01", km_beginn=10_000)],
        [
            tankung("2030-02-01", 11_000, 20_000, 3_500, voll=False),
            tankung("2030-02-05", 11_200, 40_000, 7_000),
            tankung("2030-03-01", 11_100, 30_000, 5_200),
        ],
        [posten("2030-05-01", "einnahme", 100)],
    )


def _kennzahlen_hinweise() -> dict:
    ergebnis = dataclasses.asdict(kz.kennzahlen(fall_hinweise(), HEUTE))
    codes = set(alle_hinweis_codes(ergebnis))
    # Voraussetzung: beide Gruppen sind vertreten.
    assert codes & HINWEISE_NUR_FINANZDETAILS
    assert codes & HINWEISE_ERFASSEN_ODER_FINANZDETAILS
    return ergebnis


def _eingaben() -> dict:
    heute_j = d("2032-03-01")
    return {
        "kennzahlen": _kennzahlen_hinweise(),
        "vergleich": [
            _kennzahlen_hinweise(),
            dataclasses.asdict(kz.kennzahlen(fall_k(), d("2030-03-31"))),
            dataclasses.asdict(kz.kennzahlen(fall_jahre(), heute_j)),
        ],
        "tankungsliste": [
            dataclasses.asdict(z) for z in kz.tankungsliste(fall_jahre(), heute_j)
        ],
        "verlauf": [
            dataclasses.asdict(p)
            for p in kz.verlauf(fall_verlauf(mindest_km=0), d("2030-04-10"))
        ],
        "kalenderjahre": [
            dataclasses.asdict(j) for j in kz.kalenderjahre(fall_jahre(), heute_j)
        ],
        "haushalt": dataclasses.asdict(
            kz.haushalt(haushalt_daten(), d("2031-01-01"), mit_vergangenen=True)
        ),
    }


@pytest.fixture(scope="module")
def eingaben() -> dict:
    werte = _eingaben()
    for art, wert in werte.items():
        assert wert, art  # Voraussetzung: keine leeren Ergebnisse
    return werte


def _ohne_kosten(kennzahlen: dict) -> dict:
    soll = {k: v for k, v in kennzahlen.items() if k != "kosten"}
    soll["hinweise"] = [
        h
        for h in kennzahlen["hinweise"]
        if h["code"] in HINWEISE_ERFASSEN_ODER_FINANZDETAILS
    ]
    return soll


def _soll(art: str, name: str, eingabe):
    regel = ART_SOLL[art][_spalte(name)]
    if regel is None:
        return None
    if regel == VOLL:
        return eingabe
    if regel == "ohne_kosten":
        return _ohne_kosten(eingabe)
    if regel == "je_eintrag_ohne_kosten":
        return [_ohne_kosten(k) for k in eingabe]
    assert regel == "ohne_kostenfelder"
    return [{k: v for k, v in j.items() if k not in KOSTENFELDER_JAHR} for j in eingabe]


MATRIX = [(art, name) for art in sorted(ART_SOLL) for name in PROFIL_NAMEN]


@pytest.mark.parametrize(("art", "name"), MATRIX)
def test_ergebnisfilter_je_art_und_profil(eingaben, art, name):
    eingabe = copy.deepcopy(eingaben[art])
    vorher = copy.deepcopy(eingabe)
    ergebnis = B.ergebnis_filtern(art, eingabe, profil(name).rechte)
    soll = _soll(art, name, vorher)
    if soll is None:
        assert ergebnis is None
    else:
        assert als_listen(ergebnis) == als_listen(soll)
        assert ergebnis is not eingabe
    assert eingabe == vorher


@pytest.mark.parametrize(("art", "name"), MATRIX)
def test_entfernte_schluessel_nirgends_im_ergebnis(eingaben, art, name):
    eingabe = eingaben[art]
    ergebnis = B.ergebnis_filtern(art, copy.deepcopy(eingabe), profil(name).rechte)
    if ergebnis is None:
        return
    rechte = profil(name).rechte
    codes = set(alle_hinweis_codes(ergebnis))
    if rechte.finanzdetails:
        assert alle_schluessel(ergebnis) == alle_schluessel(eingabe)
        assert codes == set(alle_hinweis_codes(eingabe))
        return
    assert "kosten" not in alle_schluessel(ergebnis)
    assert KOSTENFELDER_JAHR.isdisjoint(alle_schluessel(ergebnis))
    assert codes.isdisjoint(HINWEISE_NUR_FINANZDETAILS)


def test_kalenderjahre_nur_erfassen_genau_die_mengenfelder(eingaben):
    ergebnis = B.ergebnis_filtern(
        "kalenderjahre",
        copy.deepcopy(eingaben["kalenderjahre"]),
        profil("nur_erfassen").rechte,
    )
    assert len(ergebnis) == len(eingaben["kalenderjahre"])
    for jahr, original in zip(ergebnis, eingaben["kalenderjahre"], strict=True):
        assert set(jahr) == BLEIBT_JAHR
        for feld in BLEIBT_JAHR:
            assert jahr[feld] == original[feld]


def test_kennzahlen_nur_erfassen_behaelt_zeit_km_verbrauch(eingaben):
    eingabe = eingaben["kennzahlen"]
    ergebnis = B.ergebnis_filtern(
        "kennzahlen", copy.deepcopy(eingabe), profil("nur_erfassen").rechte
    )
    assert set(ergebnis) == set(eingabe) - {"kosten"}
    for feld in ("fahrzeug_id", "besitz_id", "stichtag", "zeit", "km", "verbrauch"):
        assert als_listen(ergebnis[feld]) == als_listen(eingabe[feld])


# ---------------------------------------------------------------- Hinweise
def test_hinweis_zuordnung_deckt_genau_die_codes_ab():
    assert HINWEISE_NUR_FINANZDETAILS.isdisjoint(HINWEISE_ERFASSEN_ODER_FINANZDETAILS)
    assert HINWEISE_NUR_FINANZDETAILS | HINWEISE_ERFASSEN_ODER_FINANZDETAILS == set(
        typen.HINWEIS_CODES
    )


def _hinweis_kennzahlen(code: str, bezug_id: str | None = None) -> dict:
    """Kennzahlen eines echten Falls mit genau einem zusätzlichen Hinweis."""
    k = copy.deepcopy(_basis_kennzahlen())
    k["hinweise"] = [{"code": code, "bezug_id": bezug_id}]
    return k


_BASIS: list[dict] = []


def _basis_kennzahlen() -> dict:
    if not _BASIS:
        _BASIS.append(dataclasses.asdict(kz.kennzahlen(fall_k(), d("2030-03-31"))))
    return _BASIS[0]


@pytest.mark.parametrize("code", sorted(typen.HINWEIS_CODES))
@pytest.mark.parametrize("name", PROFIL_NAMEN)
def test_hinweis_je_code_und_profil(name, code):
    rechte = profil(name).rechte
    ergebnis = B.ergebnis_filtern("kennzahlen", _hinweis_kennzahlen(code), rechte)
    if not rechte.zugriff:
        assert ergebnis is None
        return
    sichtbar = rechte.finanzdetails or code in HINWEISE_ERFASSEN_ODER_FINANZDETAILS
    assert [h["code"] for h in ergebnis["hinweise"]] == ([code] if sichtbar else [])


@pytest.mark.parametrize("name", PROFIL_NAMEN)
def test_ausgeloeste_hinweise_je_profil(name):
    """Jeder Code aus einem Fall, der ihn wirklich auslöst (Bausteine aus AP2)."""
    rechte = profil(name).rechte
    heute, faelle = _alle_codes_ausloesen()
    assert set(faelle) == set(typen.HINWEIS_CODES)
    for code, fall in faelle.items():
        eingabe = dataclasses.asdict(kz.kennzahlen(fall, heute))
        assert code in alle_hinweis_codes(eingabe)
        ergebnis = B.ergebnis_filtern("kennzahlen", eingabe, rechte)
        if not rechte.zugriff:
            assert ergebnis is None
            continue
        codes = alle_hinweis_codes(ergebnis)
        if rechte.finanzdetails or code in HINWEISE_ERFASSEN_ODER_FINANZDETAILS:
            assert code in codes, code
        else:
            assert code not in codes, code


UNBEKANNTE_CODES = ["neu_in_7b", "", "RESTWERT_FEHLT", "restwert_fehlt "]


@pytest.mark.parametrize("unbekannt", UNBEKANNTE_CODES)
@pytest.mark.parametrize("name", PROFIL_NAMEN)
def test_unbekannter_hinweis_code_entfernt(name, unbekannt):
    rechte = profil(name).rechte
    k = copy.deepcopy(_basis_kennzahlen())
    k["hinweise"] = [
        {"code": "km_nicht_monoton", "bezug_id": "tk-1"},
        {"code": unbekannt, "bezug_id": None},
        {"code": "restwert_fehlt", "bezug_id": None},
    ]
    vorher = copy.deepcopy(k)
    ergebnis = B.ergebnis_filtern("kennzahlen", k, rechte)
    assert k == vorher
    if not rechte.zugriff:
        assert ergebnis is None
        return
    soll = ["km_nicht_monoton"]
    if rechte.finanzdetails:
        soll.append("restwert_fehlt")
    assert [h["code"] for h in ergebnis["hinweise"]] == soll
    assert ergebnis["hinweise"][0] == {"code": "km_nicht_monoton", "bezug_id": "tk-1"}


@pytest.mark.parametrize("name", PROFIL_NAMEN)
def test_unbekannter_code_in_vergleich_und_haushalt_entfernt(eingaben, name):
    rechte = profil(name).rechte
    vergleich = copy.deepcopy(eingaben["vergleich"])
    vergleich[1]["hinweise"].append({"code": "neu_in_7b", "bezug_id": None})
    haushalt = copy.deepcopy(eingaben["haushalt"])
    haushalt["fahrzeuge"][0]["kennzahlen"]["hinweise"].append(
        {"code": "neu_in_7b", "bezug_id": None}
    )
    vorher_v = copy.deepcopy(vergleich)
    vorher_h = copy.deepcopy(haushalt)
    ergebnis_v = B.ergebnis_filtern("vergleich", vergleich, rechte)
    ergebnis_h = B.ergebnis_filtern("haushalt", haushalt, rechte)
    assert vergleich == vorher_v
    assert haushalt == vorher_h
    for ergebnis in (ergebnis_v, ergebnis_h):
        if ergebnis is not None:
            assert "neu_in_7b" not in alle_hinweis_codes(ergebnis)
    if rechte.finanzdetails:
        # Bekannte Hinweise bleiben vollständig.
        assert als_listen(ergebnis_v) == als_listen(eingaben["vergleich"])
        assert als_listen(ergebnis_h) == als_listen(eingaben["haushalt"])


# --------------------------------------------------------- Unbekannte Art
UNBEKANNTE_ARTEN = [
    "",
    "Kennzahlen",
    "kennzahl",
    "kosten",
    "protokoll",
    "kennzahlen ",
    None,
]


@pytest.mark.parametrize("art", UNBEKANNTE_ARTEN)
@pytest.mark.parametrize("name", PROFIL_NAMEN)
def test_unbekannte_art_ergibt_none(eingaben, name, art):
    eingabe = copy.deepcopy(eingaben["kennzahlen"])
    assert B.ergebnis_filtern(art, eingabe, profil(name).rechte) is None


# ------------------------------------------------------------------ Kein Log
def test_ergebnisfilter_schreibt_kein_log(eingaben, caplog):
    caplog.set_level(logging.DEBUG)
    for p in PROFILE:
        for art in ART_SOLL:
            B.ergebnis_filtern(art, copy.deepcopy(eingaben[art]), p.rechte)
        B.ergebnis_filtern("unbekannt", copy.deepcopy(eingaben["kennzahlen"]), p.rechte)
    assert caplog.records == []


# ---------------------------------------------------------------------- Last
def _verlauf_120() -> list[dict]:
    punkte = kz.verlauf(fall_verlauf(mindest_km=0), d("2030-04-10"))
    vorlage = punkte[-1]
    return [
        dataclasses.asdict(
            dataclasses.replace(
                vorlage,
                datum=vorlage.datum + timedelta(days=30 * i),
                gefahren=vorlage.gefahren + 1_000 * i,
                gesamt_cent=vorlage.gesamt_cent + 50_000 * i,
            )
        )
        for i in range(120)
    ]


def test_last_listenfilter_und_verlauf_unter_einer_halben_sekunde():
    kostenposten = [
        datensatz(
            "kostenposten",
            id=f"kp-{i:05d}",
            erstellt_von=ERFASSER_ID if i % 2 else FREMD_ID,
        )
        for i in range(5_000)
    ]
    verlauf = _verlauf_120()
    erfasser = profil("nur_erfassen")
    finanzen = profil("nur_finanzdetails").rechte
    start = time.perf_counter()
    gefiltert = B.liste_filtern(
        erfasser.benutzer, erfasser.rechte, "kostenposten", kostenposten
    )
    punkte = B.ergebnis_filtern("verlauf", verlauf, finanzen)
    dauer = time.perf_counter() - start
    assert len(gefiltert) == 2_500
    assert len(punkte) == 120
    assert dauer < 0.5, f"{dauer:.3f} s"
