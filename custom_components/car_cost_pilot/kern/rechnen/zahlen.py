"""Kaufmännische Rundung und Fremdwährung."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from .typen import UngueltigeEingabe

_STELLEN = 6


def cent(wert: int | Fraction | Decimal) -> int:
    """Auf ganze Cent runden; bei ,5 weg von null."""
    bruch = Fraction(wert)
    betrag = (abs(bruch.numerator) * 2 + bruch.denominator) // (2 * bruch.denominator)
    return betrag if bruch.numerator >= 0 else -betrag


def satz(wert: int | Fraction | Decimal) -> Decimal:
    """Kennzahl mit sechs Nachkommastellen."""
    return Decimal(f"{cent(Fraction(wert) * 10**_STELLEN)}E-{_STELLEN}")


def eur_cent(original_betrag_cent: int, kurs_eur: Decimal) -> int:
    """Fremdwährungsbetrag in Euro-Cent; `kurs_eur` = Euro je Einheit."""
    if kurs_eur <= 0:
        raise UngueltigeEingabe("Der Kurs muss größer als null sein.")
    return cent(original_betrag_cent * Fraction(kurs_eur))
