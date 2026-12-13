"""AP2 Kosten (R3, E1, G3, R10/E3) über `kennzahlen.kennzahlen`.

Referenzfall K: Leasing ab 01.01.2030 (10.000 km), Stichtag 31.03.2030 (90 Besitztage),
Kosten aller Kategorien, Periodisierung, Erstattungen, offene Posten. Sollwerte sind aus
den Rechenregeln hergeleitet (Herleitung in den Kommentaren).
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz
from custom_components.car_cost_pilot.kern.rechnen import typen

from .bausteine import (
    ALLE_KATEGORIEN,
    BLOECKE,
    KATEGORIEN,
    besitz,
    codes,
    d,
    daten,
    hinweis_paare,
    kauf,
    posten,
    restwert,
    tankung,
)

HEUTE = d("2030-03-31")


def fall_k():
    b = besitz(
        beginn="2030-01-01", km_beginn=10_000, ende="2032-12-31", ende_geplant=True
    )
    kp = [
        # 365,00 € für 2030 → 90/365 angerechnet = 90,00 €
        posten("2030-01-01", "versicherung", 36500, von="2030-01-01", bis="2030-12-31"),
        # 120,00 € für 10.01.2030–09.01.2031 → 81/365 → 26,63 €
        posten("2030-01-10", "behoerde", 12000, von="2030-01-10", bis="2031-01-09"),
        posten("2030-02-15", "wartung", 25050, km=11_000),
        posten("2030-03-31", "pflege", 1999),
        posten("2030-04-01", "sonstiges", 500),  # nach dem Stichtag
        posten(
            "2030-01-01", "leasing_miete", 29900, von="2030-01-01", bis="2030-01-31"
        ),
        posten(
            "2030-02-01", "leasing_miete", 29900, von="2030-02-01", bis="2030-02-28"
        ),
        posten(
            "2030-03-01", "leasing_miete", 29900, von="2030-03-01", bis="2030-03-31"
        ),
        posten("2030-03-15", "einnahme", -5000),
        posten("2030-03-20", "einnahme_energie", -1234),
        posten("2030-03-01", "versicherung", 10000, status="offen"),
        posten("2030-05-01", "wartung", 7000, status="offen"),
    ]
    tk = [
        tankung("2030-01-05", 10_300, 30_000, 5100),
        tankung("2030-02-10", 10_900, 40_000, 6800),
        tankung("2030-03-20", 11_500, 35_000, 6300),
    ]
    return daten([b], tk, kp)


@pytest.fixture
def k():
    return kz.kennzahlen(fall_k(), HEUTE)


ERWARTET_K = {
    "behoerde": (12000, 2663),
    "versicherung": (36500, 9000),
    "leasing_miete": (89700, 89700),
    "pflege": (1999, 1999),
    "wartung": (25050, 25050),
    "sonstiges": (0, 0),
    "dienstwagen": (0, 0),
    "einnahme": (-5000, -5000),
    "einnahme_energie": (-1234, -1234),
    "tanken": (18200, 18200),
}


def test_kategorien_gezahlt_und_angerechnet(k):
    assert set(k.kosten.kategorien) == set(ALLE_KATEGORIEN)
    for kategorie, (gezahlt, angerechnet) in ERWARTET_K.items():
        wert = k.kosten.kategorien[kategorie]
        assert (wert.gezahlt_cent, wert.angerechnet_cent) == (gezahlt, angerechnet), (
            kategorie
        )


def test_kategoriewert_typ(k):
    wert = k.kosten.kategorien["versicherung"]
    assert wert == typen.Kategoriewert(gezahlt_cent=36500, angerechnet_cent=9000)


def test_bloecke(k):
    kosten = k.kosten
    # 2663 + 9000 + 89700 + 1999 + 25050 + 0 + 0 − 5000
    assert kosten.unterhalt_cent == 123_412
    assert kosten.unterhalt_ohne_wertverlust_cent == 123_412
    assert kosten.energie_cent == 18_200 - 1234
    assert kosten.gesamt_cent == 140_378
    assert kosten.gesamt_ohne_wertverlust_cent == 140_378


def test_offene_posten_getrennt(k):
    assert k.kosten.offen_anzahl == 2
    assert k.kosten.offen_summe_cent == 17_000


SAETZE_K = {
    "gesamt": ("1559.755556", "47475.059722", "569700.716667", "93.585333"),
    "gesamt_ohne_wertverlust": (
        "1559.755556",
        "47475.059722",
        "569700.716667",
        "93.585333",
    ),
    "unterhalt": ("1371.244444", "41737.252778", "500847.033333", "82.274667"),
    "unterhalt_ohne_wertverlust": (
        "1371.244444",
        "41737.252778",
        "500847.033333",
        "82.274667",
    ),
    "energie": ("188.511111", "5737.806944", "68853.683333", "11.310667"),
}


@pytest.mark.parametrize("block", BLOECKE)
def test_saetze(k, block):
    """Je Tag = Block / 90; je Monat × 30,4375; je Jahr × 365,25; je km / 1.500."""
    tag, monat, jahr, je_km = SAETZE_K[block]
    assert k.kosten.je_tag[block] == Decimal(tag)
    assert k.kosten.je_monat[block] == Decimal(monat)
    assert k.kosten.je_jahr[block] == Decimal(jahr)
    assert k.kosten.je_km[block] == Decimal(je_km)


def test_ohne_kaufbesitz_kein_wertverlust(k):
    assert k.kosten.wertverlust.restwert_cent is None
    assert k.kosten.wertverlust.wertverlust_cent is None
    assert codes(k.hinweise) == set()


# ------------------------------------------------------------- Periodisierung
def _einzeln(kp, heute="2030-03-31", b=None, **weiteres):
    b = b or besitz(beginn="2030-01-01")
    return kz.kennzahlen(daten([b], (), kp), d(heute), **weiteres)


def test_beispiel_periodisierung():
    """365,00 €, Leistungszeitraum 01.01.–31.12.2030, Stichtag 31.03.2030 → 90,00 €."""
    kp = [
        posten("2030-01-01", "versicherung", 36500, von="2030-01-01", bis="2030-12-31")
    ]
    k = _einzeln(kp)
    wert = k.kosten.kategorien["versicherung"]
    assert (wert.gezahlt_cent, wert.angerechnet_cent) == (36500, 9000)


def test_periodisierung_schaltjahr():
    """366,00 € für 2032 (366 Tage), Stichtag 29.02.2032 → 60/366 = 60,00 €."""
    b = besitz(beginn="2032-01-01")
    k = _einzeln(
        [posten("2032-01-01", "behoerde", 36600, von="2032-01-01", bis="2032-12-31")],
        heute="2032-02-29",
        b=b,
    )
    assert k.kosten.kategorien["behoerde"].angerechnet_cent == 6000


def test_periodisierung_je_kategorie_exakt_summiert():
    """Zwei Posten je 1,00 € über 3 Tage, Stichtag am ersten Tag: 2 × 1/3 € = 0,67 €."""
    kp = [
        posten("2030-03-01", "versicherung", 100, von="2030-03-01", bis="2030-03-03"),
        posten("2030-03-01", "versicherung", 100, von="2030-03-01", bis="2030-03-03"),
    ]
    k = _einzeln(kp, heute="2030-03-01")
    assert k.kosten.kategorien["versicherung"].angerechnet_cent == 67


@pytest.mark.parametrize(("betrag", "erwartet"), [(1, 1), (-1, -1), (3, 2), (-3, -2)])
def test_periodisierung_kaufmaennisch_gerundet(betrag, erwartet):
    kp = [posten("2030-03-01", "einnahme", betrag, von="2030-03-01", bis="2030-03-02")]
    k = _einzeln(kp, heute="2030-03-01")
    assert k.kosten.kategorien["einnahme"].angerechnet_cent == erwartet


def test_leistungszeitraum_beginnt_nach_stichtag():
    """Vorauszahlung: gezahlt, aber noch nichts angerechnet."""
    kp = [
        posten("2030-03-01", "versicherung", 36500, von="2030-04-01", bis="2031-03-31")
    ]
    wert = _einzeln(kp).kosten.kategorien["versicherung"]
    assert (wert.gezahlt_cent, wert.angerechnet_cent) == (36500, 0)


def test_leistungszeitraum_vor_stichtag_beendet():
    kp = [
        posten("2030-01-05", "versicherung", 4321, von="2030-01-01", bis="2030-01-31")
    ]
    wert = _einzeln(kp).kosten.kategorien["versicherung"]
    assert (wert.gezahlt_cent, wert.angerechnet_cent) == (4321, 4321)


def test_leistungszeitraum_endet_am_stichtag():
    kp = [
        posten("2030-03-01", "versicherung", 3100, von="2030-03-01", bis="2030-03-31")
    ]
    assert _einzeln(kp).kosten.kategorien["versicherung"].angerechnet_cent == 3100


def test_leistungszeitraum_ein_tag_vor_ende():
    kp = [
        posten("2030-03-01", "versicherung", 3100, von="2030-03-01", bis="2030-04-01")
    ]
    # 31 von 32 Tagen: 3100 × 31 / 32 = 3003,125
    assert _einzeln(kp).kosten.kategorien["versicherung"].angerechnet_cent == 3003


def test_leistungszeitraum_vor_besitzbeginn_teilweise():
    """Der Anteil zählt ab `von`, auch wenn `von` vor dem Besitzbeginn liegt."""
    b = besitz(beginn="2030-01-10")
    kp = [posten("2030-01-10", "behoerde", 36500, von="2030-01-01", bis="2030-12-31")]
    k = _einzeln(kp, b=b)
    assert k.kosten.kategorien["behoerde"].angerechnet_cent == 9000


# --------------------------------------------------------------- Belegdatum
def test_beleg_nach_stichtag_zaehlt_nicht():
    kp = [
        posten("2030-04-01", "wartung", 9999),
        posten("2030-04-01", "versicherung", 36500, von="2030-01-01", bis="2030-12-31"),
    ]
    k = _einzeln(kp)
    for kategorie in ("wartung", "versicherung"):
        wert = k.kosten.kategorien[kategorie]
        assert (wert.gezahlt_cent, wert.angerechnet_cent) == (0, 0)


def test_beleg_am_stichtag_zaehlt():
    k = _einzeln([posten("2030-03-31", "wartung", 9999)])
    assert k.kosten.kategorien["wartung"].gezahlt_cent == 9999


def test_beleg_am_besitzbeginn_zaehlt():
    k = _einzeln([posten("2030-01-01", "wartung", 1111)], heute="2030-01-01")
    assert k.kosten.kategorien["wartung"].gezahlt_cent == 1111


def test_vorbesitzer_posten_zaehlen_nicht():
    kp = [
        posten("2029-12-31", "wartung", 50_000, km=9_000),
        posten("2029-06-01", "versicherung", 36500, von="2029-06-01", bis="2030-05-31"),
    ]
    k = _einzeln(kp)
    assert k.kosten.kategorien["wartung"].gezahlt_cent == 0
    assert k.kosten.kategorien["versicherung"].angerechnet_cent == 0
    assert k.kosten.gesamt_cent == 0


def test_tankung_vor_besitzbeginn_zaehlt_nicht():
    b = besitz(beginn="2030-01-01")
    k = kz.kennzahlen(daten([b], [tankung("2029-12-30", 9_900, 40_000, 7000)]), HEUTE)
    assert k.kosten.kategorien["tanken"].gezahlt_cent == 0


def test_tankung_nach_stichtag_zaehlt_nicht():
    b = besitz(beginn="2030-01-01")
    tk = [
        tankung("2030-03-31", 10_500, 40_000, 7000),
        tankung("2030-04-01", 10_900, 40_000, 7100),
    ]
    k = kz.kennzahlen(daten([b], tk), HEUTE)
    assert k.kosten.kategorien["tanken"] == typen.Kategoriewert(7000, 7000)


def test_tankung_zaehlt_nach_lokalem_datum():
    """Maßgeblich ist das lokale Datum, nicht der Zeitpunkt in UTC."""
    b = besitz(beginn="2030-01-01")
    spaet = tankung("2030-04-01", 10_900, 40_000, 7100, uhrzeit=0)
    k = kz.kennzahlen(daten([b], [spaet]), HEUTE)
    assert spaet.zeitpunkt.date() == d("2030-04-01")
    assert k.kosten.kategorien["tanken"].gezahlt_cent == 0


# ----------------------------------------------------------- Vorzeichen, Status
def test_erstattungen_negativ_unveraendert():
    kp = [
        posten("2030-02-01", "wartung", 20_000),
        posten("2030-02-10", "wartung", -3_000),  # Kulanz
        posten("2030-02-15", "einnahme", -12_345),
        posten("2030-02-20", "einnahme_energie", -2_000),
    ]
    k = _einzeln(kp)
    assert k.kosten.kategorien["wartung"].gezahlt_cent == 17_000
    assert k.kosten.unterhalt_cent == 17_000 - 12_345
    assert k.kosten.energie_cent == -2_000
    assert "einnahme_positiv" not in codes(k.hinweise)


@pytest.mark.parametrize("kategorie", ["einnahme", "einnahme_energie"])
def test_positive_einnahme_hinweis_ohne_korrektur(kategorie):
    p = posten("2030-02-15", kategorie, 1500)
    k = _einzeln([p])
    assert ("einnahme_positiv", p.id) in hinweis_paare(k.hinweise)
    assert k.kosten.kategorien[kategorie].gezahlt_cent == 1500


def test_einnahme_null_ohne_hinweis():
    k = _einzeln([posten("2030-02-15", "einnahme", 0)])
    assert "einnahme_positiv" not in codes(k.hinweise)


def test_positive_kosten_anderer_kategorien_ohne_hinweis():
    k = _einzeln([posten("2030-02-15", "wartung", 1500)])
    assert "einnahme_positiv" not in codes(k.hinweise)


def test_offene_posten_zaehlen_nicht_in_kosten():
    kp = [
        posten("2030-01-15", "versicherung", 10_000, status="offen"),
        posten(
            "2030-02-15",
            "versicherung",
            20_000,
            von="2030-02-15",
            bis="2030-03-14",
            status="offen",
        ),
        posten("2030-06-15", "behoerde", 3_000, status="offen"),
        posten("2030-02-01", "versicherung", 5_000),
    ]
    k = _einzeln(kp)
    assert k.kosten.kategorien["versicherung"] == typen.Kategoriewert(5000, 5000)
    assert k.kosten.kategorien["behoerde"] == typen.Kategoriewert(0, 0)
    assert k.kosten.offen_anzahl == 3
    assert k.kosten.offen_summe_cent == 33_000


def test_ohne_offene_posten():
    k = _einzeln([posten("2030-02-01", "versicherung", 5_000)])
    assert (k.kosten.offen_anzahl, k.kosten.offen_summe_cent) == (0, 0)


# ------------------------------------------------------- Cent-genaue Summen
def test_gezahlt_gleich_summe_der_eingaben():
    """Viele Posten mit krummen Beträgen: `gezahlt` ist exakt die Summe je Kategorie."""
    kp = []
    erwartet = dict.fromkeys(KATEGORIEN, 0)
    for i in range(90):
        kategorie = KATEGORIEN[i % len(KATEGORIEN)]
        betrag = (i * 7919) % 30011 + 1
        if kategorie.startswith("einnahme"):
            betrag = -betrag
        datum = (d("2030-01-01") + timedelta(days=i)).isoformat()
        if i % 4 == 0:
            kp.append(posten(datum, kategorie, betrag, von=datum, bis="2030-12-31"))
        else:
            kp.append(posten(datum, kategorie, betrag))
        erwartet[kategorie] += betrag
    k = _einzeln(kp)
    for kategorie in KATEGORIEN:
        assert k.kosten.kategorien[kategorie].gezahlt_cent == erwartet[kategorie]


def test_bloecke_aus_gerundeten_kategorien():
    """Jede Kategorie für sich gerundet: 0,50 € + 0,50 € = 1,00 € statt 0,99 € o. ä."""
    kp = [
        posten("2030-03-01", "behoerde", 1, von="2030-03-01", bis="2030-03-02"),
        posten("2030-03-01", "versicherung", 1, von="2030-03-01", bis="2030-03-02"),
        posten("2030-03-01", "pflege", 1, von="2030-03-01", bis="2030-03-02"),
    ]
    k = _einzeln(kp, heute="2030-03-01")
    for kategorie in ("behoerde", "versicherung", "pflege"):
        assert k.kosten.kategorien[kategorie].angerechnet_cent == 1
    assert k.kosten.unterhalt_cent == 3
    assert k.kosten.gesamt_cent == 3


def test_blocksummen_gleich_summe_der_teile():
    kp = fall_k().kostenposten
    b = kauf(beginn="2030-01-01", kaufpreis_cent=2_000_000)
    k = kz.kennzahlen(
        daten([b], fall_k().tankungen, kp, [restwert("2031-01-01", 1_600_000)]),
        HEUTE,
    )
    kat = {n: w.angerechnet_cent for n, w in k.kosten.kategorien.items()}
    wv = k.kosten.wertverlust.wertverlust_cent
    ohne = sum(kat[n] for n in KATEGORIEN[:8])
    assert k.kosten.unterhalt_ohne_wertverlust_cent == ohne
    assert k.kosten.unterhalt_cent == ohne + wv
    assert k.kosten.energie_cent == kat["tanken"] + kat["einnahme_energie"]
    assert k.kosten.gesamt_cent == k.kosten.unterhalt_cent + k.kosten.energie_cent
    assert k.kosten.gesamt_ohne_wertverlust_cent == ohne + k.kosten.energie_cent
    assert wv != 0


# --------------------------------------------------------------- Fremdwährung
@pytest.mark.parametrize(
    ("betrag", "hinweis"),
    [(8121, False), (8122, False), (8120, False), (8123, True), (8119, True)],
)
def test_fremdwaehrung_abweichung(betrag, hinweis):
    """78,50 CHF × 1,0345 = 81,21 €; Hinweis erst ab mehr als 1 Cent Abweichung."""
    t = tankung(
        "2030-02-01",
        10_500,
        40_000,
        betrag,
        waehrung="CHF",
        original_betrag_cent=7850,
        kurs_eur="1.0345",
    )
    k = kz.kennzahlen(daten([besitz()], [t]), HEUTE)
    assert (("fremdwaehrung_abweichung", t.id) in hinweis_paare(k.hinweise)) is hinweis
    # maßgeblich bleibt der gespeicherte Betrag
    assert k.kosten.kategorien["tanken"].gezahlt_cent == betrag


def test_euro_tankung_ohne_fremdwaehrungshinweis():
    t = tankung("2030-02-01", 10_500, 40_000, 8123)
    k = kz.kennzahlen(daten([besitz()], [t]), HEUTE)
    assert "fremdwaehrung_abweichung" not in codes(k.hinweise)


# ------------------------------------------------------------------ Sätze je km
def test_je_km_ohne_gefahrene_km():
    k = _einzeln([posten("2030-02-01", "versicherung", 5_000)])
    assert k.km.gefahren == 0
    for block in BLOECKE:
        assert k.kosten.je_km[block] is None
    assert k.kosten.je_tag["gesamt"] == Decimal("55.555556")


def test_saetze_ohne_kosten():
    k = _einzeln([])
    for block in BLOECKE:
        assert k.kosten.je_tag[block] == Decimal("0")
        assert k.kosten.je_monat[block] == Decimal("0")
        assert k.kosten.je_jahr[block] == Decimal("0")
