"""AP2 Kilometer (R2) über `kennzahlen.kennzahlen`: KM aktuell, Fahrleistung, Prognose,
Monotonie. `km_am` wird über die Kalenderjahre geprüft (`test_ansichten.py`)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz

from .bausteine import besitz, codes, d, daten, hinweis_paare, posten, tankung
from .test_kosten import HEUTE, fall_k


def test_referenzfall_km():
    """Fall K: letzte Messung 20.03.2030 bei 11.500 km, 79 Tage inklusiv."""
    k = kz.kennzahlen(fall_k(), HEUTE)
    assert k.km.km_beginn == 10_000
    assert k.km.km_aktuell == 11_500
    assert k.km.gefahren == 1_500
    assert k.km.fahrleistung_tag == Decimal("18.987342")  # 1.500 / 79
    assert k.km.fahrleistung_monat == Decimal("577.927215")  # × 30,4375
    assert k.km.fahrleistung_jahr == Decimal("6935.126582")  # × 365,25


def test_referenzfall_prognose_bei_ende():
    """11.500 + 1.500/79 × 1.017 Tage (20.03.2030 → 31.12.2032) = 11.500 + 19.310,13."""
    k = kz.kennzahlen(fall_k(), HEUTE)
    assert k.km.prognose_ende == 30_810
    assert type(k.km.prognose_ende) is int


def test_referenzfall_zeit():
    k = kz.kennzahlen(fall_k(), HEUTE)
    assert k.zeit.besitztage == 90
    assert k.zeit.besitzmonate == (3, 0)


def _k(tk=(), kp=(), heute="2030-03-31", **besitzangaben):
    b = besitz(beginn="2030-01-01", km_beginn=10_000, **besitzangaben)
    return kz.kennzahlen(daten([b], tk, kp), d(heute))


def test_hoechster_km_und_letzte_messung_getrennt():
    """KM aktuell = höchster Stand; Fahrleistung aus der zeitlich letzten Messung."""
    t = tankung("2030-02-01", 12_000, 40_000, 7000)
    p = posten("2030-02-10", "wartung", 9000, km=11_900)
    k = _k([t], [p])
    assert k.km.km_aktuell == 12_000
    assert k.km.gefahren == 2_000
    assert k.km.fahrleistung_tag == Decimal("46.341463")  # 1.900 / 41
    assert k.km.fahrleistung_monat == Decimal("1410.518293")
    assert k.km.fahrleistung_jahr == Decimal("16926.219512")
    assert ("km_nicht_monoton", p.id) in hinweis_paare(k.hinweise)
    assert ("km_nicht_monoton", t.id) not in hinweis_paare(k.hinweise)


def test_gleiches_datum_hoechster_km_als_letzte_messung():
    t = tankung("2030-02-10", 11_950, 40_000, 7000)
    p = posten("2030-02-10", "wartung", 9000, km=11_900)
    k = _k([t], [p])
    assert k.km.km_aktuell == 11_950
    assert k.km.fahrleistung_tag == Decimal("47.560976")  # 1.950 / 41
    assert "km_nicht_monoton" not in codes(k.hinweise)


def test_ohne_messung():
    kp = [posten("2030-02-10", "wartung", 9000)]
    k = _k(kp=kp, ende="2030-12-31", ende_geplant=True)
    assert k.km.km_aktuell == 10_000
    assert k.km.gefahren == 0
    assert k.km.fahrleistung_tag is None
    assert k.km.fahrleistung_monat is None
    assert k.km.fahrleistung_jahr is None
    assert k.km.prognose_ende is None


def test_messungen_nach_stichtag_zaehlen_nicht():
    tk = [
        tankung("2030-03-01", 11_000, 40_000, 7000),
        tankung("2030-04-01", 12_000, 40_000, 7000),
    ]
    kp = [posten("2030-04-02", "wartung", 9000, km=12_500)]
    k = _k(tk, kp)
    assert k.km.km_aktuell == 11_000
    assert k.km.fahrleistung_tag == Decimal("16.666667")  # 1.000 / 60


def test_vorbesitzer_km_zaehlen_nicht():
    kp = [posten("2029-12-30", "wartung", 9000, km=50_000)]
    k = _k([tankung("2030-01-31", 10_500, 40_000, 7000)], kp)
    assert k.km.km_aktuell == 10_500
    assert "km_nicht_monoton" not in codes(k.hinweise)


def test_kostenposten_mit_km_ist_messpunkt():
    k = _k(kp=[posten("2030-01-31", "wartung", 9000, km=10_620)])
    assert k.km.km_aktuell == 10_620
    assert k.km.fahrleistung_tag == Decimal("20.000000")  # 620 / 31


def test_prognose_kaufmaennisch_gerundet():
    """Fahrleistung 0,5 km/Tag, ein Tag bis zum Ende → 0,5 → 1 km."""
    t = tankung("2030-01-02", 10_001, 1000, 200)
    k = _k([t], heute="2030-01-02", ende="2030-01-03", ende_geplant=True)
    assert k.km.prognose_ende == 10_002


def test_prognose_ohne_ende():
    k = _k([tankung("2030-02-01", 11_000, 40_000, 7000)])
    assert k.km.prognose_ende is None


def test_prognose_bei_erreichtem_geplantem_ende():
    """Geplantes Ende liegt am Stichtag: erreicht, keine Prognose; Besitz nicht beendet."""
    k = _k(
        [tankung("2030-02-01", 11_000, 40_000, 7000)],
        ende="2030-03-31",
        ende_geplant=True,
    )
    assert k.beendet is False
    assert k.km.prognose_ende is None


def test_prognose_bei_ueberschrittenem_geplantem_ende():
    k = _k(
        [tankung("2030-02-01", 11_000, 40_000, 7000)],
        ende="2030-03-01",
        ende_geplant=True,
    )
    assert k.stichtag == HEUTE
    assert k.km.prognose_ende is None


def test_prognose_bei_beendetem_besitz():
    k = _k([tankung("2030-02-01", 11_000, 40_000, 7000)], ende="2030-03-01")
    assert k.beendet is True
    assert k.km.prognose_ende is None


def test_prognose_bei_festem_kuenftigem_ende():
    """Ende gesetzt (nicht geplant), aber noch nicht erreicht: Prognose 11.000 + 1.000/32 × 30."""
    t = tankung("2030-02-01", 11_000, 40_000, 7000)
    k = _k([t], heute="2030-02-01", ende="2030-03-03")
    assert k.beendet is False
    # 1.000 / 32 × 30 = 937,5 → 938
    assert k.km.prognose_ende == 11_938


@pytest.mark.parametrize(
    ("km_folge", "nicht_monoton"),
    [
        ([10_500, 10_900, 11_400], []),
        ([10_500, 10_400, 11_400], [1]),
        ([10_500, 10_900, 10_600], [2]),
        ([10_500, 10_400, 10_300], [1, 2]),
        ([10_500, 10_500, 10_500], []),
        ([9_999, 10_500, 10_600], [0]),  # unter dem KM-Stand bei Beginn
    ],
)
def test_km_monotonie(km_folge, nicht_monoton):
    tk = [
        tankung(f"2030-0{i + 1}-15", km, 40_000, 7000) for i, km in enumerate(km_folge)
    ]
    k = _k(tk)
    gefunden = {h.bezug_id for h in k.hinweise if h.code == "km_nicht_monoton"}
    assert gefunden == {tk[i].id for i in nicht_monoton}


def test_km_monotonie_gleiches_datum_nach_km_sortiert():
    """Am selben Tag wird nach km sortiert: keine Meldung."""
    tk = [
        tankung("2030-02-01", 11_000, 40_000, 7000, uhrzeit=8),
        tankung("2030-02-01", 10_800, 40_000, 7000, uhrzeit=18),
    ]
    k = _k(tk)
    assert "km_nicht_monoton" not in codes(k.hinweise)


def test_km_monotonie_ueber_tankungen_und_kostenposten():
    t = tankung("2030-03-01", 11_000, 40_000, 7000)
    p = posten("2030-02-01", "wartung", 9000, km=11_200)
    k = _k([t], [p])
    assert hinweis_paare(k.hinweise) == {("km_nicht_monoton", t.id)}
