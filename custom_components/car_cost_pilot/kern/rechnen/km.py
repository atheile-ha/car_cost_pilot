"""Kilometerstände, Fahrleistung und Prognose (R2)."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable
from datetime import date
from fractions import Fraction

from .typen import Hinweis, Kilometerwerte, Messpunkt, UngueltigeEingabe
from .zahlen import cent, satz
from .zeit import TAGE_JE_JAHR, TAGE_JE_MONAT, besitztage


def km_monotonie(messpunkte: Iterable[Messpunkt]) -> list[Hinweis]:
    """Messpunkte melden, die unter einem früheren Stand liegen."""
    hinweise = []
    hoechster = 0
    for punkt in sorted(messpunkte, key=lambda p: (p.datum, p.km)):
        if punkt.km < hoechster:
            hinweise.append(Hinweis("km_nicht_monoton", punkt.id))
        else:
            hoechster = punkt.km
    return hinweise


def _je_datum(messpunkte: Iterable[Messpunkt]) -> tuple[list[date], list[int]]:
    """Je Messdatum der höchste bis dahin erreichte Stand."""
    daten: list[date] = []
    staende: list[int] = []
    hoechster = 0
    for punkt in sorted(messpunkte, key=lambda p: (p.datum, p.km)):
        hoechster = max(hoechster, punkt.km)
        if daten and daten[-1] == punkt.datum:
            staende[-1] = hoechster
        else:
            daten.append(punkt.datum)
            staende.append(hoechster)
    return daten, staende


class Kilometerverlauf:
    """Messpunkte eines Besitzes ab seinem Beginn."""

    def __init__(
        self, beginn: date, km_beginn: int, messpunkte: Iterable[Messpunkt]
    ) -> None:
        self.beginn = beginn
        self.km_beginn = km_beginn
        self.messpunkte = [Messpunkt(beginn, km_beginn), *messpunkte]

    def bis(self, stichtag: date) -> list[Messpunkt]:
        """Messpunkte bis zum Stichtag."""
        return [p for p in self.messpunkte if p.datum <= stichtag]

    def km_am(self, datum: date, stichtag: date) -> int:
        """Stand an einem Datum, linear zwischen den Messungen bis zum Stichtag."""
        if datum < self.beginn:
            raise UngueltigeEingabe("Das Datum liegt vor dem Beginn.")
        daten, staende = _je_datum(self.bis(stichtag))
        nach = bisect_right(daten, datum)
        if nach == len(daten):
            return staende[-1]
        anteil = Fraction(
            (datum - daten[nach - 1]).days, (daten[nach] - daten[nach - 1]).days
        )
        return cent(staende[nach - 1] + (staende[nach] - staende[nach - 1]) * anteil)

    def werte(self, stichtag: date, ende: date | None) -> Kilometerwerte:
        """Kennzahlen zum Stichtag; `ende` ist das noch nicht erreichte Ende."""
        punkte = self.bis(stichtag)
        aktuell = max(p.km for p in punkte)
        werte = (None, None, None)
        prognose = None
        # Außer dem Beginn muss eine Messung vorliegen.
        if len(punkte) > 1:
            letzte = max(punkte, key=lambda p: (p.datum, p.km))
            je_tag = Fraction(
                letzte.km - self.km_beginn, besitztage(self.beginn, letzte.datum)
            )
            werte = (
                satz(je_tag),
                satz(je_tag * TAGE_JE_MONAT),
                satz(je_tag * TAGE_JE_JAHR),
            )
            if ende is not None:
                prognose = cent(letzte.km + je_tag * (ende - letzte.datum).days)
        return Kilometerwerte(
            self.km_beginn, aktuell, aktuell - self.km_beginn, *werte, prognose
        )
