"""AP2 Grenzfälle an Stichtag, Jahreswechsel und Wertgrenzen. Alle Werte erfunden."""

from __future__ import annotations

from decimal import Decimal

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz
from custom_components.car_cost_pilot.kern.rechnen import zahlen, zeit
from custom_components.car_cost_pilot.kern.rechnen.typen import UngueltigeEingabe

from .bausteine import (
    besitz,
    codes,
    d,
    daten,
    fahrzeug,
    kauf,
    meldung_als_satz,
    posten,
    restwert,
    tankung,
)


# ------------------------------------------------------------------ Meldungen
@pytest.mark.parametrize(
    "aufruf",
    [
        lambda: zeit.besitztage(d("2030-03-02"), d("2030-03-01")),
        lambda: zahlen.eur_cent(100, Decimal("0")),
        lambda: kz.kennzahlen(daten([besitz()]), d("2030-03-01"), d("2030-03-02")),
        lambda: kz.kennzahlen(daten([besitz()]), d("2030-03-01"), d("2029-12-31")),
        lambda: kz.kennzahlen(daten([]), d("2030-03-01")),
    ],
    ids=["besitztage", "kurs", "stichtag_zukunft", "vor_erstem_beginn", "ohne_besitz"],
)
def test_meldungen_deutsche_saetze(aufruf):
    with pytest.raises(UngueltigeEingabe) as fehler:
        aufruf()
    meldung_als_satz(str(fehler.value))


# ------------------------------------------------------- Beleg am Stichtag (R5)
def _volltankung_am_stichtag():
    return daten(
        [besitz(km_beginn=9_900)],
        [
            tankung("2030-01-05", 10_000, 40_000, 7_000),
            tankung("2030-01-31", 10_600, 42_500, 7_500),
        ],
    )


def test_verbrauch_tankung_am_stichtag_schliesst_segment():
    k = kz.kennzahlen(_volltankung_am_stichtag(), d("2030-01-31"))
    (segment,) = k.verbrauch.segmente
    assert (segment.km, segment.menge_ml) == (600, 42_500)
    assert k.verbrauch.real_l_100km == Decimal("7.083333")


def test_tankungsliste_enthaelt_tankung_am_stichtag():
    zeilen = kz.tankungsliste(_volltankung_am_stichtag(), d("2030-01-31"))
    assert [z.nummer for z in zeilen] == [1, 2]
    assert zeilen[1].gefahren == 600
    assert zeilen[1].l_100km == Decimal("7.083333")


def test_segment_mit_einem_km_gueltig():
    """Nur km ≤ 0 ist ungültig: 0,1 L auf 1 km = 10 L/100 km."""
    fall = daten(
        [besitz(km_beginn=9_900)],
        [
            tankung("2030-01-05", 10_000, 40_000, 7_000),
            tankung("2030-01-06", 10_001, 100, 20),
        ],
    )
    k = kz.kennzahlen(fall, d("2030-01-31"))
    (segment,) = k.verbrauch.segmente
    assert segment.km == 1
    assert segment.l_100km == Decimal("10.000000")
    assert "segment_km_ungueltig" not in codes(k.hinweise)


# --------------------------------------------------------- Verlauf (G2)
def test_verlauf_ueber_jahreswechsel_jeder_monatsletzte():
    fall = daten([besitz(beginn="2030-11-15")], fz=fahrzeug(mindest_km_verlauf=0))
    punkte = kz.verlauf(fall, d("2031-02-10"))
    assert [p.datum for p in punkte] == [
        d("2030-11-30"),
        d("2030-12-31"),
        d("2031-01-31"),
        d("2031-02-10"),
    ]


# -------------------------------------------------------- Kalenderjahre (G2)
def test_kalenderjahr_beginn_am_jahresletzten():
    """Beginn und Posten am 31.12.2030: der Posten gehört ins Jahr 2030."""
    fall = daten(
        [besitz(beginn="2030-12-31")], (), [posten("2030-12-31", "wartung", 10_000)]
    )
    jahre = kz.kalenderjahre(fall, d("2031-06-30"))
    assert [(j.jahr, j.tage) for j in jahre] == [(2030, 1), (2031, 181)]
    assert jahre[0].kategorien["wartung"].gezahlt_cent == 10_000
    assert jahre[1].kategorien["wartung"].gezahlt_cent == 0


