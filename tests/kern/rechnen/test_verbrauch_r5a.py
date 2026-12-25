"""AP7c, Pflichtprüfung 24: Rechenregel R5a (Messpunkte und Zwischenstücke).

Alle Werte sind erfunden und von Hand gerechnet. Tankvolumen 50 000 ml, wenn nicht
anders angegeben. Die Schnittstelle (`verbrauch.zwischenstuecke`, `Tankung.fuellstand_*`,
`Fahrzeug.tankvolumen_ml`) legen diese Tests fest, siehe `bausteine.py`.
"""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz

from .bausteine import besitz, codes, d, daten, fahrzeug, tankung

HEUTE = d("2031-01-01")
TANK = 50_000


def _lauf(tankungen, tankvolumen=TANK):
    fz = fahrzeug(tankvolumen_ml=tankvolumen)
    return kz.kennzahlen(
        daten([besitz(beginn="2030-01-01", km_beginn=0)], tankungen, fz=fz), HEUTE
    )


def _stuecke(tankungen, tankvolumen=TANK):
    k = _lauf(tankungen, tankvolumen)
    return [
        (z.start_id, z.ende_id, z.km, z.liter_ml, z.aus_fuellstand, z.ausgeschlossen)
        for z in k.verbrauch.zwischenstuecke
    ]


def _a():
    return tankung("2030-02-01", 1000, 40_000, 7000, id="a")


def _c(menge=25_000, km=1600):
    return tankung("2030-04-01", km, menge, 5000, id="c")


def _b(**weitere):
    werte = {"voll": False, "id": "b"} | weitere
    return tankung("2030-03-01", 1300, werte.pop("menge", 20_000), 3500, **werte)


# ---------------------------------------------------------------- Messpunkte
def test_p24_teilbetankung_mit_fuellstand_nachher_teilt_die_strecke():
    assert _stuecke([_a(), _b(fuellstand=60), _c()]) == [
        ("a", "b", 300, 40_000, True, None),
        ("b", "c", 300, 5_000, True, None),
    ]


def test_p24_l_100km_der_zwischenstuecke():
    k = _lauf([_a(), _b(fuellstand=60), _c()])
    assert [z.l_100km for z in k.verbrauch.zwischenstuecke] == [
        Decimal("13.333333"),
        Decimal("1.666667"),
    ]


def test_p24_nur_fuellstand_vorher_rechnet_t_nach_aus_vorher_plus_menge():
    # 50 000 * 20 % + 20 000 = 30 000 = 50 000 * 60 %
    assert _stuecke([_a(), _b(fuellstand_vorher=20), _c()]) == _stuecke(
        [_a(), _b(fuellstand=60), _c()]
    )


def test_p24_bei_beiden_angaben_gilt_nachher():
    gleich = _stuecke([_a(), _b(fuellstand=60), _c()])
    assert _stuecke([_a(), _b(fuellstand=60, fuellstand_vorher=10), _c()]) == gleich


def test_p24_a8_volltankung_mit_altem_merker_bleibt_messpunkt():
    b = tankung(
        "2030-03-01",
        1300,
        20_000,
        3500,
        merker=("tankinhalt_geschaetzt",),
        id="b",
    )
    assert _stuecke([_a(), b, _c()]) == [
        ("a", "b", 300, 20_000, False, None),
        ("b", "c", 300, 25_000, False, None),
    ]


def test_p24_teilbetankung_ohne_fuellstand_zaehlt_zum_naechsten_messpunkt():
    zwischen = tankung("2030-03-01", 1200, 10_000, 1800, voll=False, id="p")
    liste = [_a(), zwischen, _c(menge=30_000, km=1500)]
    assert _stuecke(liste) == [("a", "c", 500, 40_000, False, None)]
    assert _lauf(liste).verbrauch.zwischenstuecke[0].l_100km == Decimal("8.000000")


def test_p24_teilbetankung_vor_dem_ersten_vollen_zaehlt_nicht():
    vorweg = tankung("2030-01-15", 900, 10_000, 1800, voll=False, id="v")
    assert _stuecke([vorweg, _a(), _c()]) == _stuecke([_a(), _c()])


