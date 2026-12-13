"""Leasing-Staffel und Nachzahlung (R9)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from fractions import Fraction

from .zahlen import cent

_SCHRITT = ("schritt_ueber_km", "schritt_cent", "schritt_km")


def staffel_aufschlag_cent(stufen: Sequence[Mapping[str, int]], km: int) -> int:
    """Aufschlag je Monat für die bei Rückgabe gefahrenen Kilometer."""
    erreicht = [s for s in stufen if s["ab_km"] <= km]
    if not erreicht:
        return 0
    stufe = max(erreicht, key=lambda s: s["ab_km"])
    aufschlag = stufe["aufschlag_cent"]
    if all(name in stufe for name in _SCHRITT) and km > stufe["schritt_ueber_km"]:
        angefangen = -(-(km - stufe["schritt_ueber_km"]) // stufe["schritt_km"])
        aufschlag += angefangen * stufe["schritt_cent"]
    return aufschlag


def nutzungstage(beginn: date, ende: date) -> int:
    """Tage der Nutzung, Beginn und Ende eingeschlossen."""
    return (ende - beginn).days + 1


def nachzahlung_cent(
    aufschlag_cent: int, beginn: date, ende: date, basis_tage: int = 365
) -> int:
    """Aufschlag je Monat × 12 × Nutzungstage / Basistage."""
    return cent(Fraction(aufschlag_cent * 12 * nutzungstage(beginn, ende), basis_tage))