def test_kalenderjahr_tankungen_am_ersten_und_letzten_tag():
    """Segmente enden am 31.12.2030, 01.01.2031 und 31.12.2031.

    2030: 30 L auf 500 km = 6 L/100 km; Liter 40 + 30.
    2031: (35 + 32) L auf (500 + 400) km = 7,444444 L/100 km; Liter 35 + 32.
    """
    fall = daten(
        [besitz(beginn="2030-06-01", km_beginn=10_000)],
        [
            tankung("2030-06-10", 10_100, 40_000, 7_000),
            tankung("2030-12-31", 10_600, 30_000, 5_000),
            tankung("2031-01-01", 11_100, 35_000, 6_000),
            tankung("2031-12-31", 11_500, 32_000, 5_500),
        ],
    )
    jahre = kz.kalenderjahre(fall, d("2032-03-01"))
    assert [j.liter_ml for j in jahre] == [70_000, 67_000, 0]
    assert [j.real_l_100km for j in jahre] == [
        Decimal("6.000000"),
        Decimal("7.444444"),
        None,
    ]


# -------------------------------------------------------------- Haushalt
def test_haushalt_ohne_aktive_fahrzeuge_saetze_als_dezimal():
    vergangen = daten([besitz(beginn="2030-01-01", ende="2030-12-31")])
    werte = kz.haushalt([vergangen], d("2031-06-01"), mit_vergangenen=True)
    assert [e.aktiv for e in werte.fahrzeuge] == [False]
    summe = werte.summe_aktiv
    for wert in (
        *summe.je_monat.values(),
        *summe.je_jahr.values(),
        summe.fahrleistung_monat,
        summe.fahrleistung_jahr,
    ):
        assert type(wert) is Decimal
        assert wert == 0
        assert wert.as_tuple().exponent == -6


def test_haushalt_besitz_beginnt_heute_enthalten():
    neu = daten([besitz(beginn="2031-06-01")], fz=fahrzeug(id="fz-b"))
    werte = kz.haushalt([neu], d("2031-06-01"))
    assert [(e.kennzahlen.fahrzeug_id, e.aktiv) for e in werte.fahrzeuge] == [
        ("fz-b", True)
    ]


# ------------------------------------------------------------ Wertverlust (R4)
def test_restwert_am_verkaufstag_ohne_verkaufspreis_zaehlt():
    """Messpunkt am Ende ist nicht „nach dem Ende“: 30.000 € → 24.000 €."""
    fall = daten([kauf(ende="2030-12-31")], (), (), [restwert("2030-12-31", 2_400_000)])
    k = kz.kennzahlen(fall, d("2031-06-01"))
    assert k.stichtag == d("2030-12-31")
    assert k.kosten.wertverlust.restwert_cent == 2_400_000
    assert k.kosten.wertverlust.wertverlust_cent == 600_000
    assert codes(k.hinweise) == {"verkaufspreis_fehlt"}


def test_ohne_messpunkt_am_kauftag():
    k = kz.kennzahlen(daten([kauf()]), d("2030-01-01"))
    assert k.kosten.wertverlust.restwert_cent == 3_000_000
    assert k.kosten.wertverlust.wertverlust_cent == 0
    assert "restwert_fehlt" in codes(k.hinweise)


def test_fortschreibung_ab_einem_cent():
    """1 Cent × (1 / 3.000.000)^(365/365) ≈ 0,0000003 Cent → 0 Cent."""
    fall = daten([kauf()], (), (), [restwert("2031-01-01", 1)])
    k = kz.kennzahlen(fall, d("2032-01-01"))
    assert k.kosten.wertverlust.restwert_cent == 0
    assert k.kosten.wertverlust.wertverlust_cent == 3_000_000
