"""R2 `km_am`: höchster Stand je Datum und Datum vor dem Beginn. Werte erfunden."""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz
from custom_components.car_cost_pilot.kern.rechnen import km, typen

from .bausteine import besitz, codes, d, daten, meldung_als_satz, posten, tankung


def _gleiches_datum(km_tankung: int, km_posten: int) -> typen.Fahrzeugdaten:
    return daten(
        [besitz(beginn="2030-01-01", km_beginn=10_000)],
        [
            tankung("2030-04-01", 10_200, 30_000, 5_000, voll=False),
            tankung("2030-07-01", km_tankung, 30_000, 5_000, voll=False),
            tankung("2031-07-01", 12_600, 30_000, 5_000, voll=False),
        ],
        [posten("2030-07-01", "wartung", 10_000, km=km_posten)],
    )


@pytest.mark.parametrize(
    ("km_tankung", "km_posten"), [(10_400, 10_600), (10_600, 10_400)]
)
def test_km_am_mehrere_messungen_am_selben_datum_hoechster_stand(km_tankung, km_posten):
    """Messung am 01.04.2030 (10.200), zwei am 01.07.2030; dort gilt der höhere Stand.

    km_am(31.12.2030) = 10.600 + 2.000 × 183 / 365 = 11.602,74 → 11.603.
    """
    fall = _gleiches_datum(km_tankung, km_posten)
    heute = d("2031-12-31")
    jahre = kz.kalenderjahre(fall, heute)
    assert [j.jahr for j in jahre] == [2030, 2031]
    assert jahre[0].km == 1_603
    assert jahre[1].km == 997
    assert sum(j.km for j in jahre) == kz.kennzahlen(fall, heute).km.gefahren == 2_600


def test_km_am_nicht_monoton_hoechster_bis_dahin_erreichter_stand():
    """Stand fällt am 01.07.2030 auf 10.500 unter 10.800 vom 01.04.2030.

    Je Datum gilt der bis dahin höchste Stand: 01.07.2030 → 10.800.
    km_am(31.12.2030) = 10.800 + (12.600 − 10.800) × 183 / 365 = 11.702,47 → 11.702.
    """
    fall = daten(
        [besitz(beginn="2030-01-01", km_beginn=10_000)],
        [
            tankung("2030-04-01", 10_800, 30_000, 5_000, voll=False),
            tankung("2030-07-01", 10_500, 30_000, 5_000, voll=False),
            tankung("2031-07-01", 12_600, 30_000, 5_000, voll=False),
        ],
    )
    heute = d("2031-12-31")
    jahre = kz.kalenderjahre(fall, heute)
    assert jahre[0].km == 1_702
    assert jahre[1].km == 898
    assert sum(j.km for j in jahre) == kz.kennzahlen(fall, heute).km.gefahren


def test_km_am_vor_dem_beginn_ungueltig():
    verlauf = km.Kilometerverlauf(d("2030-01-01"), 10_000, [])
    with pytest.raises(typen.UngueltigeEingabe) as fehler:
        verlauf.km_am(d("2029-12-31"), d("2030-06-30"))
    assert "10000" not in str(fehler.value)
    assert "2029" not in str(fehler.value)
    meldung_als_satz(str(fehler.value))


def test_neuwagen_ohne_monotoniehinweis():
    """Neuwagen mit 0 km: der Beginn ist kein Rückschritt."""
    fall = daten(
        [besitz(beginn="2030-01-01", km_beginn=0)],
        [tankung("2030-02-01", 500, 30_000, 5_000)],
    )
    k = kz.kennzahlen(fall, d("2030-03-01"))
    assert "km_nicht_monoton" not in codes(k.hinweise)
    assert k.km.gefahren == 500


def test_neuwagen_kalenderjahre_ab_null():
    """Beginn 01.12.2030 mit 0 km, Messung 01.12.2031 mit 3.650 km (365 Tage).

    km_am(31.12.2030) = 3.650 × 30 / 365 = 300; 2031: 3.650 − 300 = 3.350.
    """
    fall = daten(
        [besitz(beginn="2030-12-01", km_beginn=0)],
        [tankung("2031-12-01", 3_650, 30_000, 5_000, voll=False)],
    )
    jahre = kz.kalenderjahre(fall, d("2031-12-01"))
    assert [j.km for j in jahre] == [300, 3_350]


def test_km_am_am_beginn_zulaessig():
    verlauf = km.Kilometerverlauf(d("2030-01-01"), 10_000, [])
    assert verlauf.km_am(d("2030-01-01"), d("2030-06-30")) == 10_000
