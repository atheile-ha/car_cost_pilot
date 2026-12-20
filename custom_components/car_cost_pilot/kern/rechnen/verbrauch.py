"""Kraftstoffverbrauch von Volltankung zu Volltankung (R5, G4)."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction

from .typen import Hinweis, Segment, Tankung, Verbrauchswerte, Zwischenstueck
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


def _tankinhalt(t: Tankung, tankvolumen: int | None) -> tuple[int, bool] | None:
    """Tankinhalt nach der Tankung in ml und ob er aus einem Füllstand stammt (R5a).

    `None`: die Tankung ist kein Messpunkt. Ohne Tankvolumen zählt nur die
    Volltankung; ihr Inhalt kürzt sich im Zwischenstück heraus.
    """
    if t.voll and "tankinhalt_geschaetzt" not in t.merker:
        return (tankvolumen or 0), False
    if tankvolumen is None:
        return None
    if t.fuellstand_prozent is not None:
        return tankvolumen * t.fuellstand_prozent // 100, True
    if t.fuellstand_vorher_prozent is not None:
        return tankvolumen * t.fuellstand_vorher_prozent // 100 + t.menge_ml, True
    return None


def zwischenstuecke(
    tankungen: Sequence[Tankung], tankvolumen: int | None
) -> tuple[tuple[Zwischenstueck, ...], list[Hinweis]]:
    """Strecken zwischen Messpunkten, auch mit Füllstand (R5a); ändert R5 nicht."""
    meldungen: list[Hinweis] = []
    if tankvolumen is None and any(
        t.fuellstand_prozent is not None or t.fuellstand_vorher_prozent is not None
        for t in tankungen
    ):
        meldungen.append(Hinweis("tankvolumen_fehlt"))
    ergebnis: list[Zwischenstueck] = []
    start: tuple[Tankung, int, bool] | None = None
    menge = 0
    for tankung in tankungen:
        punkt = _tankinhalt(tankung, tankvolumen)
        if start is None:
            if punkt is not None and tankung.voll:
                start = (tankung, *punkt)
            continue
        menge += tankung.menge_ml
        if punkt is None:
            continue
        erste, inhalt_start, aus_start = start
        km = tankung.km - erste.km
        liter = inhalt_start - punkt[0] + menge
        grund = (
            "liter_nicht_positiv"
            if liter <= 0
            else "km_nicht_positiv"
            if km <= 0
            else None
        )
        ergebnis.append(
            Zwischenstueck(
                start_id=erste.id,
                ende_id=tankung.id,
                km=km,
                liter_ml=liter,
                l_100km=None if grund else satz(_l_100km(liter, km)),
                aus_fuellstand=aus_start or punkt[1],
                ausgeschlossen=grund,
            )
        )
        start, menge = (tankung, *punkt), 0
    return tuple(ergebnis), meldungen


def real(werte: Sequence[Segment]) -> Fraction | None:
    """Σ Liter / Σ km in L/100 km."""
    if not werte:
        return None
    return _l_100km(sum(s.menge_ml for s in werte), sum(s.km for s in werte))


def _gerundet(wert: Fraction | None) -> Decimal | None:
    return None if wert is None else satz(wert)


def verbrauchswerte(
    tankungen: Sequence[Tankung], anzeige_bezug: str, tankvolumen: int | None = None
) -> tuple[Verbrauchswerte, list[Hinweis]]:
    """Verbrauch, Anzeige-Vergleich, Extremwerte und Preis je Liter."""
    alle, meldungen = segmente(tankungen)
    stuecke, stueck_meldungen = zwischenstuecke(tankungen, tankvolumen)
    meldungen += stueck_meldungen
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
            zwischenstuecke=stuecke,
        ),
        meldungen,
    )
