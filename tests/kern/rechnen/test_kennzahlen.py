"""AP2 `kennzahlen.kennzahlen` (G1): Stichtag, maßgeblicher Besitz, Zuordnung der Belege,
Hinweise."""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz
from custom_components.car_cost_pilot.kern.rechnen import typen
from custom_components.car_cost_pilot.kern.rechnen.typen import UngueltigeEingabe

from .bausteine import (
    besitz,
    d,
    daten,
    fahrzeug,
    kauf,
    posten,
    restwert,
    tankung,
)


def zwei_besitze():
    """Besitz 1: 01.01.–31.12.2030 (verkauft); Besitz 2 ab 01.06.2031 (Rückkauf)."""
    b1 = kauf(
        beginn="2030-01-01",
        kaufpreis_cent=2_000_000,
        ende="2030-12-31",
        verkaufspreis_cent=1_700_000,
        id="bz-eins",
    )
    b2 = besitz(beginn="2031-06-01", km_beginn=30_000, id="bz-zwei")
    kp = [
        posten("2029-11-01", "wartung", 10_000),  # Vorbesitzer: zählt nirgends
        posten("2030-05-01", "wartung", 20_000, km=15_000),  # Besitz 1
        posten("2031-02-01", "versicherung", -4_000),  # nach Ende Besitz 1: Besitz 1
        posten("2031-06-01", "wartung", 30_000),  # Besitz 2
        posten(
            "2031-07-01", "versicherung", 50_000, von="2031-07-01", bis="2032-06-30"
        ),
    ]
    tk = [
        tankung("2030-06-01", 16_000, 40_000, 7000),
        tankung("2031-06-15", 30_500, 40_000, 7500),
    ]
    return daten([b2, b1], tk, kp, fz=fahrzeug(id="fz-zwei"))


def test_ohne_stichtag_aktiver_besitz_heute():
    k = kz.kennzahlen(zwei_besitze(), d("2031-07-15"))
    assert k.besitz_id == "bz-zwei"
    assert k.fahrzeug_id == "fz-zwei"
    assert k.stichtag == d("2031-07-15")
    assert k.beendet is False
    assert k.kosten.kategorien["wartung"].gezahlt_cent == 30_000
    assert k.kosten.kategorien["tanken"].gezahlt_cent == 7_500
    assert k.km.km_beginn == 30_000


def test_ohne_stichtag_beendeter_besitz():
    k = kz.kennzahlen(zwei_besitze(), d("2031-03-01"))
    assert k.besitz_id == "bz-eins"
    assert k.stichtag == d("2030-12-31")
    assert k.beendet is True
    assert k.kosten.kategorien["wartung"].gezahlt_cent == 20_000
    assert k.kosten.kategorien["versicherung"].gezahlt_cent == -4_000
    assert k.kosten.kategorien["tanken"].gezahlt_cent == 7_000
    assert k.kosten.wertverlust.wertverlust_cent == 300_000
    assert k.zeit.besitztage == 365


def test_beendeter_besitz_zaehlt_alle_zugeordneten_belege():
    """Ist der Besitz zum Stichtag beendet, zählen alle zugeordneten Belege voll, auch die
    Erstattung vom 01.02.2031."""
    k = kz.kennzahlen(zwei_besitze(), d("2031-01-15"))
    assert k.besitz_id == "bz-eins"
    assert k.kosten.kategorien["versicherung"].gezahlt_cent == -4_000


def test_mit_stichtag_innerhalb_besitz_eins():
    k = kz.kennzahlen(zwei_besitze(), d("2031-07-15"), d("2030-05-31"))
    assert k.besitz_id == "bz-eins"
    assert k.stichtag == d("2030-05-31")
    assert k.beendet is False
    assert k.kosten.kategorien["wartung"].gezahlt_cent == 20_000
    assert k.kosten.kategorien["versicherung"].gezahlt_cent == 0
    assert k.kosten.kategorien["tanken"].gezahlt_cent == 0


def test_mit_stichtag_nach_ende_gilt_ende():
    k = kz.kennzahlen(zwei_besitze(), d("2031-07-15"), d("2031-03-01"))
    assert k.besitz_id == "bz-eins"
    assert k.stichtag == d("2030-12-31")
    assert k.beendet is True


def test_mit_stichtag_gleich_heute():
    k = kz.kennzahlen(zwei_besitze(), d("2031-07-15"), d("2031-07-15"))
    assert k.besitz_id == "bz-zwei"
    assert k.stichtag == d("2031-07-15")


