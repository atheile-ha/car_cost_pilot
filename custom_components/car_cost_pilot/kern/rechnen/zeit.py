"""Besitztage, Monate und Jahre (R1)."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from fractions import Fraction

from .typen import UngueltigeEingabe

TAGE_JE_JAHR = Fraction(36525, 100)
TAGE_JE_MONAT = TAGE_JE_JAHR / 12


def tag_im_monat(jahr: int, monat: int, tag: int) -> date:
    """Datum mit diesem Tag; fehlt er im Monat, der Monatsletzte."""
    return date(jahr, monat, min(tag, monthrange(jahr, monat)[1]))


def monate_addieren(datum: date, monate: int) -> date:
    """Kalendermonate addieren und auf den Monatsletzten begrenzen."""
    jahr, monat = divmod(datum.year * 12 + datum.month - 1 + monate, 12)
    return tag_im_monat(jahr, monat + 1, datum.day)


def besitztage(beginn: date, stichtag: date) -> int:
    """Tage vom Beginn bis zum Stichtag, beide eingeschlossen."""
    if stichtag < beginn:
        raise UngueltigeEingabe("Der Stichtag liegt vor dem Beginn.")
    return (stichtag - beginn).days + 1


def besitzmonate(beginn: date, stichtag: date) -> tuple[int, int]:
    """Volle Kalendermonate und Resttage; nur für die Anzeige."""
    folgetag = stichtag + timedelta(days=1)
    monate = (folgetag.year - beginn.year) * 12 + folgetag.month - beginn.month
    if monate_addieren(beginn, monate) > folgetag:
        monate -= 1
    return monate, (stichtag - monate_addieren(beginn, monate)).days + 1
