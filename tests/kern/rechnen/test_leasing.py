"""AP2 `leasing.py` (R9 als Kernfunktion): Staffelstufe, Nutzungstage, Nachzahlung.

Staffel aus den Anforderungen („Leasing-Staffel“), Referenzfall mit verschobenen Daten:
01.01.2030–08.01.2031, 19.442 km → 373 Nutzungstage, Aufschlag 52,50 €, 643,81 €.
"""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.rechnen import leasing

from .bausteine import d

STAFFEL = [
    {"ab_km": 9100, "aufschlag_cent": 2000},
    {"ab_km": 13100, "aufschlag_cent": 3750},
    {"ab_km": 17100, "aufschlag_cent": 5250},
    {
        "ab_km": 21100,
        "aufschlag_cent": 5250,
        "schritt_ueber_km": 21099,
        "schritt_cent": 750,
        "schritt_km": 1000,
    },
    {
        "ab_km": 25100,
        "aufschlag_cent": 8250,
        "schritt_ueber_km": 25099,
        "schritt_cent": 1250,
        "schritt_km": 1000,
    },
]


@pytest.mark.parametrize(
    ("km", "aufschlag"),
    [
        (0, 0),
        (9099, 0),
        (9100, 2000),
        (13099, 2000),
        (13100, 3750),
        (17099, 3750),
        (17100, 5250),
        (19442, 5250),  # Referenzfall
        (21099, 5250),
        (21100, 6000),  # 52,50 € + 1 angefangene 1.000 km × 7,50 €
        (22099, 6000),
        (22100, 6750),
        (24099, 7500),
        (25099, 8250),  # 52,50 € + 4 × 7,50 €
        (25100, 9500),  # 82,50 € + 1 × 12,50 €
        (26099, 9500),
        (26100, 10750),
        (30000, 14500),  # 82,50 € + 5 × 12,50 €
    ],
)
def test_staffel_aufschlag(km, aufschlag):
    ergebnis = leasing.staffel_aufschlag_cent(STAFFEL, km)
    assert ergebnis == aufschlag
    assert type(ergebnis) is int


def test_staffel_reihenfolge_der_stufen_egal():
    umgekehrt = list(reversed(STAFFEL))
    assert leasing.staffel_aufschlag_cent(umgekehrt, 19442) == 5250
    assert leasing.staffel_aufschlag_cent(umgekehrt, 25100) == 9500
    assert leasing.staffel_aufschlag_cent(umgekehrt, 9099) == 0


def test_staffel_ohne_stufen():
    assert leasing.staffel_aufschlag_cent([], 50_000) == 0


SCHRITTSTUFE = [
    {
        "ab_km": 100,
        "aufschlag_cent": 10,
        "schritt_ueber_km": 200,
        "schritt_cent": 5,
        "schritt_km": 50,
    }
]


@pytest.mark.parametrize(
    ("km", "aufschlag"),
    [(99, 0), (100, 10), (200, 10), (201, 15), (250, 15), (251, 20), (300, 20)],
)
def test_schritt_je_angefangene_strecke(km, aufschlag):
    assert leasing.staffel_aufschlag_cent(SCHRITTSTUFE, km) == aufschlag


def test_stufe_ohne_vollstaendige_schrittangaben_ohne_schritt():
    stufen = [{"ab_km": 100, "aufschlag_cent": 10, "schritt_ueber_km": 150}]
    assert leasing.staffel_aufschlag_cent(stufen, 1000) == 10


@pytest.mark.parametrize(
    ("beginn", "ende", "tage"),
    [
        ("2030-01-01", "2031-01-08", 373),
        ("2030-01-01", "2030-01-01", 1),
        ("2032-01-01", "2032-12-31", 366),
    ],
)
def test_nutzungstage_inklusiv(beginn, ende, tage):
    assert leasing.nutzungstage(d(beginn), d(ende)) == tage


def test_nachzahlung_referenzfall():
    aufschlag = leasing.staffel_aufschlag_cent(STAFFEL, 19442)
    ergebnis = leasing.nachzahlung_cent(aufschlag, d("2030-01-01"), d("2031-01-08"))
    # 52,50 € × 12 × 373 / 365 = 643,8082… €
    assert ergebnis == 64381
    assert type(ergebnis) is int


@pytest.mark.parametrize(
    ("aufschlag", "beginn", "ende", "basis", "erwartet"),
    [
        (5250, "2030-01-01", "2031-01-08", 360, 65275),  # 63.000 × 373 / 360
        (5250, "2030-01-01", "2030-12-31", 365, 63000),
        (2000, "2030-01-01", "2030-01-31", 365, 2038),  # 24.000 × 31 / 365 = 2038,36
        (1, "2030-01-01", "2030-01-01", 24, 1),  # 0,5 → 1
        (1, "2030-01-01", "2030-01-01", 8, 2),  # 1,5 → 2
        (0, "2030-01-01", "2031-01-08", 365, 0),
    ],
)
def test_nachzahlung_basis_und_rundung(aufschlag, beginn, ende, basis, erwartet):
    assert (
        leasing.nachzahlung_cent(aufschlag, d(beginn), d(ende), basis_tage=basis)
        == erwartet
    )


def test_nachzahlung_standardbasis_365():
    assert leasing.nachzahlung_cent(
        2000, d("2030-01-01"), d("2030-01-31")
    ) == leasing.nachzahlung_cent(2000, d("2030-01-01"), d("2030-01-31"), 365)
