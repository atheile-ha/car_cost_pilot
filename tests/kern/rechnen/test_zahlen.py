"""AP2 `zahlen.py`: kaufmännische Rundung auf Cent und Sätze, Fremdwährung (G3, R3)."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from custom_components.car_cost_pilot.kern.rechnen import zahlen
from custom_components.car_cost_pilot.kern.rechnen.typen import (
    RechenFehler,
    UngueltigeEingabe,
)


@pytest.mark.parametrize(
    ("wert", "erwartet"),
    [
        (7, 7),
        (0, 0),
        (-7, -7),
        (Fraction(1, 2), 1),
        (Fraction(-1, 2), -1),
        (Fraction(5, 2), 3),
        (Fraction(-5, 2), -3),
        (Fraction(149, 100), 1),
        (Fraction(151, 100), 2),
        (Fraction(-149, 100), -1),
        (Fraction(-151, 100), -2),
        (Fraction(7, 3), 2),
        (Fraction(8, 3), 3),
        (Fraction(1, 1000), 0),
        (Fraction(499_999, 1_000_000), 0),
        (Fraction(500_001, 1_000_000), 1),
        (Decimal("2.5"), 3),
        (Decimal("-2.5"), -3),
        (Decimal("8120.825"), 8121),
        (Decimal("0.4999999999"), 0),
        (Decimal("64380.82191780821917808219178082192"), 64381),
    ],
)
def test_cent_kaufmaennisch(wert, erwartet):
    ergebnis = zahlen.cent(wert)
    assert ergebnis == erwartet
    assert type(ergebnis) is int


@pytest.mark.parametrize(
    ("wert", "erwartet"),
    [
        (Fraction(1, 3), "0.333333"),
        (Fraction(2, 3), "0.666667"),
        (Fraction(-2, 3), "-0.666667"),
        (Decimal("0.0000005"), "0.000001"),
        (Decimal("-0.0000005"), "-0.000001"),
        (Decimal("0.0000004999"), "0.000000"),
        (Fraction(17, 2400), "0.007083"),
        (Fraction(85, 12), "7.083333"),
        (5, "5.000000"),
        (Decimal("1.23"), "1.230000"),
        (Fraction(140_378, 90), "1559.755556"),
    ],
)
def test_satz_sechs_nachkommastellen(wert, erwartet):
    ergebnis = zahlen.satz(wert)
    assert type(ergebnis) is Decimal
    assert ergebnis == Decimal(erwartet)
    assert ergebnis.as_tuple().exponent == -6


@pytest.mark.parametrize(
    ("original", "kurs", "erwartet"),
    [
        (7850, "1.0345", 8121),  # 8120,825 → 8121
        (1000, "0.5", 500),
        (1, "0.5", 1),  # 0,5 → 1
        (3, "0.5", 2),  # 1,5 → 2
        (10_000, "0.0921", 921),  # 100,00 SEK
        (12_345, "1", 12_345),
        (999, "0.12345", 123),  # 123,32655 → 123
        (0, "1.2", 0),
    ],
)
def test_eur_cent(original, kurs, erwartet):
    ergebnis = zahlen.eur_cent(original, Decimal(kurs))
    assert ergebnis == erwartet
    assert type(ergebnis) is int


@pytest.mark.parametrize("kurs", ["0", "-1.2", "0.000"])
def test_eur_cent_kurs_muss_positiv_sein(kurs):
    with pytest.raises(UngueltigeEingabe):
        zahlen.eur_cent(7850, Decimal(kurs))


def test_eur_cent_meldung_ohne_werte():
    with pytest.raises(UngueltigeEingabe) as fehler:
        zahlen.eur_cent(98_765, Decimal("-4.321"))
    assert "4.321" not in str(fehler.value)
    assert "98765" not in str(fehler.value)


def test_ungueltige_eingabe_ist_rechenfehler():
    assert issubclass(UngueltigeEingabe, RechenFehler)
    assert issubclass(RechenFehler, Exception)
