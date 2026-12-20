"""Fahrzeugfoto: eigener JPEG-Parser und Zugriff auf die Tabelle `fahrzeugbild`.

Ein Foto liegt in zwei Größen in der Datenbank. Der Parser lässt nur Segmente zu, die
keine Metadaten tragen (kein Exif, XMP, GPS, Kommentar). Fehler nennen nur einen festen
Grund, nie Inhalt der Datei. Alle Funktionen laufen im Datenbank-Thread.
"""

from __future__ import annotations

import base64
import binascii
import sqlite3
from typing import Final

from . import protokoll, zugriff
from .fehler import NICHT_VORHANDEN, NichtGefunden, UngueltigeDaten, regelverstoss

MAX_KLEIN: Final = 61440
MAX_GROSS: Final = 409600
_SEITEN: Final = {"klein": (16, 320, MAX_KLEIN), "gross": (16, 960, MAX_GROSS)}
# SOF0, SOF1, SOF2
_SOF = (0xC0, 0xC1, 0xC2)
# DQT, DHT, DRI
_MIT_LAENGE = (0xDB, 0xC4, 0xDD)
_APP0 = 0xE0
_SOS = 0xDA
_EOI = 0xD9
_TOLERANZ_PROZENT = 2


def _fehler(grund: str) -> UngueltigeDaten:
    return UngueltigeDaten(f"Ungültiges Foto: {grund}.")


def _segmentlaenge(daten: bytes, pos: int) -> int:
    """Länge eines Segments ab der Längenangabe; muss in die Datei passen."""
    if pos + 2 > len(daten):
        raise _fehler("kein_jpeg")
    laenge = int.from_bytes(daten[pos : pos + 2], "big")
    if laenge < 2 or pos + laenge > len(daten):
        raise _fehler("kein_jpeg")
    return laenge


def _nach_scan(daten: bytes, pos: int) -> int:
    """Position der nächsten Marke nach den Bilddaten eines Scans."""
    while True:
        treffer = daten.find(b"\xff", pos)
        if treffer < 0 or treffer + 1 >= len(daten):
            raise _fehler("kein_jpeg")
        folge = daten[treffer + 1]
        if folge == 0x00 or 0xD0 <= folge <= 0xD7:
            pos = treffer + 2
        elif folge == 0xFF:
            pos = treffer + 1
        else:
            return treffer


def _masse(daten: bytes) -> tuple[int, int]:
    """Segmente durchlaufen; liefert (Breite, Höhe) aus dem SOF-Segment."""
    ende = len(daten) - 2
    pos = 2
    masse: tuple[int, int] | None = None
    scans = 0
    while pos < ende:
        if daten[pos] != 0xFF:
            raise _fehler("kein_jpeg")
        marke = daten[pos + 1]
        if marke == 0xFF:
            pos += 1
            continue
        pos += 2
        if marke in _SOF:
            laenge = _segmentlaenge(daten, pos)
            if masse is not None or laenge < 8:
                raise _fehler("kein_jpeg")
            hoehe = int.from_bytes(daten[pos + 3 : pos + 5], "big")
            breite = int.from_bytes(daten[pos + 5 : pos + 7], "big")
            masse = (breite, hoehe)
            pos += laenge
        elif marke in _MIT_LAENGE or marke == _APP0:
            pos += _segmentlaenge(daten, pos)
        elif marke == _SOS:
            if masse is None:
                raise _fehler("kein_jpeg")
            scans += 1
            pos = _nach_scan(daten, pos + _segmentlaenge(daten, pos))
        elif 0xE1 <= marke <= 0xEF or marke == 0xFE:
            raise _fehler("metadaten")
        else:
            raise _fehler("kein_jpeg")
    if pos != ende or masse is None or scans == 0:
        raise _fehler("kein_jpeg")
    return masse


def pruefen(text: object, teil: str) -> tuple[bytes, int, int]:
    """Base64-Text eines Fotos prüfen; liefert (Bytes, Breite, Höhe)."""
    kleinste, groesste, max_bytes = _SEITEN[teil]
    if not isinstance(text, str):
        raise _fehler("kein_jpeg")
    try:
        daten = base64.b64decode(text.encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError):
        raise _fehler("kein_jpeg") from None
    if len(daten) > max_bytes:
        raise _fehler("zu_gross")
    if len(daten) < 6 or daten[:3] != b"\xff\xd8\xff" or daten[-2:] != b"\xff\xd9":
        raise _fehler("kein_jpeg")
    breite, hoehe = _masse(daten)
    if not (kleinste <= breite <= groesste and kleinste <= hoehe <= groesste):
        raise _fehler("masse")
    return daten, breite, hoehe


