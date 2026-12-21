"""AP2 Wertverlust (R4, E2, G5) über `kennzahlen.kennzahlen`."""

from __future__ import annotations

from datetime import datetime

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz

from .bausteine import (
    UTC,
    besitz,
    codes,
    d,
    daten,
    hinweis_paare,
    kauf,
    posten,
    restwert,
)

# `kauf()` ohne Angaben: Kauf am 01.01.2030 für 30.000 €.


def wv(besitze, restwerte=(), heute="2032-01-01", stichtag=None, kp=()):
    k = kz.kennzahlen(
        daten(besitze, (), kp, restwerte),
        d(heute),
        None if stichtag is None else d(stichtag),
    )
    return k


def test_beispiel_geometrische_fortschreibung():
    """Kauf 01.01.2030 für 30.000 €, Messpunkt 01.01.2031 mit 24.000 €, Stichtag 01.01.2032
    → 24.000 € × 0,8 = 19.200,00 €."""
    k = wv([kauf()], [restwert("2031-01-01", 2_400_000)])
    w = k.kosten.wertverlust
    assert w.restwert_cent == 1_920_000
    assert w.wertverlust_cent == 1_080_000
    assert w.schaetzung is True
    assert type(w.restwert_cent) is int
    assert type(w.wertverlust_cent) is int


def test_fortschreibung_mit_gebrochenem_exponenten():
    """1.600.000 × 0,8^(182/365) = 1.431.521,02 Cent."""
    k = wv(
        [kauf(kaufpreis_cent=2_000_000)],
        [restwert("2031-01-01", 1_600_000)],
        heute="2031-07-02",
    )
    assert k.kosten.wertverlust.restwert_cent == 1_431_521
    assert k.kosten.wertverlust.wertverlust_cent == 568_479


def test_fortschreibung_rate_seit_kauf_nicht_seit_vorletztem_punkt():
    """Messpunkte 01.07.2030 (27.000 €) und 01.01.2031 (25.000 €); Rate 25/30 über 365 Tage,
    Stichtag 15.03.2032 (439 Tage nach dem letzten Punkt) → 20.077,31 €."""
    k = wv(
        [kauf()],
        [restwert("2030-07-01", 2_700_000), restwert("2031-01-01", 2_500_000)],
        heute="2032-03-15",
    )
    assert k.kosten.wertverlust.restwert_cent == 2_007_731


def test_lineare_interpolation_zwischen_messpunkten():
    rw = [restwert("2030-07-01", 2_700_000), restwert("2031-01-01", 2_500_000)]
    k = wv([kauf()], rw, heute="2030-10-01")
    # 27.000 € − 2.000 € × 92 / 184
    assert k.kosten.wertverlust.restwert_cent == 2_600_000
    assert k.kosten.wertverlust.wertverlust_cent == 400_000


def test_lineare_interpolation_ab_kauf():
    rw = [restwert("2030-07-01", 2_700_000)]
    k = wv([kauf()], rw, heute="2030-03-01")
    # 30.000 € − 3.000 € × 59 / 181 = 29.022,099… €
    assert k.kosten.wertverlust.restwert_cent == 2_902_210
    assert k.kosten.wertverlust.wertverlust_cent == 97_790


def test_spaetere_messpunkte_gehen_ein():
    """Bester Wissensstand: Messpunkt nach dem Stichtag wird zur Interpolation genutzt."""
    k = wv(
        [kauf()],
        [restwert("2031-01-01", 2_400_000)],
        heute="2032-01-01",
        stichtag="2030-07-02",
    )
    # 30.000 € − 6.000 € × 182 / 365 = 27.008,2191… €
    assert k.kosten.wertverlust.restwert_cent == 2_700_822
    assert k.kosten.wertverlust.wertverlust_cent == 299_178


def test_am_messpunkt_genau_dessen_wert():
    k = wv([kauf()], [restwert("2031-01-01", 2_400_000)], heute="2031-01-01")
    assert k.kosten.wertverlust.restwert_cent == 2_400_000


def test_am_kauftag_kein_wertverlust():
    k = wv([kauf()], [restwert("2031-01-01", 2_400_000)], heute="2030-01-01")
    assert k.kosten.wertverlust.restwert_cent == 3_000_000
    assert k.kosten.wertverlust.wertverlust_cent == 0


