"""Minimale ladbare Integration (AP0; Architektur §3: Config Flow, eine Instanz)."""

from __future__ import annotations

import logging

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.loader import async_get_integration
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = "car_cost_pilot"


async def _einrichten_ueber_dialog(hass):
    """Dialog starten und offene Schritte ohne Eingaben bestätigen."""
    ergebnis = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    for fluss in hass.config_entries.flow.async_progress_by_handler(DOMAIN):
        ergebnis = await hass.config_entries.flow.async_configure(fluss["flow_id"], {})
    await hass.async_block_till_done()
    return ergebnis


async def test_integration_wird_als_eigene_integration_gefunden(hass):
    integration = await async_get_integration(hass, DOMAIN)
    assert integration.name == "Car Cost Pilot"
    assert integration.config_flow is True
    assert integration.is_built_in is False
    assert integration.dependencies == ["http", "websocket_api"]
    assert integration.requirements == []


async def test_einrichtung_ueber_dialog_legt_einen_eintrag_an(hass):
    ergebnis = await _einrichten_ueber_dialog(hass)
    assert ergebnis["type"] is FlowResultType.CREATE_ENTRY
    eintraege = hass.config_entries.async_entries(DOMAIN)
    assert len(eintraege) == 1
    assert eintraege[0].state is ConfigEntryState.LOADED
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []


async def test_zweite_einrichtung_wird_abgelehnt(hass):
    MockConfigEntry(domain=DOMAIN).add_to_hass(hass)
    ergebnis = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert ergebnis["type"] is FlowResultType.ABORT
    assert ergebnis["reason"] == "single_instance_allowed"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_zweite_einrichtung_nach_dialog_wird_abgelehnt(hass):
    await _einrichten_ueber_dialog(hass)
    ergebnis = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert ergebnis["type"] is FlowResultType.ABORT
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_eintrag_laden_entladen_und_entfernen(hass):
    eintrag = MockConfigEntry(domain=DOMAIN, title="Car Cost Pilot")
    eintrag.add_to_hass(hass)

    assert await hass.config_entries.async_setup(eintrag.entry_id) is True
    await hass.async_block_till_done()
    assert eintrag.state is ConfigEntryState.LOADED

    assert await hass.config_entries.async_unload(eintrag.entry_id) is True
    await hass.async_block_till_done()
    assert eintrag.state is ConfigEntryState.NOT_LOADED

    await hass.config_entries.async_remove(eintrag.entry_id)
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_erneutes_laden_nach_entladen(hass):
    eintrag = MockConfigEntry(domain=DOMAIN, title="Car Cost Pilot")
    eintrag.add_to_hass(hass)
    assert await hass.config_entries.async_setup(eintrag.entry_id) is True
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(eintrag.entry_id) is True
    await hass.async_block_till_done()
    assert eintrag.state is ConfigEntryState.LOADED


async def test_einrichtung_ohne_fehler_im_protokoll(hass, caplog):
    caplog.set_level(logging.DEBUG)
    await _einrichten_ueber_dialog(hass)
    eintrag = hass.config_entries.async_entries(DOMAIN)[0]
    await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
    fehler = [
        f"{satz.name}: {satz.getMessage()}"
        for satz in caplog.records
        if satz.levelno >= logging.ERROR or satz.exc_info
    ]
    assert fehler == []
