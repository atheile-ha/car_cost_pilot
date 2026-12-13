"""Restwert und Wertverlust bei Kauf (R4, E2, G5)."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterable
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction

from .typen import Besitz, Hinweis, Restwert, Wertverlustwerte
from .zahlen import cent
from .zeit import monate_addieren

_GENAUIGKEIT = 34


class Restwertkurve:
    """Kaufpreis, Restwert-Messpunkte und gegebenenfalls Verkaufspreis."""

    def __init__(
        self,
        besitz: Besitz,
        restwerte: Iterable[Restwert],
        verkauft: bool,
        naechster_beginn: date | None,
    ) -> None:
        """`verkauft`: der Besitz ist heute beendet."""
        self.beginn = besitz.beginn
        self.kaufpreis = besitz.kaufpreis_cent
        self.verkauf = None
        self.meldungen: list[Hinweis] = []
        if verkauft and besitz.verkaufspreis_cent is not None:
            self.verkauf = (besitz.ende, besitz.verkaufspreis_cent)
        if verkauft and besitz.verkaufspreis_cent is None:
            self.meldungen.append(Hinweis("verkaufspreis_fehlt", besitz.id))

        je_datum: dict[date, Restwert] = {}
        for r in sorted(restwerte, key=lambda r: (r.datum, r.erstellt_am, r.id)):
            if (
                r.datum <= besitz.beginn
                or (verkauft and r.datum > besitz.ende)
                or (naechster_beginn is not None and r.datum >= naechster_beginn)
            ):
                self.meldungen.append(Hinweis("restwert_ignoriert", r.id))
                continue
            if r.datum in je_datum:
                self.meldungen.append(Hinweis("restwert_doppelt", je_datum[r.datum].id))
            je_datum[r.datum] = r
        self.letzter_messpunkt = max(je_datum, default=None)

        if not je_datum and self.verkauf is None:
            self.meldungen.append(Hinweis("restwert_fehlt", besitz.id))

        punkte = {datum: r.wert_cent for datum, r in je_datum.items()}
        if self.verkauf is not None:
            punkte = {d: w for d, w in punkte.items() if d < besitz.ende}
            punkte[besitz.ende] = self.verkauf[1]
        punkte[besitz.beginn] = self.kaufpreis
        self.daten = sorted(punkte)
        self.werte = [punkte[datum] for datum in self.daten]

    def _wert(self, datum: date) -> int | Fraction | Decimal:
        if self.verkauf is not None and datum >= self.verkauf[0]:
            return self.verkauf[1]
        if datum <= self.beginn:
            return self.kaufpreis
        nach = bisect_left(self.daten, datum)
        if nach < len(self.daten):
            t0, t1 = self.daten[nach - 1], self.daten[nach]
            v0, v1 = self.werte[nach - 1], self.werte[nach]
            return v0 + (v1 - v0) * Fraction((datum - t0).days, (t1 - t0).days)
        return self._fortschreiben(datum)

    def _fortschreiben(self, datum: date) -> int | Decimal:
        """Verlust mit der Durchschnittsrate seit dem Kauf weiterführen."""
        letztes, wert = self.daten[-1], self.werte[-1]
        # Deckt auch „nur der Kauf“ und den Kaufpreis null ab.
        if wert >= self.kaufpreis or wert == 0:
            return wert
        with localcontext() as kontext:
            kontext.prec = _GENAUIGKEIT
            rate = Decimal(wert) / Decimal(self.kaufpreis)
            anteil = Decimal((datum - letztes).days) / Decimal(
                (letztes - self.beginn).days
            )
            return wert * rate**anteil

    def werte_am(self, stichtag: date, beendet: bool) -> Wertverlustwerte:
        """Restwert und Wertverlust zum Stichtag."""
        restwert = cent(self._wert(stichtag))
        return Wertverlustwerte(
            restwert,
            self.kaufpreis - restwert,
            not (beendet and self.verkauf is not None),
        )

    def hinweise(self, stichtag: date, beendet: bool) -> list[Hinweis]:
        """Meldungen zu den Messpunkten."""
        meldungen = list(self.meldungen)
        if (
            not beendet
            and self.letzter_messpunkt is not None
            and self.letzter_messpunkt < monate_addieren(stichtag, -12)
        ):
            meldungen.append(Hinweis("restwert_veraltet"))
        return meldungen