def test_ohne_messpunkt_restwert_gleich_kaufpreis():
    k = wv([kauf()])
    assert k.kosten.wertverlust.restwert_cent == 3_000_000
    assert k.kosten.wertverlust.wertverlust_cent == 0
    assert "restwert_fehlt" in codes(k.hinweise)


def test_mit_messpunkt_kein_restwert_fehlt():
    k = wv([kauf()], [restwert("2031-01-01", 2_400_000)])
    assert "restwert_fehlt" not in codes(k.hinweise)


# ---------------------------------------------------------------- Wertsteigerung
def test_messpunkt_ueber_kaufpreis_negativer_wertverlust():
    k = wv([kauf()], [restwert("2031-01-01", 3_100_000)], heute="2031-01-01")
    assert k.kosten.wertverlust.restwert_cent == 3_100_000
    assert k.kosten.wertverlust.wertverlust_cent == -100_000


def test_keine_fortschreibung_einer_steigerung():
    k = wv([kauf()], [restwert("2031-01-01", 3_100_000)], heute="2033-06-30")
    assert k.kosten.wertverlust.restwert_cent == 3_100_000
    assert k.kosten.wertverlust.wertverlust_cent == -100_000


def test_messpunkt_gleich_kaufpreis_konstant():
    k = wv([kauf()], [restwert("2031-01-01", 3_000_000)], heute="2033-06-30")
    assert k.kosten.wertverlust.restwert_cent == 3_000_000


def test_steigung_zwischen_messpunkten_dann_konstant():
    """Erst Verlust, dann Steigerung über dem vorherigen Punkt; letzter Punkt unter dem
    Kaufpreis → Verlust wird fortgeschrieben (Rate seit Kauf 24/30)."""
    rw = [restwert("2030-07-02", 2_000_000), restwert("2031-01-01", 2_400_000)]
    zwischen = wv([kauf()], rw, heute="2030-10-01")
    # 20.000 € + 4.000 € × 91 / 183 = 21.989,07… €
    assert zwischen.kosten.wertverlust.restwert_cent == 2_198_907
    danach = wv([kauf()], rw, heute="2032-01-01")
    assert danach.kosten.wertverlust.restwert_cent == 1_920_000


def test_restwert_null_bleibt_null():
    k = wv([kauf()], [restwert("2031-01-01", 0)], heute="2033-01-01")
    assert k.kosten.wertverlust.restwert_cent == 0
    assert k.kosten.wertverlust.wertverlust_cent == 3_000_000


def test_kaufpreis_null_konstant():
    k = wv(
        [kauf(kaufpreis_cent=0)], [restwert("2031-01-01", 50_000)], heute="2033-01-01"
    )
    assert k.kosten.wertverlust.restwert_cent == 50_000
    assert k.kosten.wertverlust.wertverlust_cent == -50_000


# ---------------------------------------------------------- Übergangene Punkte
@pytest.mark.parametrize("datum", ["2030-01-01", "2029-12-31"])
def test_messpunkt_am_oder_vor_beginn_uebergangen(datum):
    r = restwert(datum, 1_000_000)
    k = wv([kauf()], [r])
    assert k.kosten.wertverlust.restwert_cent == 3_000_000
    assert ("restwert_ignoriert", r.id) in hinweis_paare(k.hinweise)
    assert "restwert_fehlt" in codes(k.hinweise)


def test_gueltige_messpunkte_ohne_ignoriert():
    k = wv([kauf()], [restwert("2031-01-01", 2_400_000)])
    assert "restwert_ignoriert" not in codes(k.hinweise)


def test_doppelter_messpunkt_juengster_erfasster_gilt():
    frueh = restwert(
        "2031-01-01", 2_100_000, erstellt_am=datetime(2031, 1, 2, 9, 0, tzinfo=UTC)
    )
    spaet = restwert(
        "2031-01-01", 2_400_000, erstellt_am=datetime(2031, 1, 5, 9, 0, tzinfo=UTC)
    )
    for reihenfolge in ([frueh, spaet], [spaet, frueh]):
        k = wv([kauf()], reihenfolge)
        assert k.kosten.wertverlust.restwert_cent == 1_920_000
        assert "restwert_doppelt" in codes(k.hinweise)


