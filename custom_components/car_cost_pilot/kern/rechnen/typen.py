"""Eingabe- und Ergebnistypen, Hinweis-Codes und Ausnahmen.

Geld in ganzen Cent, Mengen in ml, Kennzahlen als `Decimal` mit sechs Stellen.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

HINWEIS_CODES = (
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
    "anzeige_bezug_reset",
    "nachzahlung_nicht_berechnet",
    "stromverbrauch_nicht_berechnet",
    "tankvolumen_fehlt",
)


class RechenFehler(Exception):
    """Basis aller Fehler des Rechenkerns."""


class UngueltigeEingabe(RechenFehler):
    """Die Eingaben erlauben keine Berechnung."""


@dataclass(frozen=True, slots=True)
class Hinweis:
    """Plausibilitätsmeldung; ändert keine Rohdaten."""

    code: str
    bezug_id: str | None = None


# ------------------------------------------------------------------ Eingaben
@dataclass(frozen=True, slots=True)
class Fahrzeug:
    id: str
    antrieb: str
    kraftstoffart: str
    anzeige_bezug: str
    mindest_km_verlauf: int
    tankvolumen_ml: int | None = None


@dataclass(frozen=True, slots=True)
class Besitz:
    id: str
    art: str
    beginn: date
    km_beginn: int
    ende: date | None
    ende_geplant: bool
    kaufpreis_cent: int | None
    verkaufspreis_cent: int | None
    km_modell: str | None


@dataclass(frozen=True, slots=True)
class Tankung:
    id: str
    zeitpunkt: datetime
    datum: date
    km: int
    menge_ml: int
    betrag_cent: int
    voll: bool
    anzeige_verbrauch: Decimal | None
    merker: frozenset[str]
    waehrung: str
    original_betrag_cent: int | None
    kurs_eur: Decimal | None
    fuellstand_prozent: int | None = None
    fuellstand_vorher_prozent: int | None = None


@dataclass(frozen=True, slots=True)
class Kostenposten:
    id: str
    datum: date
    kategorie: str
    betrag_cent: int
    km: int | None
    leistung_von: date | None
    leistung_bis: date | None
    status: str


@dataclass(frozen=True, slots=True)
class Restwert:
    id: str
    datum: date
    wert_cent: int
    erstellt_am: datetime


@dataclass(frozen=True, slots=True)
class Regel:
    id: str
    betraege: tuple[tuple[date, int], ...]
    intervall_monate: int
    faelligkeitstag: int
    start: date
    ende: date | None
    modus: str
    leistungszeitraum: bool


@dataclass(frozen=True, slots=True)
class Fahrzeugdaten:
    fahrzeug: Fahrzeug
    besitze: tuple[Besitz, ...]
    tankungen: tuple[Tankung, ...]
    kostenposten: tuple[Kostenposten, ...]
    restwerte: tuple[Restwert, ...]


@dataclass(frozen=True, slots=True)
class Messpunkt:
    """Kilometerstand an einem Tag."""

    datum: date
    km: int
    id: str | None = None


# ------------------------------------------------------------------ Ergebnisse
@dataclass(frozen=True, slots=True)
class Faelligkeit:
    datum: date
    betrag_cent: int
    leistung_von: date | None
    leistung_bis: date | None
    status: str


@dataclass(frozen=True, slots=True)
class Segment:
    """Strecke von einer Volltankung zur nächsten."""

    start_id: str
    ende_id: str
    km: int
    menge_ml: int
    betrag_cent: int
    l_100km: Decimal
    anzeige: Decimal | None
    gemerkt: bool


@dataclass(frozen=True, slots=True)
class Zwischenstueck:
    """Strecke zwischen zwei Messpunkten (R5a); `ausgeschlossen` nennt den Grund."""

    start_id: str
    ende_id: str
    km: int
    liter_ml: int
    l_100km: Decimal | None
    aus_fuellstand: bool
    ausgeschlossen: str | None


@dataclass(frozen=True, slots=True)
class Kategoriewert:
    gezahlt_cent: int
    angerechnet_cent: int


@dataclass(frozen=True, slots=True)
class Zeitwerte:
    besitztage: int
    besitzmonate: tuple[int, int]


@dataclass(frozen=True, slots=True)
class Kilometerwerte:
    km_beginn: int
    km_aktuell: int
    gefahren: int
    fahrleistung_tag: Decimal | None
    fahrleistung_monat: Decimal | None
    fahrleistung_jahr: Decimal | None
    prognose_ende: int | None


@dataclass(frozen=True, slots=True)
class Wertverlustwerte:
    restwert_cent: int | None
    wertverlust_cent: int | None
    schaetzung: bool | None


@dataclass(frozen=True, slots=True)
class Kostenwerte:
    kategorien: dict[str, Kategoriewert]
    wertverlust: Wertverlustwerte
    unterhalt_cent: int
    unterhalt_ohne_wertverlust_cent: int
    energie_cent: int
    gesamt_cent: int
    gesamt_ohne_wertverlust_cent: int
    offen_anzahl: int
    offen_summe_cent: int
    je_tag: dict[str, Decimal]
    je_monat: dict[str, Decimal]
    je_jahr: dict[str, Decimal]
    je_km: dict[str, Decimal | None]


@dataclass(frozen=True, slots=True)
class Verbrauchswerte:
    segmente: list[Segment]
    real_l_100km: Decimal | None
    anzeige_l_100km: Decimal | None
    vergleich_real_l_100km: Decimal | None
    abweichung_l_100km: Decimal | None
    abweichung_prozent: Decimal | None
    min_segment: Segment | None
    max_segment: Segment | None
    preis_je_liter_cent: Decimal | None
    zwischenstuecke: tuple[Zwischenstueck, ...] = ()


@dataclass(frozen=True, slots=True)
class Kennzahlen:
    fahrzeug_id: str
    besitz_id: str
    stichtag: date
    beendet: bool
    zeit: Zeitwerte
    km: Kilometerwerte
    kosten: Kostenwerte
    verbrauch: Verbrauchswerte
    hinweise: list[Hinweis]


@dataclass(frozen=True, slots=True)
class Tankungszeile:
    nummer: int
    tankung_id: str
    gefahren: int
    cent_je_liter: Decimal
    l_100km: Decimal | None
    abweichung: Decimal | None
    aus_fuellstand: bool = False
    ausgeschlossen: str | None = None


@dataclass(frozen=True, slots=True)
class Verlaufspunkt:
    datum: date
    gefahren: int
    gesamt_cent: int
    gesamt_ohne_wertverlust_cent: int
    je_km: Decimal | None
    je_km_ohne_wertverlust: Decimal | None


@dataclass(frozen=True, slots=True)
class Jahreswerte:
    jahr: int
    von: date
    bis: date
    tage: int
    km: int
    kategorien: dict[str, Kategoriewert]
    wertverlust_cent: int | None
    unterhalt_cent: int
    unterhalt_ohne_wertverlust_cent: int
    energie_cent: int
    gesamt_cent: int
    gesamt_ohne_wertverlust_cent: int
    je_km: Decimal | None
    je_monat: Decimal
    liter_ml: int
    real_l_100km: Decimal | None


@dataclass(frozen=True, slots=True)
class Haushaltsfahrzeug:
    kennzahlen: Kennzahlen
    aktiv: bool


@dataclass(frozen=True, slots=True)
class SummeAktiv:
    je_monat: dict[str, Decimal]
    je_jahr: dict[str, Decimal]
    fahrleistung_monat: Decimal
    fahrleistung_jahr: Decimal
    gesamt_cent: int
    gefahren: int


@dataclass(frozen=True, slots=True)
class SummeAlle:
    gesamt_cent: int
    gesamt_ohne_wertverlust_cent: int
    gezahlt: dict[str, int]
    gefahren: int


@dataclass(frozen=True, slots=True)
class Haushaltswerte:
    fahrzeuge: list[Haushaltsfahrzeug]
    summe_aktiv: SummeAktiv
    summe_alle: SummeAlle | None
