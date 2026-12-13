"""AP2 `zeit.py` (R1): Besitztage inklusiv, Monats- und Jahreslänge, Besitzmonate."""

from __future__ import annotations

from fractions import Fraction

import pytest

from custom_components.car_cost_pilot.kern.rechnen import zeit
from custom_components.car_cost_pilot.kern.rechnen.typen import UngueltigeEingabe

from .bausteine import d


def test_tage_je_jahr_und_monat():
    assert Fraction(36525, 100) == zeit.TAGE_JE_JAHR
    assert zeit.TAGE_JE_MONAT == Fraction(36525, 1200)
    assert zeit.TAGE_JE_MONAT == Fraction("30.4375")
    assert isinstance(zeit.TAGE_JE_JAHR, Fraction)
    assert isinstance(zeit.TAGE_JE_MONAT, Fraction)


@pytest.mark.parametrize(
    ("beginn", "stichtag", "tage"),
    [
        ("2030-03-01", "2030-03-31", 31),  # Beispiel AP2
        ("2030-03-01", "2030-03-01", 1),
        ("2030-01-01", "2030-12-31", 365),
        ("2032-01-01", "2032-12-31", 366),  # Schaltjahr
        ("2032-02-01", "2032-03-01", 30),
        ("2031-02-01", "2031-03-01", 29),
        ("2030-01-01", "2031-01-08", 373),  # Nutzungstage Referenzfall R9
        ("2030-12-31", "2031-01-01", 2),
    ],
)
def test_besitztage_inklusiv(beginn, stichtag, tage):
    assert zeit.besitztage(d(beginn), d(stichtag)) == tage


def test_besitztage_stichtag_vor_beginn():
    with pytest.raises(UngueltigeEingabe):
        zeit.besitztage(d("2030-03-02"), d("2030-03-01"))


@pytest.mark.parametrize(
    ("beginn", "stichtag", "erwartet"),
    [
        ("2030-03-01", "2030-03-31", (1, 0)),  # Beispiel AP2
        ("2030-03-01", "2030-03-01", (0, 1)),
        ("2030-03-01", "2030-03-30", (0, 30)),
        ("2030-03-01", "2030-04-01", (1, 1)),
        ("2030-01-15", "2030-03-20", (2, 6)),
        ("2030-01-15", "2030-03-14", (2, 0)),
        ("2030-01-15", "2030-03-13", (1, 27)),
        ("2030-01-01", "2030-12-31", (12, 0)),
        ("2030-01-01", "2031-01-08", (12, 8)),
        ("2030-01-31", "2030-02-27", (1, 0)),  # 31.01. + 1 Monat = 28.02.
        ("2030-01-31", "2030-02-26", (0, 27)),
        ("2032-01-31", "2032-02-28", (1, 0)),  # Schaltjahr: 29.02.
        ("2032-02-29", "2033-02-27", (12, 0)),  # 29.02. + 12 Monate = 28.02.
        ("2030-03-01", "2032-03-31", (25, 0)),  # über zwei Jahreswechsel
        ("2030-03-01", "2032-04-15", (25, 15)),
    ],
)
def test_besitzmonate(beginn, stichtag, erwartet):
    assert zeit.besitzmonate(d(beginn), d(stichtag)) == erwartet


@pytest.mark.parametrize(
    ("datum", "monate", "erwartet"),
    [
        ("2030-01-31", 1, "2030-02-28"),  # Beispiel AP2
        ("2032-01-31", 1, "2032-02-29"),
        ("2030-01-31", 2, "2030-03-31"),
        ("2030-03-31", 1, "2030-04-30"),
        ("2030-03-31", -1, "2030-02-28"),
        ("2030-01-15", 12, "2031-01-15"),
        ("2030-12-31", 2, "2031-02-28"),
        ("2030-05-10", 0, "2030-05-10"),
        ("2031-03-31", -13, "2030-02-28"),
        ("2031-01-01", -12, "2030-01-01"),
        ("2030-11-30", 3, "2031-02-28"),
        ("2030-10-15", 3, "2031-01-15"),
        ("2030-02-15", -2, "2029-12-15"),
    ],
)
def test_monate_addieren_klemmt_auf_monatsletzten(datum, monate, erwartet):
    assert zeit.monate_addieren(d(datum), monate) == d(erwartet)
