"""Bausteine für die Tests des Rechenkerns (AP2). Alle Werte sind erfunden.

Die Eingabetypen, Funktionen und die Felder von `Kennzahlen`, `Kategoriewert`,
`Faelligkeit`, `Segment` und `Hinweis` stehen in der Beschreibung von AP2. Wo die
Beschreibung die Feldnamen der Ergebnisse offenlässt, legen die Tests sie fest:

* `Kennzahlen.zeit`: `besitztage`, `besitzmonate` (Tupel Monate, Resttage)
* `Kennzahlen.km`: `km_beginn`, `km_aktuell`, `gefahren`, `fahrleistung_tag`,
  `fahrleistung_monat`, `fahrleistung_jahr`, `prognose_ende`
* `Kennzahlen.kosten`: `kategorien` (Kategorie → `Kategoriewert`, auch `tanken`),
  `wertverlust` (`restwert_cent`, `wertverlust_cent`, `schaetzung`),
  `unterhalt_cent`, `unterhalt_ohne_wertverlust_cent`, `energie_cent`, `gesamt_cent`,
  `gesamt_ohne_wertverlust_cent`, `offen_anzahl`, `offen_summe_cent`,
  `je_tag`, `je_monat`, `je_jahr`, `je_km` (je Block → Decimal bzw. None)
* AP7c (R5a): `Fahrzeug.tankvolumen_ml`, `Tankung.fuellstand_prozent` und
  `Tankung.fuellstand_vorher_prozent` (alle optional, Vorgabe `None`);
  `Kennzahlen.verbrauch.zwischenstuecke` (Tupel; je Eintrag `start_id`, `ende_id`,
  `km`, `liter_ml`, `l_100km`, `aus_fuellstand`, `ausgeschlossen`)
* `Kennzahlen.verbrauch`: `segmente`, `real_l_100km`, `anzeige_l_100km`,
  `vergleich_real_l_100km`, `abweichung_l_100km`, `abweichung_prozent`,
  `min_segment`, `max_segment`, `preis_je_liter_cent`
* `Tankungszeile`: `nummer`, `tankung_id`, `gefahren`, `cent_je_liter`, `l_100km`,
  `abweichung`
* `Verlaufspunkt`: `datum`, `gefahren`, `gesamt_cent`, `gesamt_ohne_wertverlust_cent`,
  `je_km`, `je_km_ohne_wertverlust`
* `Jahreswerte`: `jahr`, `von`, `bis`, `tage`, `km`, `kategorien`, `wertverlust_cent`,
  `unterhalt_cent`, `unterhalt_ohne_wertverlust_cent`, `energie_cent`, `gesamt_cent`,
  `gesamt_ohne_wertverlust_cent`, `je_km`, `je_monat`, `liter_ml`, `real_l_100km`
* `Haushaltswerte`: `fahrzeuge` (Einträge mit `kennzahlen`, `aktiv`), `summe_aktiv`
  (`je_monat`, `je_jahr` je Block `gesamt`, `gesamt_ohne_wertverlust`, `unterhalt`,
  `energie`; `fahrleistung_monat`, `fahrleistung_jahr`, `gesamt_cent`, `gefahren`),
  `summe_alle` (`gesamt_cent`, `gesamt_ohne_wertverlust_cent`, `gezahlt` je
  Kategorie, `gefahren`; `None` ohne vergangene Fahrzeuge)
* `monate_addieren` liegt in `zeit.py`.
"""

from __future__ import annotations

import itertools
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal

from custom_components.car_cost_pilot.kern.rechnen import typen

MEZ = timezone(timedelta(hours=1))

BLOECKE = (
    "gesamt",
    "gesamt_ohne_wertverlust",
    "unterhalt",
    "unterhalt_ohne_wertverlust",
    "energie",
)
KATEGORIEN = (
    "behoerde",
    "versicherung",
    "leasing_miete",
    "pflege",
    "wartung",
    "sonstiges",
    "dienstwagen",
    "einnahme",
    "einnahme_energie",
)
UNTERHALT_KATEGORIEN = KATEGORIEN[:8]
ALLE_KATEGORIEN = (*KATEGORIEN, "tanken")

_zaehler = itertools.count(1)


def neue_id(praefix: str) -> str:
    return f"{praefix}-{next(_zaehler):04d}"


def d(text: str) -> date:
    return date.fromisoformat(text)


