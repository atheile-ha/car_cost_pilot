"""Fehler 001 (AP0-Abnahme): HACS-Prüfung der CI scheitert an fehlenden Markenbildern.

Erwartet: Die HACS-Prüfung findet die Markenbilder im Repository unter
`custom_components/car_cost_pilot/brand/icon.png` (quadratisches PNG, 256 x 256
Pixel, Vorgabe der Home-Assistant-Markenbilder).
Tatsächlich: „The repository does not provide brand assets“.
"""

from __future__ import annotations

import struct
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
SYMBOL = WURZEL / "custom_components" / "car_cost_pilot" / "brand" / "icon.png"
PNG_SIGNATUR = b"\x89PNG\r\n\x1a\n"


def _png_kopf(pfad: Path) -> tuple[bytes, bytes, int, int]:
    """Signatur, erster Blocktyp sowie Breite und Höhe aus dem IHDR-Block."""
    daten = pfad.read_bytes()[:24]
    breite, hoehe = struct.unpack(">II", daten[16:24])
    return daten[:8], daten[12:16], breite, hoehe


def test_fehler_001_markenbild_vorhanden():
    assert SYMBOL.is_file()


def test_fehler_001_markenbild_ist_png_mit_256_pixeln():
    signatur, block, breite, hoehe = _png_kopf(SYMBOL)
    assert signatur == PNG_SIGNATUR
    assert block == b"IHDR"
    assert (breite, hoehe) == (256, 256)