def paar_pruefen(klein: object, gross: object) -> tuple[tuple, tuple]:
    """Beide Größen prüfen; das Seitenverhältnis darf um 2 % abweichen."""
    k = pruefen(klein, "klein")
    g = pruefen(gross, "gross")
    if abs(k[1] * g[2] - g[1] * k[2]) * 100 > _TOLERANZ_PROZENT * g[1] * k[2]:
        raise _fehler("masse")
    return k, g


def _als_text(daten: bytes) -> str:
    return base64.b64encode(daten).decode("ascii")


def _angaben(zeile: tuple) -> dict:
    return {"klein_bytes": zeile[0], "gross_bytes": zeile[1]}


def _sichtbar(v: sqlite3.Connection, fahrzeug_id: str) -> None:
    zugriff.lesen(v, "fahrzeug", fahrzeug_id)


def klein_lesen(v: sqlite3.Connection, fahrzeug_ids: list[str] | None) -> dict:
    """Kleine Fotos der Fahrzeuge außerhalb des Papierkorbs, als Data-URL."""
    zeilen = v.execute(
        "SELECT b.fahrzeug_id, b.klein FROM fahrzeugbild b"
        " JOIN fahrzeug f ON f.id = b.fahrzeug_id WHERE f.geloescht_am IS NULL"
        " ORDER BY b.fahrzeug_id"
    ).fetchall()
    return {
        kennung: "data:image/jpeg;base64," + _als_text(daten)
        for kennung, daten in zeilen
        if fahrzeug_ids is None or kennung in fahrzeug_ids
    }


def gross_lesen(v: sqlite3.Connection, fahrzeug_id: str) -> str:
    _sichtbar(v, fahrzeug_id)
    zeile = v.execute(
        "SELECT gross FROM fahrzeugbild WHERE fahrzeug_id = ?", (fahrzeug_id,)
    ).fetchone()
    if zeile is None:
        raise NichtGefunden(NICHT_VORHANDEN)
    return "data:image/jpeg;base64," + _als_text(zeile[0])


def _vorher(v: sqlite3.Connection, fahrzeug_id: str) -> dict | None:
    zeile = v.execute(
        "SELECT length(klein), length(gross) FROM fahrzeugbild WHERE fahrzeug_id = ?",
        (fahrzeug_id,),
    ).fetchone()
    return None if zeile is None else _angaben(zeile)


def speichern(
    v: sqlite3.Connection,
    fahrzeug_id: str,
    klein: object,
    gross: object,
    kontext: zugriff.Kontext,
) -> None:
    """Foto prüfen und anlegen oder ersetzen; protokolliert nur Größen."""
    _sichtbar(v, fahrzeug_id)
    (kd, kb, kh), (gd, gb, gh) = paar_pruefen(klein, gross)
    vorher = _vorher(v, fahrzeug_id)
    with regelverstoss():
        v.execute(
            "INSERT OR REPLACE INTO fahrzeugbild"
            " (fahrzeug_id, klein, gross, geaendert_am, geaendert_von)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                fahrzeug_id,
                kd,
                gd,
                protokoll.utc_text(kontext.zeitpunkt),
                kontext.benutzer,
            ),
        )
    nachher = {
        "klein_bytes": len(kd),
        "klein_pixel": [kb, kh],
        "gross_bytes": len(gd),
        "gross_pixel": [gb, gh],
    }
    protokoll.eintragen(
        v,
        "anlegen" if vorher is None else "aendern",
        "fahrzeugbild",
        fahrzeug_id,
        vorher,
        nachher,
        kontext,
    )


def loeschen(v: sqlite3.Connection, fahrzeug_id: str, kontext: zugriff.Kontext) -> None:
    _sichtbar(v, fahrzeug_id)
    vorher = _vorher(v, fahrzeug_id)
    if vorher is None:
        raise NichtGefunden(NICHT_VORHANDEN)
    v.execute("DELETE FROM fahrzeugbild WHERE fahrzeug_id = ?", (fahrzeug_id,))
    protokoll.eintragen(
        v, "loeschen", "fahrzeugbild", fahrzeug_id, vorher, None, kontext
    )


def fuer_export(v: sqlite3.Connection, fahrzeug_id: str) -> dict | None:
    zeile = v.execute(
        "SELECT klein, gross FROM fahrzeugbild WHERE fahrzeug_id = ?", (fahrzeug_id,)
    ).fetchone()
    if zeile is None:
        return None
    return {"klein": _als_text(zeile[0]), "gross": _als_text(zeile[1])}
