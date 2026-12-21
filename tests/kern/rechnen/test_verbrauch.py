"""AP2 Verbrauch Kraftstoff (R5, G4) über `kennzahlen.kennzahlen`.

Referenzfall V (Stichtag 31.03.2030):
T0 Teilbetankung vor der Referenz, T1 Referenz (voll), T2 Teilbetankung, T3 voll
(Segment 1), T4 voll mit Merker „Anzeige geschätzt“ (Segment 2), T5 voll ohne Anzeige (Segment 3),
T6 voll (Segment 4), T7 Teilbetankung nach der letzten Volltankung.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz
from custom_components.car_cost_pilot.kern.rechnen import typen

from .bausteine import besitz, codes, d, daten, fahrzeug, hinweis_paare, tankung

HEUTE = d("2030-03-31")


def tankungen_v(merker=None):
    merker = merker or {"T4": ("anzeige_geschaetzt",)}
    angaben = [
        ("T0", "2030-01-02", 10_100, 30_000, 5000, False, None),
        ("T1", "2030-01-05", 10_200, 40_000, 7000, True, "6.0"),
        ("T2", "2030-01-20", 10_500, 20_000, 3500, False, None),
        ("T3", "2030-02-01", 10_800, 22_500, 4000, True, "7.5"),
        ("T4", "2030-02-20", 11_300, 30_000, 5400, True, "6.0"),
        ("T5", "2030-03-10", 11_800, 32_000, 5700, True, None),
        ("T6", "2030-03-25", 12_200, 26_000, 4600, True, "6.8"),
        ("T7", "2030-03-28", 12_300, 10_000, 1800, False, None),
    ]
    return [
        tankung(
            datum,
            km,
            ml,
            cent,
            voll=voll,
            anzeige=anzeige,
            merker=merker.get(name, ()),
            id=name,
        )
        for name, datum, km, ml, cent, voll, anzeige in angaben
    ]


def k_v(merker=None, fz=None, heute=HEUTE):
    b = besitz(beginn="2030-01-01", km_beginn=10_000)
    return kz.kennzahlen(daten([b], tankungen_v(merker), fz=fz), heute)


def test_segmente_referenzfall():
    v = k_v().verbrauch
    assert [
        (s.start_id, s.ende_id, s.km, s.menge_ml, s.betrag_cent) for s in v.segmente
    ] == [
        ("T1", "T3", 600, 42_500, 7500),
        ("T3", "T4", 500, 30_000, 5400),
        ("T4", "T5", 500, 32_000, 5700),
        ("T5", "T6", 400, 26_000, 4600),
    ]
    assert [s.l_100km for s in v.segmente] == [
        Decimal("7.083333"),
        Decimal("6.000000"),
        Decimal("6.400000"),
        Decimal("6.500000"),
    ]
    assert [s.anzeige for s in v.segmente] == [
        Decimal("7.5"),
        Decimal("6.0"),
        None,
        Decimal("6.8"),
    ]
    assert [s.gemerkt for s in v.segmente] == [False, True, False, False]


def test_segment_typ():
    erstes = k_v().verbrauch.segmente[0]
    assert erstes == typen.Segment(
        start_id="T1",
        ende_id="T3",
        km=600,
        menge_ml=42_500,
        betrag_cent=7500,
        l_100km=Decimal("7.083333"),
        anzeige=Decimal("7.5"),
        gemerkt=False,
    )


def test_beispiel_teilbetankung():
    """Referenz 10.000 km, Teil 20,000 L bei 10.300 km, voll 22,500 L bei 10.600 km."""
    tk = [
        tankung("2030-01-05", 10_000, 40_000, 7000, id="A"),
        tankung("2030-01-20", 10_300, 20_000, 3500, voll=False, id="B"),
        tankung("2030-02-01", 10_600, 22_500, 4000, id="C"),
    ]
    k = kz.kennzahlen(daten([besitz(km_beginn=9_900)], tk), HEUTE)
    (segment,) = k.verbrauch.segmente
    assert (segment.km, segment.menge_ml) == (600, 42_500)
    assert segment.l_100km == Decimal("7.083333")
    assert k.verbrauch.real_l_100km == Decimal("7.083333")


def test_realverbrauch_ueber_alle_gueltigen_segmente_auch_gemerkte():
    """(42.500 + 30.000 + 32.000 + 26.000) ml / (10 × 2.000 km) = 6,525 L/100 km."""
    assert k_v().verbrauch.real_l_100km == Decimal("6.525000")


def test_anzeige_vergleich():
    """Nur Segmente 1 und 4 (Anzeige vorhanden, ohne Merker), km-gewichtet."""
    v = k_v().verbrauch
    assert v.anzeige_l_100km == Decimal("7.220000")  # (7,5 × 600 + 6,8 × 400) / 1.000
    assert v.vergleich_real_l_100km == Decimal("6.850000")  # 68.500 / 10.000
    assert v.abweichung_l_100km == Decimal("0.370000")
    assert v.abweichung_prozent == Decimal("5.401460")  # 0,37 / 6,85 × 100


def test_min_max_ueber_alle_segmente_auch_gemerkte():
    v = k_v().verbrauch
    assert v.min_segment.ende_id == "T4"  # 6,0 trotz Merker
    assert v.max_segment.ende_id == "T3"  # 7,083333


def test_min_max_gleichstand_frueheres_segment():
    tk = [
        tankung("2030-01-05", 10_000, 40_000, 7000, id="A"),
        tankung("2030-01-20", 10_500, 30_000, 5000, id="B"),
        tankung("2030-02-05", 11_000, 30_000, 5000, id="C"),
    ]
    v = kz.kennzahlen(daten([besitz(km_beginn=9_900)], tk), HEUTE).verbrauch
    assert v.min_segment.ende_id == "B"
    assert v.max_segment.ende_id == "B"


def test_durchschnittspreis_je_liter():
    """370,00 € / 210,5 L über alle Tankungen bis zum Stichtag = 175,771971 Cent/L."""
    assert k_v().verbrauch.preis_je_liter_cent == Decimal("175.771971")


def test_tankung_vor_referenz():
    k = k_v()
    assert ("tankung_vor_referenz", "T0") in hinweis_paare(k.hinweise)
    vor_referenz = {h.bezug_id for h in k.hinweise if h.code == "tankung_vor_referenz"}
    assert vor_referenz == {"T0"}
    # in die Kosten geht sie trotzdem ein
    assert k.kosten.kategorien["tanken"].gezahlt_cent == 37_000


def test_ohne_tankung_vor_referenz_kein_hinweis():
    tk = [t for t in tankungen_v() if t.id != "T0"]
    k = kz.kennzahlen(daten([besitz()], tk), HEUTE)
    assert "tankung_vor_referenz" not in codes(k.hinweise)


def test_teilbetankung_nach_letzter_volltankung_kein_segment():
    v = k_v().verbrauch
    assert all(s.ende_id != "T7" for s in v.segmente)
    assert len(v.segmente) == 4


# ------------------------------------------------------------------ Merker (G4)
ALLE_MERKER = ("anzeige_geschaetzt", "km_geschaetzt", "tankinhalt_geschaetzt", "reset")
OHNE = {"T9": ()}


def test_merker_aendern_keine_summen_und_kein_min_max():
    ohne = k_v(merker=OHNE)
    mit = k_v(merker={f"T{n}": ALLE_MERKER for n in range(8)})
    assert mit.kosten == ohne.kosten
    assert mit.verbrauch.real_l_100km == ohne.verbrauch.real_l_100km
    assert mit.verbrauch.preis_je_liter_cent == ohne.verbrauch.preis_je_liter_cent
    assert [(s.km, s.menge_ml, s.betrag_cent) for s in mit.verbrauch.segmente] == [
        (s.km, s.menge_ml, s.betrag_cent) for s in ohne.verbrauch.segmente
    ]
    assert mit.verbrauch.min_segment.ende_id == "T4"
    assert mit.verbrauch.max_segment.ende_id == "T3"


@pytest.mark.parametrize("merker", ["km_geschaetzt", "tankinhalt_geschaetzt", "reset"])
def test_a8_uebrige_merker_ohne_wirkung_auf_den_vergleich(merker):
    v = k_v(merker={f"T{n}": (merker,) for n in range(8)}).verbrauch
    assert [s.gemerkt for s in v.segmente] == [False, False, False, False]
    assert v.anzeige_l_100km == Decimal("6.813333")
    assert v.abweichung_l_100km == Decimal("0.246667")


def test_merker_an_teilbetankung_markiert_ihr_segment():
    merker = {"T2": ("anzeige_geschaetzt",), "T4": ("anzeige_geschaetzt",)}
    v = k_v(merker=merker).verbrauch
    assert [s.gemerkt for s in v.segmente] == [True, True, False, False]
    # Vergleich nur noch über Segment 4: Anzeige 6,8, real 6,5
    assert v.anzeige_l_100km == Decimal("6.800000")
    assert v.vergleich_real_l_100km == Decimal("6.500000")
    assert v.abweichung_l_100km == Decimal("0.300000")
    assert v.abweichung_prozent == Decimal("4.615385")  # 0,3 / 6,5 × 100
    # Min/Max bleiben über alle Segmente
    assert v.min_segment.ende_id == "T4"
    assert v.max_segment.ende_id == "T3"
    assert v.real_l_100km == Decimal("6.525000")


def test_vergleich_ueber_mehrere_segmente_ohne_merker():
    """Ohne Merker: Segmente 1, 2 und 4 haben Anzeigewerte (Segment 3 nicht)."""
    v = k_v(merker=OHNE).verbrauch
    # Anzeige (7,5 × 600 + 6,0 × 500 + 6,8 × 400) / 1.500 = 10.220 / 1.500
    assert v.anzeige_l_100km == Decimal("6.813333")
    # real 98.500 ml / (10 × 1.500 km)
    assert v.vergleich_real_l_100km == Decimal("6.566667")
    assert v.abweichung_l_100km == Decimal("0.246667")
    assert v.abweichung_prozent == Decimal("3.756345")


def test_merker_an_volltankung_nur_fuer_abgeschlossenes_segment():
    """Merker an T3 markiert Segment 1 (T1→T3), nicht Segment 2 (T3→T4)."""
    v = k_v(merker={"T3": ("anzeige_geschaetzt",)}).verbrauch
    assert [s.gemerkt for s in v.segmente] == [True, False, False, False]


@pytest.mark.parametrize("name", ["T0", "T1", "T7"])
def test_merker_ausserhalb_der_segmente_ohne_wirkung(name):
    """Referenz, Teilbetankung davor und nach der letzten Volltankung."""
    v = k_v(merker={name: ("anzeige_geschaetzt",)}).verbrauch
    assert [s.gemerkt for s in v.segmente] == [False, False, False, False]


def test_alle_segmente_gemerkt():
    v = k_v(merker={f"T{n}": ("anzeige_geschaetzt",) for n in (3, 4, 5, 6)}).verbrauch
    assert v.real_l_100km == Decimal("6.525000")
    assert v.min_segment.ende_id == "T4"
    assert v.max_segment.ende_id == "T3"
    assert v.anzeige_l_100km is None
    assert v.vergleich_real_l_100km is None
    assert v.abweichung_l_100km is None
    assert v.abweichung_prozent is None


# -------------------------------------------------------------- Nachtrag A8
def _verbrauch(tankungen):
    return kz.kennzahlen(daten([besitz(km_beginn=0)], tankungen), HEUTE).verbrauch


def test_a8_abweichung_nach_kilometern_gewichtet():
    """100 km mit 2,0 und 900 km mit 0,2 Abweichung ergeben 0,38, nicht 1,1."""
    v = _verbrauch(
        [
            tankung("2030-01-05", 1000, 40_000, 7000, id="A"),
            tankung("2030-01-10", 1100, 5_000, 900, id="B", anzeige="7.0"),
            tankung("2030-02-01", 2000, 54_000, 9000, id="C", anzeige="6.2"),
        ]
    )
    assert v.anzeige_l_100km == Decimal("6.280000")
    assert v.vergleich_real_l_100km == Decimal("5.900000")
    assert v.abweichung_l_100km == Decimal("0.380000")
    assert v.abweichung_prozent == Decimal("6.440678")


def test_a8_segment_ohne_anzeige_wird_nicht_zusammengelegt():
    v = _verbrauch(
        [
            tankung("2030-01-05", 1000, 40_000, 7000, id="A"),
            tankung("2030-01-10", 1500, 45_000, 7900, id="B"),
            tankung("2030-02-01", 2000, 30_000, 5000, id="C", anzeige="6.5"),
        ]
    )
    assert v.vergleich_real_l_100km == Decimal("6.000000")
    assert v.abweichung_l_100km == Decimal("0.500000")


@pytest.mark.parametrize(("am_vollen", "erwartet"), [(None, None), ("6.5", "6.500000")])
def test_a8_anzeige_an_teilbetankung_wird_ignoriert(am_vollen, erwartet):
    v = _verbrauch(
        [
            tankung("2030-01-05", 1000, 40_000, 7000, id="A"),
            tankung(
                "2030-01-10", 1200, 10_000, 1800, id="B", voll=False, anzeige="9.9"
            ),
            tankung("2030-02-01", 1500, 20_000, 3500, id="C", anzeige=am_vollen),
        ]
    )
    assert v.anzeige_l_100km == (None if erwartet is None else Decimal(erwartet))
    assert v.real_l_100km == Decimal("6.000000")


# ------------------------------------------------------- Ungültige Segmente
def test_segment_ohne_strecke_ausgeschlossen():
    tk = [
        tankung("2030-01-05", 10_000, 40_000, 7000, id="A"),
        tankung("2030-01-06", 10_000, 5_000, 900, id="B", anzeige="9.9"),
        tankung("2030-01-20", 10_500, 30_000, 5000, id="C", anzeige="6.2"),
    ]
    k = kz.kennzahlen(daten([besitz(km_beginn=9_900)], tk), HEUTE)
    assert ("segment_km_ungueltig", "B") in hinweis_paare(k.hinweise)
    gueltig = [s.ende_id for s in k.verbrauch.segmente if s.km > 0]
    assert gueltig == ["C"]
    assert k.verbrauch.real_l_100km == Decimal("6.000000")
    assert k.verbrauch.anzeige_l_100km == Decimal("6.200000")
    assert k.verbrauch.min_segment.ende_id == "C"
    assert k.verbrauch.max_segment.ende_id == "C"


def test_segment_mit_negativer_strecke_ausgeschlossen():
    tk = [
        tankung("2030-01-05", 10_500, 40_000, 7000, id="A"),
        tankung("2030-01-06", 10_400, 5_000, 900, id="B"),
        tankung("2030-01-20", 10_900, 25_000, 4500, id="C"),
    ]
    k = kz.kennzahlen(daten([besitz(km_beginn=9_900)], tk), HEUTE)
    assert ("segment_km_ungueltig", "B") in hinweis_paare(k.hinweise)
    assert ("segment_km_ungueltig", "C") not in hinweis_paare(k.hinweise)
    assert k.verbrauch.real_l_100km == Decimal("5.000000")  # 25.000 / (10 × 500)


def test_gueltige_segmente_ohne_hinweis():
    assert "segment_km_ungueltig" not in codes(k_v().hinweise)


# ------------------------------------------------------- Sonderfälle
def test_ohne_tankungen():
    k = kz.kennzahlen(daten([besitz()]), HEUTE)
    v = k.verbrauch
    assert v.segmente == []
    assert v.real_l_100km is None
    assert v.preis_je_liter_cent is None
    assert v.min_segment is None
    assert v.anzeige_l_100km is None


def test_nur_referenz():
    tk = [tankung("2030-02-01", 10_500, 40_000, 7000)]
    k = kz.kennzahlen(daten([besitz()], tk), HEUTE)
    assert k.verbrauch.segmente == []
    assert k.verbrauch.real_l_100km is None
    assert k.verbrauch.preis_je_liter_cent == Decimal("175.000000")


def test_tankungen_nach_stichtag_nicht_im_verbrauch():
    v = k_v(heute=d("2030-03-15")).verbrauch
    assert [s.ende_id for s in v.segmente] == ["T3", "T4", "T5"]


def test_sortierung_nach_zeitpunkt_nicht_nach_eingabe():
    tk = list(reversed(tankungen_v()))
    k = kz.kennzahlen(daten([besitz()], tk), HEUTE)
    assert [s.ende_id for s in k.verbrauch.segmente] == ["T3", "T4", "T5", "T6"]


def test_sortierung_gleicher_zeitpunkt_nach_km():
    tk = [
        tankung("2030-01-05", 10_000, 40_000, 7000, id="Z"),
        tankung("2030-01-20", 10_600, 30_000, 5000, id="X"),
        tankung("2030-01-20", 10_300, 10_000, 1800, id="Y", voll=False),
    ]
    k = kz.kennzahlen(daten([besitz(km_beginn=9_900)], tk), HEUTE)
    (segment,) = k.verbrauch.segmente
    assert (segment.start_id, segment.ende_id, segment.menge_ml) == ("Z", "X", 40_000)


def test_sortierung_gleicher_zeitpunkt_und_km_nach_id():
    tk = [
        tankung("2030-01-05", 10_000, 40_000, 7000, id="A"),
        tankung("2030-01-20", 10_600, 30_000, 5000, id="C"),
        tankung("2030-01-20", 10_600, 10_000, 1800, id="B", voll=False),
    ]
    k = kz.kennzahlen(daten([besitz(km_beginn=9_900)], tk), HEUTE)
    (segment,) = k.verbrauch.segmente
    assert (segment.ende_id, segment.menge_ml) == ("C", 40_000)


def test_a8_bezug_der_anzeige_wirkt_nicht_mehr():
    mit = k_v(fz=fahrzeug(anzeige_bezug="reset"))
    assert mit.verbrauch == k_v().verbrauch
    assert "anzeige_bezug_reset" not in codes(mit.hinweise)


@pytest.mark.parametrize(
    ("antrieb", "kraftstoffart", "hinweis"),
    [
        ("elektro", "strom", True),
        ("phev", "benzin", True),
        ("verbrenner", "diesel", False),
        ("hev", "benzin", False),
    ],
)
def test_stromverbrauch_nicht_berechnet(antrieb, kraftstoffart, hinweis):
    fz = fahrzeug(antrieb=antrieb, kraftstoffart=kraftstoffart)
    tk = [] if antrieb == "elektro" else tankungen_v()
    k = kz.kennzahlen(daten([besitz()], tk, fz=fz), HEUTE)
    assert ("stromverbrauch_nicht_berechnet" in codes(k.hinweise)) is hinweis


def test_phev_kraftstoffverbrauch_wird_berechnet():
    fz = fahrzeug(antrieb="phev", kraftstoffart="benzin")
    k = kz.kennzahlen(daten([besitz()], tankungen_v(), fz=fz), HEUTE)
    assert k.verbrauch.real_l_100km == Decimal("6.525000")
