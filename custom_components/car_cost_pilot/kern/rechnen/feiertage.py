"""Bundesweite Feiertage und Werktage."""

from __future__ import annotations

from datetime import date, timedelta


def ostersonntag(jahr: int) -> date:
    """Gregorianischer Ostersonntag."""
    a = jahr % 19
    b, c = divmod(jahr, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    wochentag = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * wochentag) // 433
    monat = (h + wochentag - 7 * m + 90) // 25
    tag = (h + wochentag - 7 * m + 33 * monat + 19) % 32
    return date(jahr, monat, tag)


def feiertage(jahr: int) -> set[date]:
    """Feiertage, die in allen Bundesländern gelten."""
    ostern = ostersonntag(jahr)
    fest = ((1, 1), (5, 1), (10, 3), (12, 25), (12, 26))
    beweglich = (-2, 1, 39, 50)
    return {date(jahr, monat, tag) for monat, tag in fest} | {
        ostern + timedelta(days=abstand) for abstand in beweglich
    }


def erster_werktag(tag: date) -> date:
    """Der erste Werktag (Montag bis Freitag ohne Feiertag) ab `tag`."""
    while tag.weekday() > 4 or tag in feiertage(tag.year):
        tag += timedelta(days=1)
    return tag
