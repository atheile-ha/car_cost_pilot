"""Regelbuchung: Fälligkeitstag 1 ist der erste Werktag (AP07c-K2 A4)."""

from calendar import monthrange
from datetime import date

import pytest

from custom_components.car_cost_pilot.kern.daten import zugriff

from .hilfen import kontext, rufe
from .test_regelbuchung import buchen, erzeugt_bis, posten, regel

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


def _monatsregel(db, jahr: int, monat: int, tag: int = 1):
    erster = f"{jahr}-{monat:02d}-01"
    return regel(
        db,
        start=erster,
        faelligkeitstag=tag,
        ende=f"{jahr}-{monat:02d}-{monthrange(jahr, monat)[1]}",
        betraege=[{"ab": "2020-01-01", "betrag_cent": 30_000}],
    )


@pytest.mark.parametrize("jahr", sorted(ERSTE_WERKTAGE))
def test_p4_erster_werktag_jedes_monats(db, jahr):
    for monat, tag in enumerate(ERSTE_WERKTAGE[jahr], start=1):
        termin = f"{jahr}-{monat:02d}-01"
        kennung = _monatsregel(db, jahr, monat)
        if tag > 1:
            buchen(db, kennung, heute=date(jahr, monat, tag - 1))
            assert posten(db, kennung) == [], termin
        buchen(db, kennung, heute=date(jahr, monat, tag))
        (p,) = posten(db, kennung)
        assert p["datum"] == f"{jahr}-{monat:02d}-{tag:02d}", termin
        assert p["regel_faellig_am"] == termin
        assert p["leistung_von"] == termin
        assert erzeugt_bis(db, kennung) == termin


@pytest.mark.parametrize("tag", [2, 15, 31])
def test_p4_andere_faelligkeitstage_bleiben_kalendertage(db, tag):
    # November 2026: 1. ist ein Sonntag, 15. ein Sonntag
    kennung = _monatsregel(db, 2026, 11, tag)
    buchen(db, kennung, heute=date(2026, 11, 30))
    erwartet = [f"2026-11-{min(tag, 30):02d}"]
    assert [p["datum"] for p in posten(db, kennung)] == erwartet


def test_p4_bereits_gebuchter_monat_wird_nicht_doppelt_gebucht(db):
    """Vor der Umstellung am 1. gebucht (Sonntag): bleibt stehen, kein zweiter."""
    kennung = _monatsregel(db, 2026, 11)
    buchen(db, kennung, heute=date(2026, 11, 2))
    (vorher,) = posten(db, kennung)
    rufe(
        db,
        zugriff.aendern,
        "kostenposten",
        vorher["id"],
        {"datum": "2026-11-01"},
        kontext(),
    )
    rufe(db, zugriff.aendern, "regel", kennung, {"erzeugt_bis": None}, kontext())
    buchen(db, kennung, heute=date(2026, 11, 30))
    (danach,) = posten(db, kennung)
    assert danach["datum"] == "2026-11-01"