def test_p24_voll_ohne_fuellstand_bleibt_wie_r5():
    assert _stuecke([_a(), _c()]) == [("a", "c", 600, 25_000, False, None)]


# --------------------------------------------------------------- Ausschlüsse
def test_p24_liter_nicht_positiv_schliesst_das_stueck_aus():
    erste = tankung("2030-01-15", 900, 40_000, 7000, id="f")
    a = tankung("2030-02-01", 1000, 10_000, 1800, voll=False, fuellstand=20, id="a")
    b = tankung("2030-03-01", 1300, 5_000, 900, voll=False, fuellstand=90, id="b")
    stuecke = _stuecke([erste, a, b])
    assert stuecke[0] == ("f", "a", 100, 50_000, True, None)
    # 10 000 - 45 000 + 5 000 = -30 000
    assert stuecke[1][:2] == ("a", "b")
    assert stuecke[1][3] == -30_000
    assert stuecke[1][5] == "liter_nicht_positiv"
    assert _lauf([erste, a, b]).verbrauch.zwischenstuecke[1].l_100km is None


def test_p24_km_nicht_positiv_schliesst_das_stueck_aus():
    b = tankung("2030-03-01", 1000, 20_000, 3500, voll=False, fuellstand=60, id="b")
    stuecke = _stuecke([_a(), b, _c()])
    assert stuecke[0][:3] == ("a", "b", 0)
    assert stuecke[0][5] == "km_nicht_positiv"


def test_p24_fehlendes_tankvolumen_behandelt_fuellstand_wie_nicht_vorhanden():
    liste = [_a(), _b(fuellstand=60), _c()]
    assert "tankvolumen_fehlt" in codes(_lauf(liste, tankvolumen=None).hinweise)
    assert _stuecke(liste, tankvolumen=None) == [("a", "c", 600, 45_000, False, None)]


# ------------------------------------------------------ R5 bleibt unverändert
def _r5(k):
    v = k.verbrauch
    return (
        v.segmente,
        v.real_l_100km,
        v.anzeige_l_100km,
        v.vergleich_real_l_100km,
        v.abweichung_l_100km,
        v.abweichung_prozent,
        v.min_segment,
        v.max_segment,
        v.preis_je_liter_cent,
        k.kosten,
    )


def test_p24_gesamtverbrauch_min_max_und_kosten_bleiben_r5():
    def letzte():
        return tankung("2030-05-01", 2200, 36_000, 6500, anzeige="6.5", id="e")

    mit = [_a(), _b(fuellstand=60), _c(), letzte()]
    ohne = [_a(), _b(), _c(), letzte()]
    assert _r5(_lauf(mit)) == _r5(_lauf(ohne))


@pytest.mark.parametrize(
    "merker",
    ["anzeige_geschaetzt", "km_geschaetzt", "tankinhalt_geschaetzt", "reset"],
)
@pytest.mark.parametrize("weitere", [{"fuellstand": 60}, {"voll": True}])
def test_p24_a8_merker_aendern_die_zwischenstuecke_nicht(merker, weitere):
    ohne = [_a(), _b(**weitere), _c()]
    mit = [_a(), _b(merker=(merker,), **weitere), _c()]
    assert _stuecke(mit) == _stuecke(ohne)


# ------------------------------------------------------------- Eigenschaften
def _zufall(seed: int, mit_fuellstand: bool):
    zufall = random.Random(seed)
    km = 1000
    liste = [tankung("2030-02-01", km, zufall.randint(20, 50) * 1000, 6000, id="t0")]
    for n in range(1, zufall.randint(3, 9)):
        km += zufall.randint(100, 700)
        voll = zufall.random() < 0.5
        stand = None
        if mit_fuellstand and not voll and zufall.random() < 0.7:
            stand = zufall.randint(1, 100)
        liste.append(
            tankung(
                f"2030-03-{n + 1:02d}",
                km,
                zufall.randint(5, 45) * 1000,
                5000,
                voll=voll,
                fuellstand=stand,
                id=f"t{n}",
            )
        )
    return liste