def test_ohne_doppelten_messpunkt_kein_hinweis():
    rw = [restwert("2031-01-01", 2_400_000), restwert("2031-01-02", 2_390_000)]
    assert "restwert_doppelt" not in codes(wv([kauf()], rw).hinweise)


# ------------------------------------------------------------------ Veraltet
def test_restwert_genau_zwoelf_monate_alt_nicht_veraltet():
    k = wv([kauf()], [restwert("2031-01-01", 2_400_000)], heute="2032-01-01")
    assert "restwert_veraltet" not in codes(k.hinweise)


def test_restwert_aelter_als_zwoelf_monate_veraltet():
    k = wv([kauf()], [restwert("2031-01-01", 2_400_000)], heute="2032-01-02")
    assert "restwert_veraltet" in codes(k.hinweise)


def test_restwert_veraltet_mit_monatsende():
    """31.03.2031 − 12 Monate = 31.03.2030; Messpunkt 30.03.2030 liegt davor."""
    rw = [restwert("2030-03-30", 2_900_000)]
    assert "restwert_veraltet" in codes(wv([kauf()], rw, heute="2031-03-31").hinweise)
    rw = [restwert("2030-03-31", 2_900_000)]
    k = wv([kauf()], rw, heute="2031-03-31")
    assert "restwert_veraltet" not in codes(k.hinweise)


def test_ohne_messpunkt_nicht_veraltet():
    """Ohne Messpunkt gilt `restwert_fehlt`, nicht `restwert_veraltet`."""
    k = wv([kauf()], heute="2035-01-01")
    assert "restwert_veraltet" not in codes(k.hinweise)


# ------------------------------------------------------------ Verkauf (G5)
def test_verkauf_ersetzt_schaetzung():
    b = kauf(kaufpreis_cent=3_000_000, ende="2031-06-30", verkaufspreis_cent=2_200_000)
    k = wv([b], [restwert("2031-01-01", 2_400_000)], heute="2032-01-01")
    assert k.beendet is True
    assert k.stichtag == d("2031-06-30")
    w = k.kosten.wertverlust
    assert (w.restwert_cent, w.wertverlust_cent) == (2_200_000, 800_000)
    assert w.schaetzung is False
    assert "verkaufspreis_fehlt" not in codes(k.hinweise)


def test_verkauf_ueber_kaufpreis():
    b = kauf(kaufpreis_cent=3_000_000, ende="2031-06-30", verkaufspreis_cent=3_050_000)
    w = wv([b], heute="2032-01-01").kosten.wertverlust
    assert (w.wertverlust_cent, w.schaetzung) == (-50_000, False)


def test_p24_verkauf_am_kauftag_zaehlt_der_verkaufspreis():
    b = kauf(kaufpreis_cent=3_000_000, ende="2030-01-01", verkaufspreis_cent=2_800_000)
    w = wv([b]).kosten.wertverlust
    assert (w.restwert_cent, w.wertverlust_cent) == (2_800_000, 200_000)


def test_verkauf_messpunkt_nach_ende_uebergangen():
    b = kauf(kaufpreis_cent=3_000_000, ende="2031-06-30", verkaufspreis_cent=2_200_000)
    nach = restwert("2031-12-01", 1_000_000)
    k = wv([b], [restwert("2031-01-01", 2_400_000), nach], heute="2032-01-01")
    assert ("restwert_ignoriert", nach.id) in hinweis_paare(k.hinweise)
    assert k.kosten.wertverlust.restwert_cent == 2_200_000


def test_verkauf_ohne_verkaufspreis_kurve():
    b = kauf(kaufpreis_cent=3_000_000, ende="2032-01-01")
    k = wv([b], [restwert("2031-01-01", 2_400_000)], heute="2032-06-30")
    assert k.stichtag == d("2032-01-01")
    assert "verkaufspreis_fehlt" in codes(k.hinweise)
    w = k.kosten.wertverlust
    assert (w.restwert_cent, w.wertverlust_cent) == (1_920_000, 1_080_000)
    assert w.schaetzung is True


def test_beendet_nie_veraltet():
    b = kauf(kaufpreis_cent=3_000_000, ende="2033-06-30")
    k = wv([b], [restwert("2031-01-01", 2_400_000)], heute="2034-01-01")
    assert "restwert_veraltet" not in codes(k.hinweise)


