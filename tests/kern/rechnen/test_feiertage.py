"""Bundesweite Feiertage und erster Werktag (AP07c-K2 A4)."""

from datetime import date

import pytest

from custom_components.car_cost_pilot.kern.rechnen.feiertage import (
    erster_werktag,
    feiertage,
    ostersonntag,
)

# Ostersonntage nach dem gregorianischen Kalender; 1954, 1981, 2049 und 2076
# decken die Korrekturwochen ab, 2008 und 2038 die frühesten und spätesten Lagen.
OSTERN = [
    date(1954, 4, 18),
    date(1981, 4, 19),
    date(2000, 4, 23),
    date(2008, 3, 23),
    date(2019, 4, 21),
    date(2024, 3, 31),
    date(2025, 4, 20),
    date(2026, 4, 5),
    date(2027, 3, 28),
    date(2028, 4, 16),
    date(2029, 4, 1),
    date(2030, 4, 21),
    date(2031, 4, 13),
    date(2032, 3, 28),
    date(2033, 4, 17),
    date(2034, 4, 9),
    date(2035, 3, 25),
    date(2038, 4, 25),
    date(2049, 4, 18),
    date(2076, 4, 19),
    date(2100, 3, 28),
    date(2200, 4, 6),
]

# Erster Werktag (Montag bis Freitag ohne bundesweite Feiertage), Januar bis Dezember
ERSTE_WERKTAGE = {
    2024: (2, 1, 1, 2, 2, 3, 1, 1, 2, 1, 1, 2),
    2025: (2, 3, 3, 1, 2, 2, 1, 1, 1, 1, 3, 1),
    2026: (2, 2, 2, 1, 4, 1, 1, 3, 1, 1, 2, 1),
    2027: (4, 1, 1, 1, 3, 1, 1, 2, 1, 1, 1, 1),
    2028: (3, 1, 1, 3, 2, 1, 3, 1, 1, 2, 1, 1),
    2029: (2, 1, 1, 3, 2, 1, 2, 1, 3, 1, 1, 3),
    2030: (2, 1, 1, 1, 2, 3, 1, 1, 2, 1, 1, 2),
    2031: (2, 3, 3, 1, 2, 3, 1, 1, 1, 1, 3, 1),
    2032: (2, 2, 1, 1, 3, 1, 1, 2, 1, 1, 1, 1),
    2033: (3, 1, 1, 1, 2, 1, 1, 1, 1, 4, 1, 1),
    2034: (2, 1, 1, 3, 2, 1, 3, 1, 1, 2, 1, 1),
    2035: (2, 1, 1, 2, 2, 1, 2, 1, 3, 1, 1, 3),
}


@pytest.mark.parametrize("sonntag", OSTERN, ids=str)
def test_p4_ostersonntag(sonntag):
    assert ostersonntag(sonntag.year) == sonntag


@pytest.mark.parametrize(
    ("jahr", "beweglich"),
    [
        (2024, [(3, 29), (4, 1), (5, 9), (5, 20)]),
        (2026, [(4, 3), (4, 6), (5, 14), (5, 25)]),
    ],
)
def test_p4_feiertage_des_jahres(jahr, beweglich):
    fest = [(1, 1), (5, 1), (10, 3), (12, 25), (12, 26)]
    assert feiertage(jahr) == {date(jahr, m, t) for m, t in fest + beweglich}


@pytest.mark.parametrize("jahr", sorted(ERSTE_WERKTAGE))
def test_p4_erster_werktag_ab_dem_monatsersten(jahr):
    ist = tuple(erster_werktag(date(jahr, monat, 1)) for monat in range(1, 13))
    assert ist == tuple(
        date(jahr, monat, tag)
        for monat, tag in enumerate(ERSTE_WERKTAGE[jahr], start=1)
    )


@pytest.mark.parametrize(
    ("ab", "werktag"),
    [
        (date(2026, 1, 7), date(2026, 1, 7)),
        (date(2026, 12, 25), date(2026, 12, 28)),
        (date(2027, 12, 31), date(2027, 12, 31)),
    ],
    ids=["werktag", "weihnachten", "silvester"],
)
def test_p4_erster_werktag_ab_beliebigem_tag(ab, werktag):
    assert erster_werktag(ab) == werktag