def test_stichtag_in_der_zukunft_abgelehnt():
    with pytest.raises(UngueltigeEingabe):
        kz.kennzahlen(zwei_besitze(), d("2031-07-15"), d("2031-07-16"))


def test_stichtag_vor_erstem_beginn_abgelehnt():
    with pytest.raises(UngueltigeEingabe):
        kz.kennzahlen(zwei_besitze(), d("2031-07-15"), d("2029-12-31"))


def test_stichtag_am_ersten_beginn():
    k = kz.kennzahlen(zwei_besitze(), d("2031-07-15"), d("2030-01-01"))
    assert k.besitz_id == "bz-eins"
    assert k.zeit.besitztage == 1


def test_ohne_besitz_abgelehnt():
    with pytest.raises(UngueltigeEingabe):
        kz.kennzahlen(daten([]), d("2031-07-15"))


def test_nur_kuenftiger_besitz_abgelehnt():
    with pytest.raises(UngueltigeEingabe):
        kz.kennzahlen(daten([besitz(beginn="2032-01-01")]), d("2031-07-15"))


def test_ende_in_der_zukunft_nicht_beendet():
    b = besitz(beginn="2030-01-01", ende="2031-12-31")
    k = kz.kennzahlen(daten([b]), d("2031-07-15"))
    assert k.beendet is False
    assert k.stichtag == d("2031-07-15")


def test_ende_am_heutigen_tag_beendet():
    b = besitz(beginn="2030-01-01", ende="2031-07-15")
    k = kz.kennzahlen(daten([b]), d("2031-07-15"))
    assert k.beendet is True
    assert k.stichtag == d("2031-07-15")


def test_geplantes_ende_in_der_vergangenheit_nicht_beendet():
    b = besitz(beginn="2030-01-01", ende="2031-06-30", ende_geplant=True)
    k = kz.kennzahlen(daten([b]), d("2031-07-15"))
    assert k.beendet is False
    assert k.stichtag == d("2031-07-15")


def test_beendet_funktion():
    beendet = kz.beendet
    fest = besitz(beginn="2030-01-01", ende="2030-12-31")
    geplant = besitz(beginn="2030-01-01", ende="2030-12-31", ende_geplant=True)
    offen = besitz(beginn="2030-01-01")
    assert beendet(fest, d("2030-12-31")) is True
    assert beendet(fest, d("2031-01-01")) is True
    assert beendet(fest, d("2030-12-30")) is False
    assert beendet(geplant, d("2031-01-01")) is False
    assert beendet(offen, d("2040-01-01")) is False


@pytest.mark.parametrize(
    ("heute", "wartung"), [("2031-03-01", 20_000), ("2031-07-15", 30_000)]
)
def test_vorbesitzer_posten_zaehlen_in_keinem_besitz(heute, wartung):
    k = kz.kennzahlen(zwei_besitze(), d(heute))
    assert k.kosten.kategorien["wartung"].gezahlt_cent == wartung


def test_belege_des_spaeteren_besitzes_gehoeren_nicht_zum_frueheren():
    k = kz.kennzahlen(zwei_besitze(), d("2031-07-15"), d("2031-03-01"))
    assert k.kosten.kategorien["versicherung"].gezahlt_cent == -4_000
    assert k.kosten.kategorien["tanken"].gezahlt_cent == 7_000


def test_restwert_nach_ende_des_frueheren_besitzes_uebergangen():
    b1 = kauf(beginn="2030-01-01", kaufpreis_cent=2_000_000, ende="2030-12-31")
    b2 = besitz(beginn="2031-06-01", km_beginn=30_000)
    rw = [restwert("2030-07-02", 1_800_000), restwert("2031-09-01", 500_000)]
    k = kz.kennzahlen(daten([b1, b2], restwerte=rw), d("2031-03-01"))
    # Kurve 2,0 Mio. → 1,8 Mio. (182 Tage), danach Rate 0,9 über 182 Tage; Ende 31.12.2030
    # liegt 182 Tage nach dem Messpunkt → 1,8 Mio. × 0,9 = 1,62 Mio.
    assert k.kosten.wertverlust.restwert_cent == 1_620_000


