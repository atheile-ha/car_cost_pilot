"""Kraftstoffverbrauch von Volltankung zu Volltankung (R5, G4)."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction

from .typen import Hinweis, Segment, Tankung, Verbrauchswerte
from .zahlen import satz


def sortiert(tankungen: Sequence[Tankung]) -> list[Tankung]:
    """Reihenfolge der Auswertung."""
    return sorted(tankungen, key=lambda t: (t.zeitpunkt, t.km, t.id))


def _l_100km(menge_ml: int, km: int) -> Fraction:
    return Fraction(menge_ml, 10 * km)


def segmente(tankungen: Sequence[Tankung]) -> tuple[list[Segment], list[Hinweis]]:
    """Gültige Segmente aus sortierten Tankungen."""
    ergebnis: list[Segment] = []
    meldungen: list[Hinweis] = []
    start: Tankung | None = None
    offen: list[Tankung] = []
    for tankung in tankungen:
        if start is None:
            if tankung.voll:
                start = tankung
            else:
                meldungen.append(Hinweis("tankung_vor_referenz", tankung.id))
            continue
        offen.append(tankung)
        if not tankung.voll:
            continue
        km = tankung.km - start.km
        if km <= 0:
            meldungen.append(Hinweis("segment_km_ungueltig", tankung.id))
        else:
            menge = sum(t.menge_ml for t in offen)
            ergebnis.append(
                Segment(
                    start_id=start.id,
                    ende_id=tankung.id,
                    km=km,
                    menge_ml=menge,
                    betrag_cent=sum(t.betrag_cent for t in offen),
                    l_100km=satz(_l_100km(menge, km)),
                    anzeige=tankung.anzeige_verbrauch,
                    gemerkt=any(t.merker for t in offen),
                )
            )
        start, offen = tankung, []
    return ergebnis, meldungen


def real(werte: Sequence[Segment]) -> Fraction | None:
    """Σ Liter / Σ km in L/100 km."""
    if not werte:
        return None
    return _l_100km(sum(s.menge_ml for s in werte), sum(s.km for s in werte))


def _gerundet(wert: Fraction | None) -> Decimal | None:
    return None if wert is None else satz(wert)


def verbrauchswerte(
    tankungen: Sequence[Tankung], anzeige_bezug: str
) -> tuple[Verbrauchswerte, list[Hinweis]]:
    """Verbrauch, Anzeige-Vergleich, Extremwerte und Preis je Liter."""
    alle, meldungen = segmente(tankungen)
    ohne_merker = [s for s in alle if not s.gemerkt]

    anzeige = vergleich = abweichung = prozent = None
    if anzeige_bezug == "reset":
        meldungen.append(Hinweis("anzeige_bezug_reset"))
    else:
        mit_anzeige = [s for s in ohne_merker if s.anzeige is not None]
        if mit_anzeige:
            anzeige = sum(Fraction(s.anzeige) * s.km for s in mit_anzeige) / sum(
                s.km for s in mit_anzeige
            )
            vergleich = real(mit_anzeige)
            abweichung = anzeige - vergleich
            prozent = abweichung / vergleich * 100

    def je_km(s: Segment) -> Fraction:
        return _l_100km(s.menge_ml, s.km)

    menge = sum(t.menge_ml for t in tankungen)
    preis = (
        satz(Fraction(sum(t.betrag_cent for t in tankungen) * 1000, menge))
        if menge
        else None
    )
    return (
        Verbrauchswerte(
            segmente=alle,
            real_l_100km=_gerundet(real(alle)),
            anzeige_l_100km=_gerundet(anzeige),
            vergleich_real_l_100km=_gerundet(vergleich),
            abweichung_l_100km=_gerundet(abweichung),
            abweichung_prozent=_gerundet(prozent),
            min_segment=min(ohne_merker, key=je_km, default=None),
            max_segment=max(ohne_merker, key=je_km, default=None),
            preis_je_liter_cent=preis,
        ),
        meldungen,
    )
