"""AP2 Ansichten (G2): Tankungsliste, Verlauf, Kalenderjahre, Vergleich, Haushaltssicht.

Alle Ansichten nutzen dieselbe Berechnung wie `kennzahlen`; die Invarianten werden je
Ansicht gegen Einzelaufrufe geprüft.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz

from .bausteine import (
    ALLE_KATEGORIEN,
    besitz,
    d,
    daten,
    fahrzeug,
    kauf,
    posten,
    restwert,
    tankung,
)
from .test_verbrauch import HEUTE as HEUTE_V
from .test_verbrauch import tankungen_v


# --------------------------------------------------------------- Tankungsliste
def test_tankungsliste_referenzfall_v():
    b = besitz(beginn="2030-01-01", km_beginn=10_000)
    liste = kz.tankungsliste(daten([b], list(reversed(tankungen_v()))), HEUTE_V)
    assert [z.nummer for z in liste] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert [z.tankung_id for z in liste] == [f"T{i}" for i in range(8)]
    assert [z.gefahren for z in liste] == [100, 100, 300, 300, 500, 500, 400, 100]
    assert [z.cent_je_liter for z in liste] == [
        Decimal("166.666667"),
        Decimal("175.000000"),
        Decimal("175.000000"),
        Decimal("177.777778"),
        Decimal("180.000000"),
        Decimal("178.125000"),
        Decimal("176.923077"),
        Decimal("180.000000"),
    ]
    assert [z.l_100km for z in liste] == [
        None,
        None,
        None,
        Decimal("7.083333"),
        Decimal("6.000000"),
        Decimal("6.400000"),
        Decimal("6.500000"),
        None,
    ]
    assert [z.abweichung for z in liste] == [
        None,
        None,
        None,
        Decimal("0.416667"),  # 7,5 − 7,083333…
        Decimal("0.000000"),
        None,  # ohne Anzeigewert
        Decimal("0.300000"),
        None,
    ]


def test_tankungsliste_nur_massgeblicher_besitz():
    b1 = besitz(beginn="2030-01-01", ende="2030-06-30", km_beginn=10_000)
    b2 = besitz(beginn="2031-01-01", km_beginn=20_000)
    tk = [
        tankung("2030-03-01", 11_000, 40_000, 7000, id="alt"),
        tankung("2031-02-01", 20_700, 40_000, 7000, id="neu-1"),
        tankung("2031-03-01", 21_300, 30_000, 5100, id="neu-2"),
    ]
    liste = kz.tankungsliste(daten([b1, b2], tk), d("2031-03-31"))
    assert [(z.nummer, z.tankung_id, z.gefahren) for z in liste] == [
        (1, "neu-1", 700),
        (2, "neu-2", 600),
    ]
    assert liste[1].l_100km == Decimal("5.000000")


def test_tankungsliste_leer():
    assert kz.tankungsliste(daten([besitz()]), HEUTE_V) == []


# ---------------------------------------------------------------------- Verlauf
def fall_verlauf(mindest_km=1000):
    b = kauf(beginn="2030-01-15", kaufpreis_cent=2_500_000, km_beginn=10_000)
    tk = [
        tankung("2030-01-31", 10_500, 35_000, 6000),
        tankung("2030-02-28", 11_200, 45_000, 7700),
        tankung("2030-03-15", 12_000, 50_000, 8600),
    ]
    kp = [
        posten(
            "2030-01-15", "versicherung", 48_000, von="2030-01-15", bis="2031-01-14"
        ),
        posten("2030-02-20", "wartung", 12_345, km=11_000),
        posten("2030-03-31", "einnahme", -2_500),
    ]
    rw = [restwert("2030-07-15", 2_300_000)]
    fz = fahrzeug(mindest_km_verlauf=mindest_km)
    return daten([b], tk, kp, rw, fz=fz)


def test_verlauf_punkte_und_mindest_km():
    punkte = kz.verlauf(fall_verlauf(), d("2030-04-10"))
    # 31.01. hat erst 500 km und fällt weg
    assert [p.datum for p in punkte] == [
        d("2030-02-28"),
        d("2030-03-31"),
        d("2030-04-10"),
    ]
    assert [p.gefahren for p in punkte] == [1200, 2000, 2000]


def test_verlauf_mindest_km_aus_fahrzeug():
    punkte = kz.verlauf(fall_verlauf(mindest_km=2000), d("2030-04-10"))
    assert [p.datum for p in punkte] == [d("2030-03-31"), d("2030-04-10")]
    punkte = kz.verlauf(fall_verlauf(mindest_km=0), d("2030-04-10"))
    assert [p.datum for p in punkte] == [
        d("2030-01-31"),
        d("2030-02-28"),
        d("2030-03-31"),
        d("2030-04-10"),
    ]
    assert kz.verlauf(fall_verlauf(mindest_km=2001), d("2030-04-10")) == []


def test_verlauf_stichtag_am_monatsende_nur_einmal():
    punkte = kz.verlauf(fall_verlauf(mindest_km=0), d("2030-03-31"))
    assert [p.datum for p in punkte] == [
        d("2030-01-31"),
        d("2030-02-28"),
        d("2030-03-31"),
    ]


def test_verlauf_monatsende_am_beginn():
    b = besitz(beginn="2030-01-31", km_beginn=0)
    tk = [
        tankung("2030-01-31", 0, 10_000, 1800),
        tankung("2030-02-10", 300, 20_000, 3600),
    ]
    punkte = kz.verlauf(
        daten([b], tk, fz=fahrzeug(mindest_km_verlauf=0)), d("2030-02-15")
    )
    assert [p.datum for p in punkte] == [d("2030-01-31"), d("2030-02-15")]


@pytest.mark.parametrize(
    "heute", ["2030-04-10", "2030-03-31", "2030-07-01", "2031-02-01"]
)
def test_verlauf_gleich_kennzahlen_am_selben_stichtag(heute):
    daten_ = fall_verlauf(mindest_km=0)
    for p in kz.verlauf(daten_, d(heute)):
        einzeln = kz.kennzahlen(daten_, d(heute), p.datum)
        assert p.gefahren == einzeln.km.gefahren
        assert p.gesamt_cent == einzeln.kosten.gesamt_cent
        assert (
            p.gesamt_ohne_wertverlust_cent
            == einzeln.kosten.gesamt_ohne_wertverlust_cent
        )
        assert p.je_km == einzeln.kosten.je_km["gesamt"]
        assert (
            p.je_km_ohne_wertverlust == einzeln.kosten.je_km["gesamt_ohne_wertverlust"]
        )


def test_verlauf_mit_und_ohne_wertverlust_verschieden():
    punkte = kz.verlauf(fall_verlauf(), d("2030-04-10"))
    letzter = punkte[-1]
    assert letzter.gesamt_cent > letzter.gesamt_ohne_wertverlust_cent
    assert letzter.je_km > letzter.je_km_ohne_wertverlust


def test_verlauf_beendeter_besitz_bis_ende():
    b = kauf(
        beginn="2030-01-15",
        kaufpreis_cent=2_500_000,
        ende="2030-03-20",
        verkaufspreis_cent=2_350_000,
    )
    tk = [
        tankung("2030-01-31", 10_500, 35_000, 6000),
        tankung("2030-03-15", 12_000, 50_000, 8600),
    ]
    daten_ = daten([b], tk, fz=fahrzeug(mindest_km_verlauf=0))
    punkte = kz.verlauf(daten_, d("2030-06-01"))
    assert [p.datum for p in punkte] == [
        d("2030-01-31"),
        d("2030-02-28"),
        d("2030-03-20"),
    ]
    assert punkte[-1].gesamt_cent == 6000 + 8600 + 150_000


# --------------------------------------------------------------- Kalenderjahre
def fall_jahre():
    b = kauf(beginn="2030-07-01", kaufpreis_cent=2_000_000, km_beginn=10_000)
    tk = [
        tankung("2030-11-01", 12_000, 40_000, 7000),
        tankung("2031-03-01", 14_000, 50_000, 8000),
        tankung("2031-09-01", 18_000, 60_000, 9500),
    ]
    kp = [
        posten(
            "2030-07-01", "versicherung", 36_500, von="2030-07-01", bis="2031-06-30"
        ),
        posten("2031-01-15", "behoerde", 20_000, von="2031-01-15", bis="2032-01-14"),
        posten("2031-05-05", "wartung", 15_000, km=15_000),
        posten("2032-02-01", "einnahme", -3_000),
        posten("2031-06-01", "einnahme_energie", -1_000),
    ]
    rw = [restwert("2031-07-01", 1_600_000)]
    return daten([b], tk, kp, rw)


HEUTE_J = d("2032-03-01")


def test_kalenderjahre_zeitraeume():
    jahre = kz.kalenderjahre(fall_jahre(), HEUTE_J)
    assert [(j.jahr, j.von, j.bis, j.tage) for j in jahre] == [
        (2030, d("2030-07-01"), d("2030-12-31"), 184),
        (2031, d("2031-01-01"), d("2031-12-31"), 365),
        (2032, d("2032-01-01"), d("2032-03-01"), 61),
    ]


def test_kalenderjahre_km_interpoliert():
    """km_am(31.12.2030) = 12.000 + 2.000 × 60 / 120 = 13.000; danach keine Fortschreibung
    über die letzte Messung (18.000 km am 01.09.2031)."""
    jahre = kz.kalenderjahre(fall_jahre(), HEUTE_J)
    assert [j.km for j in jahre] == [3000, 5000, 0]


def test_kalenderjahre_kosten():
    jahre = {j.jahr: j for j in kz.kalenderjahre(fall_jahre(), HEUTE_J)}
    vers = [jahre[y].kategorien["versicherung"] for y in (2030, 2031, 2032)]
    assert [(w.gezahlt_cent, w.angerechnet_cent) for w in vers] == [
        (36_500, 18_400),  # 184 / 365
        (0, 18_100),
        (0, 0),
    ]
    beh = [jahre[y].kategorien["behoerde"] for y in (2030, 2031, 2032)]
    assert [(w.gezahlt_cent, w.angerechnet_cent) for w in beh] == [
        (0, 0),
        (20_000, 19_233),  # 351 / 365
        (0, 767),
    ]
    assert jahre[2032].kategorien["einnahme"].gezahlt_cent == -3_000
    # Restwert 2030: linear 1.799.452; 2031: 1.430.646; 2032: 1.378.276 (geometrisch)
    assert [jahre[y].wertverlust_cent for y in (2030, 2031, 2032)] == [
        200_548,
        368_806,
        52_370,
    ]


def test_kalenderjahre_liter_und_verbrauch():
    jahre = kz.kalenderjahre(fall_jahre(), HEUTE_J)
    assert [j.liter_ml for j in jahre] == [40_000, 110_000, 0]
    # Segmente enden beide 2031: 110.000 ml / (10 × 6.000 km)
    assert [j.real_l_100km for j in jahre] == [None, Decimal("1.833333"), None]


def test_kalenderjahre_saetze():
    """Je Monat = Gesamt / Tage × 30,4375; je km = Gesamt / km (ohne km: keiner)."""
    jahre = kz.kalenderjahre(fall_jahre(), HEUTE_J)
    for j in jahre:
        assert j.je_monat == _satz(
            Fraction(j.gesamt_cent) / j.tage * Fraction("30.4375")
        )
        if j.km:
            assert j.je_km == _satz(Fraction(j.gesamt_cent, j.km))
        else:
            assert j.je_km is None
    assert jahre[0].je_km is not None
    assert jahre[2].je_km is None


def _satz(wert: Fraction) -> Decimal:
    with localcontext() as kontext:
        kontext.prec = 60
        exakt = Decimal(wert.numerator) / Decimal(wert.denominator)
        return exakt.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def _summen_gleich_kennzahlen(daten_, heute):
    jahre = kz.kalenderjahre(daten_, heute)
    k = kz.kennzahlen(daten_, heute)
    for kategorie in ALLE_KATEGORIEN:
        for feld in ("gezahlt_cent", "angerechnet_cent"):
            summe = sum(getattr(j.kategorien[kategorie], feld) for j in jahre)
            assert summe == getattr(k.kosten.kategorien[kategorie], feld), (
                kategorie,
                feld,
            )
    for feld in (
        "unterhalt_cent",
        "unterhalt_ohne_wertverlust_cent",
        "energie_cent",
        "gesamt_cent",
        "gesamt_ohne_wertverlust_cent",
    ):
        assert sum(getattr(j, feld) for j in jahre) == getattr(k.kosten, feld), feld
    wv = k.kosten.wertverlust.wertverlust_cent or 0
    assert sum(j.wertverlust_cent or 0 for j in jahre) == wv
    assert sum(j.km for j in jahre) == k.km.gefahren
    for j in jahre:
        teile = sum(j.kategorien[n].angerechnet_cent for n in ALLE_KATEGORIEN)
        assert j.gesamt_cent == teile + (j.wertverlust_cent or 0)
        assert j.gesamt_ohne_wertverlust_cent == teile
    return jahre


def test_kalenderjahre_summe_gleich_kennzahlen():
    _summen_gleich_kennzahlen(fall_jahre(), HEUTE_J)


def test_kalenderjahre_summe_bei_verkauf_mit_erstattung_danach():
    b = kauf(
        beginn="2030-07-01",
        kaufpreis_cent=2_000_000,
        km_beginn=10_000,
        ende="2031-10-31",
        verkaufspreis_cent=1_450_000,
    )
    d_ = fall_jahre()
    kp = (*d_.kostenposten, posten("2032-01-20", "versicherung", -6_000))
    daten_ = daten([b], d_.tankungen, kp, d_.restwerte)
    jahre = _summen_gleich_kennzahlen(daten_, HEUTE_J)
    assert [j.jahr for j in jahre] == [2030, 2031]
    assert jahre[-1].bis == d("2031-10-31")


def test_kalenderjahre_summe_leasing_ohne_wertverlust():
    d_ = fall_jahre()
    b = besitz(beginn="2030-07-01", km_beginn=10_000)
    _summen_gleich_kennzahlen(daten([b], d_.tankungen, d_.kostenposten), HEUTE_J)


def test_kalenderjahre_ein_jahr():
    b = besitz(beginn="2030-03-01", km_beginn=10_000)
    tk = [tankung("2030-05-01", 10_800, 40_000, 7000)]
    jahre = kz.kalenderjahre(daten([b], tk), d("2030-06-30"))
    assert [(j.jahr, j.von, j.bis, j.tage, j.km) for j in jahre] == [
        (2030, d("2030-03-01"), d("2030-06-30"), 122, 800)
    ]


# --------------------------------------------------------------------- Vergleich
def test_vergleich_reihenfolge_und_werte():
    a = fall_jahre()
    b = fall_verlauf()
    liste = kz.vergleich([b, a], HEUTE_J)
    assert liste == [kz.kennzahlen(b, HEUTE_J), kz.kennzahlen(a, HEUTE_J)]
    assert kz.vergleich([], HEUTE_J) == []


# --------------------------------------------------------------- Haushaltssicht
def _fz(id_, beginn, ende=None, verkauf=None, km=10_000):
    """Fahrzeug mit Besitz ab dem 2. eines Monats, zwei Tankungen im selben Monat und
    einer Jahresversicherung."""
    if verkauf is None:
        b = besitz(beginn=beginn, ende=ende, km_beginn=km)
    else:
        b = kauf(
            beginn=beginn,
            kaufpreis_cent=2_000_000,
            ende=ende,
            verkaufspreis_cent=verkauf,
            km_beginn=km,
        )
    monat = beginn[:8]  # "JJJJ-MM-"
    bis = f"{int(beginn[:4]) + 1}{beginn[4:8]}01"
    tk = [
        tankung(monat + "20", km + 700, 45_000, 7900),
        tankung(monat + "27", km + 1100, 28_000, 4950),
    ]
    kp = [
        posten(beginn, "versicherung", 40_000, von=beginn, bis=bis),
        posten(beginn, "wartung", 9_900, km=km + 100),
    ]
    return daten([b], tk, kp, fz=fahrzeug(id=id_))


HEUTE_H = d("2031-01-01")


def haushalt_daten():
    return [
        _fz("fz-c", "2029-01-02", ende="2030-06-30", verkauf=1_600_000),  # vergangen
        _fz("fz-b", "2030-01-02"),  # aktiv
        _fz("fz-d", "2032-01-02"),  # noch kein Besitz
        _fz("fz-x", "2030-03-02"),  # aktiv
        _fz("fz-a", "2030-01-02"),  # aktiv, gleicher Beginn wie fz-b
    ]


def test_haushalt_nur_aktive():
    h = kz.haushalt(haushalt_daten(), HEUTE_H)
    assert [(e.kennzahlen.fahrzeug_id, e.aktiv) for e in h.fahrzeuge] == [
        ("fz-a", True),
        ("fz-b", True),
        ("fz-x", True),
    ]
    assert h.summe_alle is None


def test_haushalt_mit_vergangenen():
    h = kz.haushalt(haushalt_daten(), HEUTE_H, mit_vergangenen=True)
    assert [(e.kennzahlen.fahrzeug_id, e.aktiv) for e in h.fahrzeuge] == [
        ("fz-a", True),
        ("fz-b", True),
        ("fz-x", True),
        ("fz-c", False),
    ]
    assert h.fahrzeuge[-1].kennzahlen.stichtag == d("2030-06-30")


def test_haushalt_kennzahlen_wie_einzeln():
    daten_ = haushalt_daten()
    h = kz.haushalt(daten_, HEUTE_H, mit_vergangenen=True)
    einzeln = {
        x.fahrzeug.id: kz.kennzahlen(x, HEUTE_H)
        for x in daten_
        if x.fahrzeug.id != "fz-d"
    }
    for e in h.fahrzeuge:
        assert e.kennzahlen == einzeln[e.kennzahlen.fahrzeug_id]


@pytest.mark.parametrize("mit_vergangenen", [False, True])
def test_haushalt_summe_aktiv(mit_vergangenen):
    daten_ = haushalt_daten()
    h = kz.haushalt(daten_, HEUTE_H, mit_vergangenen=mit_vergangenen)
    aktive = [
        kz.kennzahlen(x, HEUTE_H)
        for x in daten_
        if x.fahrzeug.id in ("fz-a", "fz-b", "fz-x")
    ]
    s = h.summe_aktiv
    for block in ("gesamt", "gesamt_ohne_wertverlust", "unterhalt", "energie"):
        assert s.je_monat[block] == sum(k.kosten.je_monat[block] for k in aktive)
        assert s.je_jahr[block] == sum(k.kosten.je_jahr[block] for k in aktive)
    assert s.fahrleistung_monat == sum(k.km.fahrleistung_monat for k in aktive)
    assert s.fahrleistung_jahr == sum(k.km.fahrleistung_jahr for k in aktive)
    assert s.gesamt_cent == sum(k.kosten.gesamt_cent for k in aktive)
    assert s.gefahren == sum(k.km.gefahren for k in aktive)
    assert s.gefahren == 3 * 1100


def test_haushalt_summe_alle():
    daten_ = haushalt_daten()
    h = kz.haushalt(daten_, HEUTE_H, mit_vergangenen=True)
    alle = [kz.kennzahlen(x, HEUTE_H) for x in daten_ if x.fahrzeug.id != "fz-d"]
    s = h.summe_alle
    assert s.gesamt_cent == sum(k.kosten.gesamt_cent for k in alle)
    assert s.gesamt_ohne_wertverlust_cent == sum(
        k.kosten.gesamt_ohne_wertverlust_cent for k in alle
    )
    assert s.gefahren == 4 * 1100
    for kategorie in ALLE_KATEGORIEN:
        assert s.gezahlt[kategorie] == sum(
            k.kosten.kategorien[kategorie].gezahlt_cent for k in alle
        )
    assert s.gezahlt["versicherung"] == 4 * 40_000
    # vergangenes Fahrzeug mit Wertverlust 4.000 €
    assert s.gesamt_cent - s.gesamt_ohne_wertverlust_cent == 400_000


def test_haushalt_ohne_fahrzeuge():
    h = kz.haushalt([], HEUTE_H, mit_vergangenen=True)
    assert h.fahrzeuge == []
    assert h.summe_aktiv.gesamt_cent == 0
    assert h.summe_aktiv.gefahren == 0
    assert h.summe_alle.gesamt_cent == 0