@pytest.mark.parametrize("datum", ["2031-06-01", "2031-09-01"])
def test_p24_restwert_ab_beginn_des_naechsten_besitzes_zaehlt_nicht(datum):
    b1 = kauf(beginn="2030-01-01", kaufpreis_cent=2_000_000)
    b2 = besitz(beginn="2031-06-01", km_beginn=30_000)
    frueher = restwert("2030-07-02", 1_800_000)

    def wert(restwerte):
        fall = daten([b1, b2], restwerte=restwerte)
        return kz.kennzahlen(fall, d("2031-03-01")).kosten.wertverlust.restwert_cent

    assert wert([frueher, restwert(datum, 500_000)]) == wert([frueher])


def test_kennzahlen_typ_und_felder():
    k = kz.kennzahlen(zwei_besitze(), d("2031-07-15"))
    assert isinstance(k, typen.Kennzahlen)
    for feld in (
        "fahrzeug_id",
        "besitz_id",
        "stichtag",
        "beendet",
        "zeit",
        "km",
        "kosten",
        "verbrauch",
        "hinweise",
    ):
        assert hasattr(k, feld)


# ------------------------------------------------------------------ Hinweise
def test_hinweise_ohne_doppelte_und_sortiert():
    b = kauf(beginn="2030-01-01", ende="2030-12-31")  # ohne Verkaufspreis
    tk = [
        tankung("2030-02-01", 12_000, 40_000, 7000, id="tk-b", voll=False),
        tankung("2030-02-02", 11_000, 40_000, 7000, id="tk-a", voll=False),
        tankung("2030-02-03", 10_900, 40_000, 7000, id="tk-c"),
    ]
    kp = [posten("2030-03-01", "einnahme", 100, id="kp-z")]
    k = kz.kennzahlen(daten([b], tk, kp), d("2031-01-01"))
    # Bezug von `restwert_fehlt` und `verkaufspreis_fehlt` legt AP2 nicht fest.
    assert [h.code for h in k.hinweise] == [
        "einnahme_positiv",
        "km_nicht_monoton",
        "km_nicht_monoton",
        "restwert_fehlt",
        "tankung_vor_referenz",
        "tankung_vor_referenz",
        "verkaufspreis_fehlt",
    ]
    mit_bezug = [
        (h.code, h.bezug_id)
        for h in k.hinweise
        if h.code not in ("restwert_fehlt", "verkaufspreis_fehlt")
    ]
    assert mit_bezug == [
        ("einnahme_positiv", "kp-z"),
        ("km_nicht_monoton", "tk-a"),
        ("km_nicht_monoton", "tk-c"),
        ("tankung_vor_referenz", "tk-a"),
        ("tankung_vor_referenz", "tk-b"),
    ]
    assert all(isinstance(h, typen.Hinweis) for h in k.hinweise)


def test_hinweise_doppelt_ausgeloest_nur_einmal():
    """Zwei Restwerte vor dem Beginn mit demselben Datum: je Bezug höchstens ein Hinweis."""
    b = kauf(beginn="2030-01-01")
    r1 = restwert("2029-06-01", 1_000_000)
    r2 = restwert("2029-06-01", 1_100_000)
    k = kz.kennzahlen(daten([b], restwerte=[r1, r2]), d("2030-06-01"))
    paare = [(h.code, h.bezug_id) for h in k.hinweise]
    assert len(paare) == len(set(paare))
    assert ("restwert_ignoriert", r1.id) in paare
    assert ("restwert_ignoriert", r2.id) in paare
    assert [c for c, _ in paare].count("restwert_fehlt") == 1


def test_hinweis_codes_feste_liste():
    assert set(typen.HINWEIS_CODES) == {
        "km_nicht_monoton",
        "restwert_fehlt",
        "restwert_veraltet",
        "restwert_ignoriert",
        "restwert_doppelt",
        "verkaufspreis_fehlt",
        "einnahme_positiv",
        "fremdwaehrung_abweichung",
        "segment_km_ungueltig",
        "tankung_vor_referenz",
        "nachzahlung_nicht_berechnet",
        "stromverbrauch_nicht_berechnet",
        "tankvolumen_fehlt",
    }


def test_hinweis_bezug_optional():
    h = typen.Hinweis("restwert_fehlt")
    assert h.bezug_id is None
    assert typen.Hinweis("km_nicht_monoton", "x").bezug_id == "x"


def test_hinweise_aendern_keine_rohdaten():
    data = zwei_besitze()
    vorher = repr(data)
    kz.kennzahlen(data, d("2031-07-15"))
    kz.kennzahlen(data, d("2031-03-01"))
    assert repr(data) == vorher


def test_eingabetypen_unveraenderlich():
    b = besitz()
    with pytest.raises(AttributeError):
        b.km_beginn = 5  # type: ignore[misc]
