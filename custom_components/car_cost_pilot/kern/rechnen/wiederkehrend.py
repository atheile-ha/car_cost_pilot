"""Fälligkeiten wiederkehrender Posten (R10)."""

from __future__ import annotations

from datetime import date, timedelta

from .typen import Faelligkeit, Regel
from .zeit import monate_addieren, tag_im_monat


def _betrag(betraege: list[tuple[date, int]], datum: date) -> int:
    """Jüngster Eintrag bis zum Termin, davor der erste."""
    gueltig = [betrag for ab, betrag in betraege if ab <= datum]
    return gueltig[-1] if gueltig else betraege[0][1]


def faelligkeiten(regel: Regel, bis: date) -> list[Faelligkeit]:
    """Alle Termine bis `bis` und bis zum Ende der Regel."""
    grenze = bis if regel.ende is None else min(bis, regel.ende)
    betraege = sorted(regel.betraege)
    monat = regel.start.replace(day=1)
    if tag_im_monat(monat.year, monat.month, regel.faelligkeitstag) < regel.start:
        monat = monate_addieren(monat, 1)

    def termin(nummer: int) -> date:
        folge = monate_addieren(monat, nummer * regel.intervall_monate)
        return tag_im_monat(folge.year, folge.month, regel.faelligkeitstag)

    ergebnis = []
    nummer = 0
    while (datum := termin(nummer)) <= grenze:
        von = bis_tag = None
        if regel.leistungszeitraum:
            von, bis_tag = datum, termin(nummer + 1) - timedelta(days=1)
        ergebnis.append(
            Faelligkeit(
                datum=datum,
                betrag_cent=_betrag(betraege, datum),
                leistung_von=von,
                leistung_bis=bis_tag,
                status="gebucht" if regel.modus == "automatisch" else "offen",
            )
        )
        nummer += 1
    return ergebnis
