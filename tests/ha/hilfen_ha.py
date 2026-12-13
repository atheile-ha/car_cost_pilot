"""Hilfen für die Adapter-Tests (AP4). Alle Werte sind erfunden."""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.json import json_dumps
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.car_cost_pilot.kern.daten import zugriff
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

DOMAIN = "car_cost_pilot"
LOGGER = "custom_components.car_cost_pilot"
START_HINWEISE = (
    "startpruefung_fehlgeschlagen",
    "migration_fehlgeschlagen",
    "migration_angehalten",
)
ALLE_HINWEISE = (
    *START_HINWEISE,
    "tagesaufgaben_fehlgeschlagen",
    "regel_ungueltig",
)
ZEIT_VORBEREITUNG = datetime(2030, 1, 2, 8, 0, tzinfo=UTC)


def db_pfad(hass) -> Path:
    """Ort der Datenbank laut Datenmodell §1."""
    return Path(hass.config.config_dir) / DOMAIN / f"{DOMAIN}.db"


def kontext(
    benutzer: str | None = "c0" * 16,
    zeitpunkt: datetime = ZEIT_VORBEREITUNG,
    quelle: str = "manuell",
) -> zugriff.Kontext:
    return zugriff.Kontext(benutzer=benutzer, zeitpunkt=zeitpunkt, quelle=quelle)


def eintrag_anlegen(hass) -> MockConfigEntry:
    eintrag = MockConfigEntry(domain=DOMAIN, title="Car Cost Pilot")
    eintrag.add_to_hass(hass)
    return eintrag


async def einrichten(hass, eintrag=None, warten: bool = True) -> MockConfigEntry:
    """Eintrag einrichten; mit `warten` auch den Lauf nach dem Start abwarten."""
    eintrag = eintrag or eintrag_anlegen(hass)
    await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done(wait_background_tasks=warten)
    return eintrag


async def im_thread(eintrag, funktion, *args, **kwargs):
    """Funktion der Datenbankschicht über den Datenbank-Thread des Eintrags ausführen."""
    future = eintrag.runtime_data.datenbank.ausfuehren(
        lambda v: funktion(v, *args, **kwargs)
    )
    return await asyncio.wrap_future(future)


def _vorbereiten(pfad: Path, schritte, uhr) -> list:
    datenbank = Datenbank(pfad, uhr=uhr)
    datenbank.oeffnen()
    try:
        return [
            datenbank.ausfuehren(schritt).result(timeout=10) for schritt in schritte
        ]
    finally:
        datenbank.schliessen()


async def vorbereiten(hass, *schritte, uhr=lambda: ZEIT_VORBEREITUNG) -> list:
    """Datenbank vor dem Einrichten mit der Schicht anlegen und füllen."""
    return await hass.async_add_executor_job(_vorbereiten, db_pfad(hass), schritte, uhr)


def _roh(pfad: Path, sql: str, parameter=()) -> list[tuple]:
    verbindung = sqlite3.connect(pfad)
    try:
        ergebnis = verbindung.execute(sql, parameter).fetchall()
        verbindung.commit()
        return ergebnis
    finally:
        verbindung.close()


async def roh(hass, sql: str, parameter=()) -> list[tuple]:
    """Datei ohne die Schicht lesen oder ändern (Prüfung von außen)."""
    return await hass.async_add_executor_job(_roh, db_pfad(hass), sql, parameter)


def hinweis(hass, kennung: str):
    return ir.async_get(hass).async_get_issue(DOMAIN, kennung)


def offene_hinweise(hass) -> set[str]:
    return {
        kennung for (domain, kennung) in ir.async_get(hass).issues if domain == DOMAIN
    }


def als_json(daten) -> dict:
    """So serialisieren, wie Home Assistant die Diagnose ausliefert."""
    return json.loads(json_dumps(daten))


def zeilen_der_integration(caplog) -> list[logging.LogRecord]:
    return [satz for satz in caplog.records if satz.name.startswith(LOGGER)]


def gesamter_logtext(caplog) -> str:
    """Alle Log-Ausgaben einschließlich Tracebacks als ein Text."""
    return "\n".join(
        [satz.getMessage() for satz in caplog.records]
        + [caplog.text]
        + [repr(satz.exc_info) for satz in caplog.records if satz.exc_info]
    )