def fahrzeug(
    id: str = "fz-a",
    antrieb: str = "verbrenner",
    kraftstoffart: str = "benzin",
    anzeige_bezug: str = "tankung",
    mindest_km_verlauf: int = 2000,
    tankvolumen_ml: int | None = None,
) -> typen.Fahrzeug:
    return typen.Fahrzeug(
        id=id,
        antrieb=antrieb,
        kraftstoffart=kraftstoffart,
        anzeige_bezug=anzeige_bezug,
        mindest_km_verlauf=mindest_km_verlauf,
        tankvolumen_ml=tankvolumen_ml,
    )


def besitz(
    beginn: str = "2030-01-01",
    km_beginn: int = 10_000,
    art: str = "leasing_miete",
    ende: str | None = None,
    ende_geplant: bool = False,
    kaufpreis_cent: int | None = None,
    verkaufspreis_cent: int | None = None,
    km_modell: str | None = None,
    id: str | None = None,
) -> typen.Besitz:
    return typen.Besitz(
        id=id or neue_id("bz"),
        art=art,
        beginn=d(beginn),
        km_beginn=km_beginn,
        ende=None if ende is None else d(ende),
        ende_geplant=ende_geplant,
        kaufpreis_cent=kaufpreis_cent,
        verkaufspreis_cent=verkaufspreis_cent,
        km_modell=km_modell,
    )


def kauf(beginn="2030-01-01", kaufpreis_cent=3_000_000, **weitere) -> typen.Besitz:
    return besitz(beginn=beginn, art="kauf", kaufpreis_cent=kaufpreis_cent, **weitere)


def tankung(
    datum: str,
    km: int,
    menge_ml: int,
    betrag_cent: int,
    voll: bool = True,
    anzeige: str | None = None,
    merker: tuple[str, ...] = (),
    id: str | None = None,
    uhrzeit: int = 12,
    waehrung: str = "EUR",
    original_betrag_cent: int | None = None,
    kurs_eur: str | None = None,
    fuellstand: int | None = None,
    fuellstand_vorher: int | None = None,
) -> typen.Tankung:
    tag = d(datum)
    return typen.Tankung(
        id=id or neue_id("tk"),
        zeitpunkt=datetime(tag.year, tag.month, tag.day, uhrzeit, 0, tzinfo=MEZ),
        datum=tag,
        km=km,
        menge_ml=menge_ml,
        betrag_cent=betrag_cent,
        voll=voll,
        anzeige_verbrauch=None if anzeige is None else Decimal(anzeige),
        merker=frozenset(merker),
        waehrung=waehrung,
        original_betrag_cent=original_betrag_cent,
        kurs_eur=None if kurs_eur is None else Decimal(kurs_eur),
        fuellstand_prozent=fuellstand,
        fuellstand_vorher_prozent=fuellstand_vorher,
    )


def posten(
    datum: str,
    kategorie: str,
    betrag_cent: int,
    km: int | None = None,
    von: str | None = None,
    bis: str | None = None,
    status: str = "gebucht",
    id: str | None = None,
) -> typen.Kostenposten:
    return typen.Kostenposten(
        id=id or neue_id("kp"),
        datum=d(datum),
        kategorie=kategorie,
        betrag_cent=betrag_cent,
        km=km,
        leistung_von=None if von is None else d(von),
        leistung_bis=None if bis is None else d(bis),
        status=status,
    )


def restwert(
    datum: str,
    wert_cent: int,
    erstellt_am: datetime | None = None,
    id: str | None = None,
) -> typen.Restwert:
    return typen.Restwert(
        id=id or neue_id("rw"),
        datum=d(datum),
        wert_cent=wert_cent,
        erstellt_am=erstellt_am or datetime(2030, 1, 1, 8, 0, tzinfo=UTC),
    )


def daten(
    besitze=(),
    tankungen=(),
    kostenposten=(),
    restwerte=(),
    fz: typen.Fahrzeug | None = None,
) -> typen.Fahrzeugdaten:
    return typen.Fahrzeugdaten(
        fahrzeug=fz or fahrzeug(),
        besitze=tuple(besitze),
        tankungen=tuple(tankungen),
        kostenposten=tuple(kostenposten),
        restwerte=tuple(restwerte),
    )


def codes(hinweise) -> set[str]:
    return {h.code for h in hinweise}


def hinweis_paare(hinweise) -> set[tuple[str, str | None]]:
    return {(h.code, h.bezug_id) for h in hinweise}


def meldung_als_satz(meldung: str) -> None:
    """Meldungen sind deutsche Sätze: Großbuchstabe am Anfang, Punkt am Ende."""
    assert meldung[:1].isupper(), meldung
    assert meldung.endswith("."), meldung
    assert not meldung.isupper(), meldung
