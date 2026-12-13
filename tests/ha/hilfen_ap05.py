"""Hilfen für Export, Import und Aktionen (AP5). Alle Werte sind erfunden."""

from __future__ import annotations

import json
from pathlib import Path

from homeassistant.core import Context

from .hilfen_ha import DOMAIN
from .hilfen_ws import FAHRZEUG

WURZEL = Path(__file__).resolve().parents[2]
TEXTE_DE = WURZEL / "custom_components" / DOMAIN / "translations" / "de.json"
DEMODATEN = WURZEL / "demodaten" / "demodaten.json"
IMPORT_URL = "/api/car_cost_pilot/import"

# Tabellenreihenfolge des Formats (AP05 Teil C)
TABELLEN = (
    "fahrzeug",
    "besitz",
    "regel",
    "restwert",
    "tankung",
    "kostenposten",
    "staffel",
    "ladung",
    "bordcomputer",
    "einstellung",
    "berechtigung",
)
METASPALTEN = {
    "erstellt_am",
    "erstellt_von",
    "geaendert_am",
    "geaendert_von",
    "quelle",
    "geloescht_am",
}


def fehlertext(fehler: Exception) -> str:
    """Text, den der Aufrufer zu sehen bekommt.

    Aktionen dürfen den Text direkt oder über einen Übersetzungsschlüssel liefern.
    """
    schluessel = getattr(fehler, "translation_key", None)
    if schluessel:
        texte = json.loads(TEXTE_DE.read_text(encoding="utf-8"))
        eintrag = texte.get("exceptions", {}).get(schluessel)
        if eintrag:
            return eintrag["message"]
    return str(fehler)


async def aktion(umgebung, name: str, daten: dict | None = None, **optionen):
    """Aktion als Admin der Umgebung aufrufen, sofern kein Kontext vorgegeben ist."""
    optionen.setdefault("context", Context(user_id=umgebung.benutzer["admin"].id))
    return await umgebung.hass.services.async_call(
        DOMAIN, name, daten or {}, blocking=True, **optionen
    )


def datei(tabellen: dict | None = None, **kopf) -> dict:
    """Importdatei im Format aus AP05 Teil C."""
    inhalt = {
        "format": "car_cost_pilot",
        "version": 1,
        "schema_version": 1,
        "erstellt": "2030-01-01T10:00:00Z",
        "synthetisch": True,
        "tabellen": {name: [] for name in TABELLEN},
    } | kopf
    inhalt["tabellen"] |= tabellen or {}
    return inhalt


def kennung(nummer: int) -> str:
    return f"a0000000-0000-4000-8000-{nummer:012d}"


def fahrzeugzeile(nummer: int = 1, **abweichungen) -> dict:
    return {"id": kennung(nummer)} | FAHRZEUG | abweichungen


async def hochladen(client, inhalt) -> tuple[int, dict | None]:
    """Datei hochladen; liefert Status und, falls JSON, die Antwort."""
    if not isinstance(inhalt, bytes):
        inhalt = json.dumps(inhalt, ensure_ascii=False).encode()
    antwort = await client.post(IMPORT_URL, data=inhalt)
    try:
        koerper = await antwort.json(content_type=None)
    except ValueError:
        koerper = None
    return antwort.status, koerper


async def vorschau(client, inhalt) -> dict:
    """Vorschau einer lesbaren Datei."""
    status, koerper = await hochladen(client, inhalt)
    assert status == 200, (status, koerper)
    assert set(koerper) == {"import_id", "gueltig_bis", "pruefbericht"}
    return koerper


def zaehler(bericht: dict, tabelle: str) -> dict:
    leer = {"neu": 0, "unveraendert": 0, "konflikt": 0, "fehler": 0}
    return leer | bericht["tabellen"].get(tabelle, {})


def neu_je_tabelle(ergebnis: dict) -> dict[str, int]:
    """„Zählwerte je Tabelle“: Anzahl neu angelegter Zeilen."""
    tabellen = ergebnis.get("tabellen", ergebnis)
    return {name: tabellen[name]["neu"] if name in tabellen else 0 for name in TABELLEN}