def test_geplantes_ende_ist_kein_verkauf():
    b = kauf(
        kaufpreis_cent=3_000_000,
        ende="2031-06-30",
        ende_geplant=True,
        verkaufspreis_cent=2_200_000,
    )
    k = wv([b], [restwert("2031-01-01", 2_400_000)], heute="2032-01-01")
    assert k.beendet is False
    assert k.kosten.wertverlust.restwert_cent == 1_920_000
    assert k.kosten.wertverlust.schaetzung is True
    assert "verkaufspreis_fehlt" not in codes(k.hinweise)


def test_offener_besitz_ohne_verkaufspreis_kein_hinweis():
    k = wv([kauf()], [restwert("2031-01-01", 2_400_000)])
    assert "verkaufspreis_fehlt" not in codes(k.hinweise)


def test_verkauf_periodisierte_posten_und_erstattung_nach_ende():
    """G5/R3: Bei Verkauf zählen periodisierte Posten voll, Erstattungen nach dem Verkauf
    zählen zum verkauften Fahrzeug."""
    b = kauf(kaufpreis_cent=3_000_000, ende="2031-06-30", verkaufspreis_cent=2_200_000)
    kp = [
        posten("2031-01-01", "versicherung", 36500, von="2031-01-01", bis="2031-12-31"),
        posten("2031-08-15", "versicherung", -18000),  # Rückerstattung nach Verkauf
        posten("2031-01-10", "behoerde", 12000, von="2031-01-10", bis="2032-01-09"),
    ]
    k = wv([b], kp=kp, heute="2032-01-01")
    vers = k.kosten.kategorien["versicherung"]
    assert (vers.gezahlt_cent, vers.angerechnet_cent) == (18500, 18500)
    beh = k.kosten.kategorien["behoerde"]
    assert (beh.gezahlt_cent, beh.angerechnet_cent) == (12000, 12000)
    assert k.kosten.unterhalt_cent == 18500 + 12000 + 800_000


def test_beendeter_besitz_mit_stichtag_danach():
    b = kauf(kaufpreis_cent=3_000_000, ende="2031-06-30", verkaufspreis_cent=2_200_000)
    k = wv([b], heute="2033-01-01", stichtag="2032-01-01")
    assert k.stichtag == d("2031-06-30")
    assert k.kosten.wertverlust.wertverlust_cent == 800_000


# ---------------------------------------------------------- Andere Besitzarten
@pytest.mark.parametrize(
    ("art", "km_modell", "nachzahlung"),
    [
        ("leasing_miete", "staffel", True),
        ("leasing_miete", "satz", True),
        ("leasing_miete", None, False),
        ("dienstwagen", None, False),
    ],
)
def test_andere_besitzarten(art, km_modell, nachzahlung):
    b = besitz(art=art, km_modell=km_modell)
    k = wv([b], kp=[posten("2030-02-01", "wartung", 10_000)])
    w = k.kosten.wertverlust
    assert w.restwert_cent is None
    assert w.wertverlust_cent is None
    assert w.schaetzung is None
    assert k.kosten.unterhalt_cent == 10_000
    assert k.kosten.unterhalt_ohne_wertverlust_cent == 10_000
    assert ("nachzahlung_nicht_berechnet" in codes(k.hinweise)) is nachzahlung
    assert not codes(k.hinweise) & {
        "restwert_fehlt",
        "restwert_veraltet",
        "restwert_ignoriert",
        "verkaufspreis_fehlt",
    }


def test_kauf_ohne_nachzahlungshinweis():
    assert "nachzahlung_nicht_berechnet" not in codes(wv([kauf()]).hinweise)


def test_unterhalt_mit_wertverlust():
    k = wv(
        [kauf()],
        [restwert("2031-01-01", 2_400_000)],
        kp=[posten("2030-02-01", "wartung", 10_000)],
    )
    assert k.kosten.unterhalt_cent == 10_000 + 1_080_000
    assert k.kosten.unterhalt_ohne_wertverlust_cent == 10_000
    assert k.kosten.gesamt_cent == 1_090_000
    assert k.kosten.gesamt_ohne_wertverlust_cent == 10_000
