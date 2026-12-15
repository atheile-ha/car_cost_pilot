"""FIX-007: Aktion `import_ausfuehren` mit `return_response` und der echten Demodatei.

Ablauf wie in `dev/demodaten-einspielen.sh`: Vorschau über die HTTP-Schnittstelle,
danach die Aktion über die REST-Schnittstelle mit `?return_response`. Eine Zeitgrenze
macht ein Hängen zum Testfehler.
"""

from __future__ import annotations

import asyncio
import json

import pytest
from homeassistant.setup import async_setup_component

from .hilfen_ap05 import DEMODATEN, aktion, vorschau
from .hilfen_ws import Umgebung

ZEITGRENZE = 30


@pytest.fixture
async def instanz(hass, hass_ws_client, hass_client):
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    client = await hass_client(umgebung.token["admin"])
    inhalt = json.loads(DEMODATEN.read_text(encoding="utf-8"))
    ergebnis = await vorschau(client, inhalt)
    yield umgebung, client, ergebnis
    await umgebung.schliessen()


async def test_fix_007_aktion_mit_antwort_kommt_zurueck(instanz):
    umgebung, _, ergebnis = instanz
    async with asyncio.timeout(ZEITGRENZE):
        antwort = await aktion(
            umgebung,
            "import_ausfuehren",
            {"import_id": ergebnis["import_id"]},
            return_response=True,
        )
    assert sum(z["neu"] for z in neu_je_tabelle_dict(antwort).values()) > 0


async def test_fix_007_rest_aufruf_mit_return_response_kommt_zurueck(instanz):
    umgebung, client, ergebnis = instanz
    assert await async_setup_component(umgebung.hass, "api", {})
    async with asyncio.timeout(ZEITGRENZE):
        antwort = await client.post(
            "/api/services/car_cost_pilot/import_ausfuehren?return_response",
            json={"import_id": ergebnis["import_id"]},
        )
        koerper = await antwort.json()
    assert antwort.status == 200, koerper
    assert "service_response" in koerper


def neu_je_tabelle_dict(antwort: dict) -> dict:
    tabellen = antwort.get("tabellen", antwort)
    return {name: z for name, z in tabellen.items() if isinstance(z, dict)}
