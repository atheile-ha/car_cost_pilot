"""Erzeugt gültige und gezielt beschädigte JPEG-Dateien für die Bildtests (AP7c).

Alle Bilder entstehen zur Laufzeit mit Pillow; es werden keine Dateien eingecheckt.
"""

from __future__ import annotations

import base64
import io

from PIL import Image


def jpeg(breite: int, hoehe: int, *, progressiv: bool = False, qualitaet: int = 70):
    """Gültige JPEG-Bytes ohne Zusatzsegmente (Pillow schreibt JFIF)."""
    bild = Image.new("RGB", (breite, hoehe))
    bild.putdata(
        [
            (x * 255 // breite, y * 255 // hoehe, (x + y) % 256)
            for y in range(hoehe)
            for x in range(breite)
        ]
    )
    puffer = io.BytesIO()
    bild.save(puffer, "JPEG", quality=qualitaet, progressive=progressiv)
    return puffer.getvalue()


def b64(daten: bytes) -> str:
    return base64.b64encode(daten).decode("ascii")


def jpeg_base64(breite: int, hoehe: int, **kwargs) -> str:
    return b64(jpeg(breite, hoehe, **kwargs))


def mit_segment(daten: bytes, marke: int, nutzlast: bytes) -> bytes:
    """Fügt direkt nach SOI ein Segment ein (z. B. 0xE1 für Exif, 0xFE für COM)."""
    laenge = (len(nutzlast) + 2).to_bytes(2, "big")
    return daten[:2] + bytes([0xFF, marke]) + laenge + nutzlast + daten[2:]


def png(breite: int = 32, hoehe: int = 32) -> bytes:
    puffer = io.BytesIO()
    Image.new("RGB", (breite, hoehe)).save(puffer, "PNG")
    return puffer.getvalue()