@pytest.mark.parametrize("seed", range(25))
def test_p24_ohne_fuellstand_entsprechen_zwischenstuecke_den_segmenten_nach_r5(seed):
    k = _lauf(_zufall(seed, mit_fuellstand=False))
    nach_r5 = {(s.start_id, s.ende_id, s.km, s.menge_ml) for s in k.verbrauch.segmente}
    neu = {
        (z.start_id, z.ende_id, z.km, z.liter_ml)
        for z in k.verbrauch.zwischenstuecke
        if z.ausgeschlossen is None
    }
    assert nach_r5 <= neu
    assert not any(z.aus_fuellstand for z in k.verbrauch.zwischenstuecke)


@pytest.mark.parametrize("seed", range(25))
def test_p24_summe_der_liter_ist_start_minus_ende_plus_mengen(seed):
    liste = _zufall(seed, mit_fuellstand=True)

    def t_nach(t):
        return TANK if t.voll else TANK * t.fuellstand_prozent // 100

    punkte = [i for i, t in enumerate(liste) if t.voll or t.fuellstand_prozent]
    erwartet = []
    for a, b in zip(punkte, punkte[1:], strict=False):
        mengen = sum(t.menge_ml for t in liste[a + 1 : b + 1])
        erwartet.append(
            (
                liste[a].id,
                liste[b].id,
                liste[b].km - liste[a].km,
                t_nach(liste[a]) - t_nach(liste[b]) + mengen,
            )
        )
    k = _lauf(liste)
    echt = [
        (z.start_id, z.ende_id, z.km, z.liter_ml) for z in k.verbrauch.zwischenstuecke
    ]
    assert echt == erwartet
    for z in k.verbrauch.zwischenstuecke:
        assert (z.ausgeschlossen is not None) == (z.liter_ml <= 0 or z.km <= 0)


# ------------------------------------------------------- Grenzwerte und Liste
def test_p24_teilbetankung_mit_fuellstand_vor_der_referenz_beginnt_kein_stueck():
    vorweg = tankung("2030-01-15", 900, 10_000, 1800, voll=False, fuellstand=40, id="v")
    assert _stuecke([vorweg, _a(), _c()]) == [("a", "c", 600, 25_000, False, None)]


def _grenze(menge_b, km_b=1400):
    """Stück a → b: 10 000 - 20 000 + menge_b Milliliter."""
    erste = tankung("2030-01-15", 900, 40_000, 7000, id="f")
    a = tankung("2030-02-01", 1000, 5_000, 900, voll=False, fuellstand=20, id="a")
    b = tankung("2030-03-01", km_b, menge_b, 1800, voll=False, fuellstand=40, id="b")
    return _lauf([erste, a, b]).verbrauch.zwischenstuecke[1]


@pytest.mark.parametrize(
    ("menge_b", "km_b", "liter", "grund"),
    [
        (10_000, 1400, 0, "liter_nicht_positiv"),
        (10_001, 1400, 1, None),
        (20_000, 1001, 10_000, None),
    ],
)
def test_p24_grenzwerte_der_ausschluesse(menge_b, km_b, liter, grund):
    z = _grenze(menge_b, km_b)
    assert (z.liter_ml, z.ausgeschlossen) == (liter, grund)
    assert (z.l_100km is None) == (grund is not None)


def _zeilen(liste):
    fz = fahrzeug(tankvolumen_ml=TANK)
    fall = daten([besitz(beginn="2030-01-01", km_beginn=0)], liste, fz=fz)
    return [
        (z.tankung_id, z.l_100km, z.aus_fuellstand, z.ausgeschlossen)
        for z in kz.tankungsliste(fall, HEUTE)
    ]


def test_p24_tankungsliste_kennzeichnet_werte_aus_fuellstand():
    zeilen = _zeilen([_a(), _b(fuellstand=60), _c()])
    # Zeile c zeigt den Wert Volltank zu Volltank: 45 000 ml auf 600 km
    assert zeilen == [
        ("a", None, False, None),
        ("b", Decimal("13.333333"), True, None),
        ("c", Decimal("7.500000"), False, None),
    ]
    assert [type(z[2]) for z in zeilen] == [bool, bool, bool]


def test_p24_tankungsliste_nennt_den_grund_des_ausschlusses():
    b = tankung("2030-03-01", 1000, 20_000, 3500, voll=False, fuellstand=60, id="b")
    assert _zeilen([_a(), b])[1] == ("b", None, True, "km_nicht_positiv")
