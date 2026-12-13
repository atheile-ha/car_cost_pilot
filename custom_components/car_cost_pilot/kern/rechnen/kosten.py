"""Kosten je Kategorie mit Periodisierung (R3, E1)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from fractions import Fraction

from .typen import (
    Hinweis,
    Kategoriewert,
    Kostenposten,
    Kostenwerte,
    Tankung,
    Wertverlustwerte,
)
from .zahlen import cent, eur_cent, satz
from .zeit import TAGE_JE_JAHR, TAGE_JE_MONAT

UNTERHALT = (
    "behoerde",
    "versicherung",
    "leasing_miete",
    "pflege",
    "wartung",
    "sonstiges",
    "dienstwagen",
    "einnahme",
)
EINNAHMEN = ("einnahme", "einnahme_energie")
KATEGORIEN = (*UNTERHALT, "einnahme_energie", "tanken")


def angerechnet(posten: Kostenposten, stichtag: date, beendet: bool) -> int | Fraction:
    """Bis zum Stichtag verbrauchter Anteil; bei beendetem Besitz alles."""
    von, bis = posten.leistung_von, posten.leistung_bis
    if beendet or von is None or bis is None:
        return posten.betrag_cent
    verbraucht = max((min(bis, stichtag) - von).days + 1, 0)
    return Fraction(posten.betrag_cent * verbraucht, (bis - von).days + 1)


def kategorien(
    posten: Iterable[Kostenposten],
    tankungen: Iterable[Tankung],
    stichtag: date,
    beendet: bool,
) -> dict[str, Kategoriewert]:
    """Gezahlte und angerechnete Summen der zählenden Belege."""
    gezahlt = dict.fromkeys(KATEGORIEN, 0)
    anteile: dict[str, int | Fraction] = dict.fromkeys(KATEGORIEN, 0)
    for p in posten:
        gezahlt[p.kategorie] += p.betrag_cent
        anteile[p.kategorie] += angerechnet(p, stichtag, beendet)
    for t in tankungen:
        gezahlt["tanken"] += t.betrag_cent
        anteile["tanken"] += t.betrag_cent
    return {
        name: Kategoriewert(gezahlt[name], cent(anteile[name])) for name in KATEGORIEN
    }


def bloecke(werte: dict[str, Kategoriewert], wertverlust: int | None) -> dict[str, int]:
    """Blocksummen aus den gerundeten Kategoriewerten."""
    ohne = sum(werte[name].angerechnet_cent for name in UNTERHALT)
    energie = (
        werte["tanken"].angerechnet_cent + werte["einnahme_energie"].angerechnet_cent
    )
    unterhalt = ohne + (wertverlust or 0)
    return {
        "gesamt": unterhalt + energie,
        "gesamt_ohne_wertverlust": ohne + energie,
        "unterhalt": unterhalt,
        "unterhalt_ohne_wertverlust": ohne,
        "energie": energie,
    }


def kostenwerte(
    werte: dict[str, Kategoriewert],
    wertverlust: Wertverlustwerte,
    offene: Iterable[Kostenposten],
    tage: int,
    gefahren: int,
) -> Kostenwerte:
    """Blöcke, offene Posten und Sätze je Zeit und Kilometer."""
    summen = bloecke(werte, wertverlust.wertverlust_cent)
    offene = list(offene)

    def je(faktor: int | Fraction) -> dict[str, Decimal]:
        return {
            name: satz(Fraction(summe, tage) * faktor) for name, summe in summen.items()
        }

    return Kostenwerte(
        kategorien=werte,
        wertverlust=wertverlust,
        unterhalt_cent=summen["unterhalt"],
        unterhalt_ohne_wertverlust_cent=summen["unterhalt_ohne_wertverlust"],
        energie_cent=summen["energie"],
        gesamt_cent=summen["gesamt"],
        gesamt_ohne_wertverlust_cent=summen["gesamt_ohne_wertverlust"],
        offen_anzahl=len(offene),
        offen_summe_cent=sum(p.betrag_cent for p in offene),
        je_tag=je(1),
        je_monat=je(TAGE_JE_MONAT),
        je_jahr=je(TAGE_JE_JAHR),
        je_km={
            name: satz(Fraction(summe, gefahren)) if gefahren else None
            for name, summe in summen.items()
        },
    )


def hinweise(
    posten: Iterable[Kostenposten], tankungen: Iterable[Tankung]
) -> list[Hinweis]:
    """Positive Einnahmen und abweichende Fremdwährungsbeträge melden."""
    meldungen = [
        Hinweis("einnahme_positiv", p.id)
        for p in posten
        if p.kategorie in EINNAHMEN and p.betrag_cent > 0
    ]
    meldungen += [
        Hinweis("fremdwaehrung_abweichung", t.id)
        for t in tankungen
        if t.original_betrag_cent is not None
        and t.kurs_eur is not None
        and abs(t.betrag_cent - eur_cent(t.original_betrag_cent, t.kurs_eur)) > 1
    ]
    return meldungen
