"""AP2 `eingabe.py`: Datenbankzeilen (Form wie `zugriff.lesen`) → Eingabetypen."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from custom_components.car_cost_pilot.kern.rechnen import eingabe, kennzahlen, typen
from custom_components.car_cost_pilot.kern.rechnen.typen import UngueltigeEingabe

from .bausteine import meldung_als_satz

MEZ = timezone(timedelta(hours=1))
NY = timezone(timedelta(hours=-5))
META = {
    "erstellt_am": "2030-01-01T08:00:00+00:00",
    "erstellt_von": "benutzer-a",
    "geaendert_am": None,
    "geaendert_von": None,
    "quelle": "manuell",
    "geloescht_am": None,
}


def fahrzeug_zeile(**abweichungen):
    zeile = {
        "id": "fz-0001",
        "typ": "real",
        "name": "Testwagen Blau",
        "hersteller": "Beispielwerke",
        "modell": "Kompakt 1.0",
        "antrieb": "verbrenner",
        "kraftstoffart": "benzin",
        "kennzeichen": None,
        "fin": None,
        "baujahr": None,
        "tankvolumen_ml": 50_000,
        "kraftstoffsorte_standard": None,
        "akku_netto_wh": None,
        "quelle_kraftstoff": {"typ": "manuell"},
        "quelle_strom": None,
        "pflichtfelder": {},
        "anzeige_bezug": "tankung",
        "min_strecke_extremwerte_km": 100,
        "mindest_km_verlauf": 1500,
        "notiz": None,
        **META,
    }
    zeile.update(abweichungen)
    return zeile


def besitz_zeile(**abweichungen):
    zeile = {
        "id": "bz-0001",
        "fahrzeug_id": "fz-0001",
        "art": "kauf",
        "bezugsweg": "freier_markt",
        "finanzierung": "netto",
        "beginn": "2030-01-01",
        "anmeldedatum": None,
        "km_beginn": 10_000,
        "ende": "2031-06-30",
        "ende_geplant": 0,
        "kaufpreis_cent": 2_000_000,
        "verkaufspreis_cent": 1_500_000,
        "rate_cent": None,
        "sonderzahlung_cent": None,
        "versicherung_inklusive": None,
        "vereinbarte_laufleistung_km": None,
        "km_modell": None,
        "staffel_id": None,
        "satz_mehr_eur_km": None,
        "satz_minder_eur_km": None,
        "bruttolistenpreis_cent": None,
        "zinssatz": None,
        **META,
    }
    zeile.update(abweichungen)
    return zeile


def tankung_zeile(**abweichungen):
    zeile = {
        "id": "tk-0001",
        "fahrzeug_id": "fz-0001",
        "zeitpunkt": "2030-03-31T23:30:00+00:00",
        "km": 11_500,
        "menge_ml": 45_123,
        "betrag_cent": 8121,
        "original_betrag_cent": 7850,
        "waehrung": "CHF",
        "kurs_eur": "1.0345",
        "voll": 0,
        "kraftstoffsorte": None,
        "land": "CH",
        "anzeige_verbrauch": "6.5",
        "tags": ["urlaub"],
        "merker": ["km_geschaetzt", "reset"],
        "kommentar": None,
        **META,
    }
    zeile.update(abweichungen)
    return zeile


def posten_zeile(**abweichungen):
    zeile = {
        "id": "kp-0001",
        "fahrzeug_id": "fz-0001",
        "datum": "2030-01-10",
        "kategorie": "versicherung",
        "unterart": None,
        "bezeichnung": "Haftpflicht",
        "betrag_cent": 36_500,
        "positionen": None,
        "km": 10_200,
        "leistung_von": "2030-01-10",
        "leistung_bis": "2031-01-09",
        "durchgefuehrt_von": None,
        "material": None,
        "bemerkung": None,
        "tags": [],
        "regel_id": None,
        "regel_faellig_am": None,
        "status": "offen",
        **META,
    }
    zeile.update(abweichungen)
    return zeile


def restwert_zeile(**abweichungen):
    zeile = {
        "id": "rw-0001",
        "fahrzeug_id": "fz-0001",
        "datum": "2031-01-01",
        "wert_cent": 1_600_000,
        "quelle_art": "schaetzung",
        "km": None,
        **META,
        "erstellt_am": "2031-01-02T09:30:00+00:00",
    }
    zeile.update(abweichungen)
    return zeile


def regel_zeile(**abweichungen):
    zeile = {
        "id": "rg-0001",
        "fahrzeug_id": "fz-0001",
        "kategorie": "versicherung",
        "unterart": None,
        "bezeichnung": "Haftpflicht",
        "betraege": [
            {"ab": "2030-01-01", "betrag_cent": 50_000},
            {"ab": "2031-01-01", "betrag_cent": 52_000},
        ],
        "intervall_monate": 12,
        "faelligkeitstag": 31,
        "start": "2030-01-31",
        "ende": None,
        "modus": "bestaetigung",
        "leistungszeitraum": 1,
        **META,
    }
    zeile.update(abweichungen)
    return zeile


def umwandeln(
    fz=None, besitze=None, tankungen=None, kostenposten=None, restwerte=None, zone=MEZ
):
    return eingabe.fahrzeugdaten_aus_zeilen(
        fz or fahrzeug_zeile(),
        [besitz_zeile()] if besitze is None else besitze,
        [tankung_zeile()] if tankungen is None else tankungen,
        [posten_zeile()] if kostenposten is None else kostenposten,
        [restwert_zeile()] if restwerte is None else restwerte,
        zone,
    )


def test_fahrzeug():
    ergebnis = umwandeln()
    assert isinstance(ergebnis, typen.Fahrzeugdaten)
    assert ergebnis.fahrzeug == typen.Fahrzeug(
        id="fz-0001",
        antrieb="verbrenner",
        kraftstoffart="benzin",
        anzeige_bezug="tankung",
        mindest_km_verlauf=1500,
        tankvolumen_ml=50_000,
    )


def test_besitz():
    (b,) = umwandeln().besitze
    assert b == typen.Besitz(
        id="bz-0001",
        art="kauf",
        beginn=date(2030, 1, 1),
        km_beginn=10_000,
        ende=date(2031, 6, 30),
        ende_geplant=False,
        kaufpreis_cent=2_000_000,
        verkaufspreis_cent=1_500_000,
        km_modell=None,
    )


def test_besitz_offen_und_geplant():
    zeile = besitz_zeile(
        ende=None, ende_geplant=1, art="leasing_miete", km_modell="staffel"
    )
    (b,) = umwandeln(besitze=[zeile]).besitze
    assert b.ende is None
    assert b.ende_geplant is True
    assert b.km_modell == "staffel"


def test_tankung():
    (t,) = umwandeln().tankungen
    assert t.id == "tk-0001"
    assert t.zeitpunkt == datetime(2030, 3, 31, 23, 30, tzinfo=UTC)
    assert t.zeitpunkt.utcoffset() is not None
    assert t.datum == date(2030, 4, 1)  # lokales Datum in MEZ
    assert (t.km, t.menge_ml, t.betrag_cent) == (11_500, 45_123, 8121)
    assert t.voll is False
    assert t.anzeige_verbrauch == Decimal("6.5")
    assert isinstance(t.anzeige_verbrauch, Decimal)
    assert t.merker == frozenset({"km_geschaetzt", "reset"})
    assert isinstance(t.merker, frozenset)
    assert t.waehrung == "CHF"
    assert t.original_betrag_cent == 7850
    assert t.kurs_eur == Decimal("1.0345")
    assert isinstance(t.kurs_eur, Decimal)


@pytest.mark.parametrize(
    ("nachher", "vorher"), [(60, None), (None, 20), (60, 20), (None, None)]
)
def test_p24_fuellstaende_werden_aus_der_zeile_uebernommen(nachher, vorher):
    zeile = tankung_zeile(fuellstand_prozent=nachher, fuellstand_vorher_prozent=vorher)
    (t,) = umwandeln(tankungen=[zeile]).tankungen
    assert (t.fuellstand_prozent, t.fuellstand_vorher_prozent) == (nachher, vorher)


@pytest.mark.parametrize(
    ("zone", "datum"),
    [(MEZ, date(2030, 4, 1)), (UTC, date(2030, 3, 31)), (NY, date(2030, 3, 31))],
)
def test_tankung_datum_in_uebergebener_zeitzone(zone, datum):
    (t,) = umwandeln(zone=zone).tankungen
    assert t.datum == datum


def test_tankung_zeitpunkt_mit_anderem_versatz():
    zeile = tankung_zeile(zeitpunkt="2030-04-01T00:30:00-05:00")
    (t,) = umwandeln(tankungen=[zeile], zone=MEZ).tankungen
    assert t.datum == date(2030, 4, 1)
    assert t.zeitpunkt == datetime(2030, 4, 1, 5, 30, tzinfo=UTC)


def test_tankung_in_euro_ohne_kurs_und_anzeige():
    zeile = tankung_zeile(
        waehrung="EUR",
        original_betrag_cent=None,
        kurs_eur=None,
        anzeige_verbrauch=None,
        merker=[],
        voll=1,
    )
    (t,) = umwandeln(tankungen=[zeile]).tankungen
    assert t.kurs_eur is None
    assert t.original_betrag_cent is None
    assert t.anzeige_verbrauch is None
    assert t.merker == frozenset()
    assert t.voll is True


def test_kostenposten():
    (p,) = umwandeln().kostenposten
    assert p == typen.Kostenposten(
        id="kp-0001",
        datum=date(2030, 1, 10),
        kategorie="versicherung",
        betrag_cent=36_500,
        km=10_200,
        leistung_von=date(2030, 1, 10),
        leistung_bis=date(2031, 1, 9),
        status="offen",
    )


def test_kostenposten_ohne_leistungszeitraum():
    zeile = posten_zeile(
        leistung_von=None, leistung_bis=None, km=None, status="gebucht"
    )
    (p,) = umwandeln(kostenposten=[zeile]).kostenposten
    assert (p.leistung_von, p.leistung_bis, p.km, p.status) == (
        None,
        None,
        None,
        "gebucht",
    )


def test_restwert():
    (r,) = umwandeln().restwerte
    assert r == typen.Restwert(
        id="rw-0001",
        datum=date(2031, 1, 1),
        wert_cent=1_600_000,
        erstellt_am=datetime(2031, 1, 2, 9, 30, tzinfo=UTC),
    )


def test_geloeschte_zeilen_uebergangen():
    weg = {"geloescht_am": "2031-02-01T10:00:00+00:00"}
    ergebnis = umwandeln(
        besitze=[besitz_zeile(), besitz_zeile(id="bz-weg", beginn="2032-01-01", **weg)],
        tankungen=[tankung_zeile(), tankung_zeile(id="tk-weg", **weg)],
        kostenposten=[posten_zeile(), posten_zeile(id="kp-weg", **weg)],
        restwerte=[restwert_zeile(), restwert_zeile(id="rw-weg", **weg)],
    )
    assert [b.id for b in ergebnis.besitze] == ["bz-0001"]
    assert [t.id for t in ergebnis.tankungen] == ["tk-0001"]
    assert [p.id for p in ergebnis.kostenposten] == ["kp-0001"]
    assert [r.id for r in ergebnis.restwerte] == ["rw-0001"]


def test_geloeschte_zeilen_werden_nicht_geprueft():
    weg = {"geloescht_am": "2031-02-01T10:00:00+00:00"}
    ergebnis = umwandeln(tankungen=[tankung_zeile(zeitpunkt="kaputt", **weg)])
    assert ergebnis.tankungen == ()


def test_leere_listen():
    ergebnis = umwandeln(besitze=[], tankungen=[], kostenposten=[], restwerte=[])
    assert ergebnis.besitze == ()
    assert ergebnis.tankungen == ()
    assert ergebnis.kostenposten == ()
    assert ergebnis.restwerte == ()


def test_ergebnis_als_tupel():
    ergebnis = umwandeln()
    for feld in ("besitze", "tankungen", "kostenposten", "restwerte"):
        assert isinstance(getattr(ergebnis, feld), tuple)


def _spalte_genannt(meldung: str, spalte: str) -> bool:
    """Der Spaltenname steht als eigenes Wort in der Meldung."""
    return re.search(rf"(?<![\w]){re.escape(spalte)}(?![\w])", meldung) is not None


def test_szenario_abgelehnt():
    with pytest.raises(UngueltigeEingabe) as fehler:
        umwandeln(fz=fahrzeug_zeile(typ="szenario"))
    meldung = str(fehler.value)
    assert _spalte_genannt(meldung, "typ")
    meldung_als_satz(meldung)


FEHLERHAFTE_SPALTEN = [
    ("besitze", besitz_zeile, "beginn", "2030-02-30"),
    # Datum nur in der Form JJJJ-MM-TT wie im Schema (`date(x) IS x`).
    ("besitze", besitz_zeile, "beginn", "20300101"),
    ("kostenposten", posten_zeile, "datum", "2030-W01-1"),
    ("besitze", besitz_zeile, "ende", "31.12.2031"),
    ("tankungen", tankung_zeile, "zeitpunkt", "2030-03-31T23:30:00"),
    ("tankungen", tankung_zeile, "zeitpunkt", "gestern abend"),
    ("tankungen", tankung_zeile, "anzeige_verbrauch", "6,5"),
    ("tankungen", tankung_zeile, "anzeige_verbrauch", "sechs"),
    ("tankungen", tankung_zeile, "anzeige_verbrauch", "NaN"),
    ("tankungen", tankung_zeile, "kurs_eur", "1,0345"),
    ("tankungen", tankung_zeile, "kurs_eur", "Infinity"),
    ("kostenposten", posten_zeile, "datum", "2030-13-01"),
    ("kostenposten", posten_zeile, "leistung_von", "anfang"),
    ("kostenposten", posten_zeile, "leistung_bis", "2031-02-29"),
    ("restwerte", restwert_zeile, "datum", "2031-1-1"),
    ("restwerte", restwert_zeile, "erstellt_am", "2031-01-02T09:30:00"),
]


@pytest.mark.parametrize(
    ("liste", "bauer", "spalte", "wert"),
    FEHLERHAFTE_SPALTEN,
    ids=[f"{s}-{w}" for _, _, s, w in FEHLERHAFTE_SPALTEN],
)
def test_unlesbare_werte_abgelehnt(liste, bauer, spalte, wert):
    with pytest.raises(UngueltigeEingabe) as fehler:
        umwandeln(**{liste: [bauer(**{spalte: wert})]})
    meldung = str(fehler.value)
    assert _spalte_genannt(meldung, spalte)
    assert wert not in meldung
    meldung_als_satz(meldung)


# ---------------------------------------------------------------------- Regel
def test_regel():
    r = eingabe.regel_aus_zeile(regel_zeile())
    assert r == typen.Regel(
        id="rg-0001",
        betraege=((date(2030, 1, 1), 50_000), (date(2031, 1, 1), 52_000)),
        intervall_monate=12,
        faelligkeitstag=31,
        start=date(2030, 1, 31),
        ende=None,
        modus="bestaetigung",
        leistungszeitraum=True,
    )
    assert isinstance(r.betraege, tuple)


def test_regel_mit_ende_ohne_leistungszeitraum():
    r = eingabe.regel_aus_zeile(regel_zeile(ende="2032-12-31", leistungszeitraum=0))
    assert r.ende == date(2032, 12, 31)
    assert r.leistungszeitraum is False


@pytest.mark.parametrize(
    ("spalte", "wert"),
    [
        ("start", "2030-02-30"),
        ("ende", "bald"),
        ("betraege", [{"ab": "01.01.2030", "betrag_cent": 50_000}]),
    ],
)
def test_regel_unlesbare_werte(spalte, wert):
    with pytest.raises(UngueltigeEingabe) as fehler:
        eingabe.regel_aus_zeile(regel_zeile(**{spalte: wert}))
    meldung = str(fehler.value)
    assert _spalte_genannt(meldung, spalte)
    meldung_als_satz(meldung)
    assert "01.01.2030" not in meldung
    assert "bald" not in meldung


def test_umgewandelte_daten_rechenbar():
    ergebnis = umwandeln()
    k = kennzahlen.kennzahlen(ergebnis, date(2031, 12, 31))
    assert k.besitz_id == "bz-0001"
    assert k.beendet is True
    assert k.kosten.wertverlust.wertverlust_cent == 500_000
    assert k.kosten.kategorien["tanken"].gezahlt_cent == 8121
