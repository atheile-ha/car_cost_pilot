"""Fehler 004 (AP2-Abnahme): Wertverlust und Restwert bei Leasing und Miete.

Fehlerbeschreibung: Bei Leasing und Miete gibt es keinen Wertverlust und keinen
Restwert; diese Werte sind dort nicht zu befüllen.

Sollverhalten (`02-rechenregeln.md` R4, `arbeitspakete/AP02.md` „Wertverlust“):
R4 gilt nur für die Besitzart `kauf`. Bei anderen Besitzarten sind `restwert_cent`,
`wertverlust_cent` und `schaetzung` `None` (nicht befüllt), der Wertverlust zählt 0,
und es entstehen keine Hinweise aus R4. Das gilt auch dann, wenn zum Fahrzeug
Restwerte oder am Besitz Kauf- bzw. Verkaufspreise vorliegen (z. B. aus einem Import);
das Ablehnen beim Erfassen folgt in AP5 (`07-umsetzungsplan.md` §9.1).
Alle Werte sind erfunden.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz
from tests.kern.rechnen.bausteine import (
    UTC,
    besitz,
    codes,
    d,
    daten,
    fahrzeug,
    kauf,
    posten,
    restwert,
    tankung,
)

R4_HINWEISE = {
    "restwert_fehlt",
    "restwert_veraltet",
    "restwert_ignoriert",
    "restwert_doppelt",
    "verkaufspreis_fehlt",
}

ARTEN = [
    pytest.param("leasing_miete", None, id="leasing_miete"),
    pytest.param("leasing_miete", "staffel", id="leasing_staffel"),
    pytest.param("dienstwagen", None, id="dienstwagen"),
]


def _restwerte():
    """Restwerte vor, am, nach dem Beginn und doppelt an einem Tag."""
    return (
        restwert("2029-12-01", 2_000_000),
        restwert("2030-01-01", 1_990_000),
        restwert("2030-07-01", 1_800_000),
        restwert(
            "2030-07-01", 1_750_000, erstellt_am=datetime(2030, 7, 2, 8, 0, tzinfo=UTC)
        ),
        restwert("2031-01-01", 2_100_000),
    )


def _belege():
    tk = (
        tankung("2030-02-01", 11_000, 40_000, 7_000),
        tankung("2030-06-01", 15_000, 45_000, 8_000),
        tankung("2030-11-01", 20_000, 42_000, 7_500),
    )
    kp = (
        posten("2030-01-01", "leasing_miete", 29_900),
        posten("2030-03-15", "wartung", 12_345),
        posten(
            "2030-01-01", "versicherung", 36_500, von="2030-01-01", bis="2030-12-31"
        ),
    )
    return tk, kp


def _kosten_ohne_wertverlust(k):
    kosten = k.kosten
    w = kosten.wertverlust
    assert w.restwert_cent is None
    assert w.wertverlust_cent is None
    assert kosten.unterhalt_cent == kosten.unterhalt_ohne_wertverlust_cent
    assert kosten.gesamt_cent == kosten.gesamt_ohne_wertverlust_cent
    for block in ("je_tag", "je_monat", "je_jahr", "je_km"):
        saetze = getattr(kosten, block)
        assert saetze["gesamt"] == saetze["gesamt_ohne_wertverlust"]
        assert saetze["unterhalt"] == saetze["unterhalt_ohne_wertverlust"]
    assert not codes(k.hinweise) & R4_HINWEISE
    assert w.schaetzung is None


@pytest.mark.parametrize(("art", "km_modell"), ARTEN)
def test_fehler_004_ohne_restwerte_nicht_befuellt(art, km_modell):
    b = besitz(art=art, km_modell=km_modell)
    tk, kp = _belege()
    k = kz.kennzahlen(daten([b], tk, kp), d("2031-01-15"))
    _kosten_ohne_wertverlust(k)


@pytest.mark.parametrize(("art", "km_modell"), ARTEN)
def test_fehler_004_restwerte_und_preise_werden_nicht_verwendet(art, km_modell):
    b = besitz(
        art=art,
        km_modell=km_modell,
        kaufpreis_cent=2_500_000,
        verkaufspreis_cent=1_500_000,
    )
    tk, kp = _belege()
    k = kz.kennzahlen(daten([b], tk, kp, _restwerte()), d("2031-01-15"))
    assert k.kosten.unterhalt_cent == 29_900 + 12_345 + 36_500
    _kosten_ohne_wertverlust(k)


@pytest.mark.parametrize(("art", "km_modell"), ARTEN)
def test_fehler_004_beendeter_besitz_mit_verkaufspreis(art, km_modell):
    b = besitz(
        art=art,
        km_modell=km_modell,
        ende="2030-12-31",
        kaufpreis_cent=2_500_000,
        verkaufspreis_cent=1_500_000,
    )
    tk, kp = _belege()
    k = kz.kennzahlen(daten([b], tk, kp, _restwerte()), d("2031-06-30"))
    assert k.beendet is True
    _kosten_ohne_wertverlust(k)


@pytest.mark.parametrize(("art", "km_modell"), ARTEN)
def test_fehler_004_beendeter_besitz_ohne_verkaufspreis(art, km_modell):
    b = besitz(art=art, km_modell=km_modell, ende="2030-12-31")
    tk, kp = _belege()
    k = kz.kennzahlen(daten([b], tk, kp, _restwerte()), d("2031-06-30"))
    _kosten_ohne_wertverlust(k)


@pytest.mark.parametrize(("art", "km_modell"), ARTEN)
def test_fehler_004_frueherer_stichtag(art, km_modell):
    b = besitz(art=art, km_modell=km_modell, kaufpreis_cent=2_500_000)
    tk, kp = _belege()
    k = kz.kennzahlen(
        daten([b], tk, kp, _restwerte()), d("2031-01-15"), d("2030-08-31")
    )
    _kosten_ohne_wertverlust(k)


@pytest.mark.parametrize(("art", "km_modell"), ARTEN)
def test_fehler_004_verlauf_ohne_wertverlust(art, km_modell):
    b = besitz(art=art, km_modell=km_modell, kaufpreis_cent=2_500_000)
    tk, kp = _belege()
    fz = fahrzeug(mindest_km_verlauf=0)
    punkte = kz.verlauf(daten([b], tk, kp, _restwerte(), fz=fz), d("2031-01-15"))
    assert punkte
    for p in punkte:
        assert p.gesamt_cent == p.gesamt_ohne_wertverlust_cent
        assert p.je_km == p.je_km_ohne_wertverlust


@pytest.mark.parametrize(("art", "km_modell"), ARTEN)
def test_fehler_004_kalenderjahre_ohne_wertverlust(art, km_modell):
    b = besitz(art=art, km_modell=km_modell, kaufpreis_cent=2_500_000)
    tk, kp = _belege()
    jahre = kz.kalenderjahre(daten([b], tk, kp, _restwerte()), d("2031-01-15"))
    assert [j.jahr for j in jahre] == [2030, 2031]
    for j in jahre:
        assert j.wertverlust_cent is None
        assert j.unterhalt_cent == j.unterhalt_ohne_wertverlust_cent
        assert j.gesamt_cent == j.gesamt_ohne_wertverlust_cent


def test_fehler_004_leasing_nach_kauf_desselben_fahrzeugs():
    """Erst Kauf (mit Restwerten), danach Leasing: Der Kauf behält seinen Wertverlust,
    der spätere Leasing-Besitz hat keinen."""
    erst = kauf(
        beginn="2030-01-01",
        kaufpreis_cent=3_000_000,
        ende="2030-12-31",
        verkaufspreis_cent=2_400_000,
    )
    dann = besitz(beginn="2031-01-01", km_beginn=20_000, art="leasing_miete")
    rw = (restwert("2030-07-01", 2_700_000), restwert("2031-07-01", 2_000_000))
    tk = (tankung("2031-03-01", 21_000, 40_000, 7_000),)
    kp = (posten("2031-02-01", "wartung", 5_000),)
    daten_ = daten([erst, dann], tk, kp, rw)

    k_kauf = kz.kennzahlen(daten_, d("2031-12-31"), d("2030-12-31"))
    w = k_kauf.kosten.wertverlust
    assert (w.restwert_cent, w.wertverlust_cent, w.schaetzung) == (
        2_400_000,
        600_000,
        False,
    )

    k_leasing = kz.kennzahlen(daten_, d("2031-12-31"))
    assert k_leasing.besitz_id == dann.id
    assert k_leasing.kosten.unterhalt_cent == 5_000
    _kosten_ohne_wertverlust(k_leasing)
