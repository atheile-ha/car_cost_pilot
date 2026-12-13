"""AP4 Teil A: Backup-Plattform (G7, Datenmodell §1)."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from pathlib import Path

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.car_cost_pilot import backup, diagnostics
from custom_components.car_cost_pilot.kern.daten import zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import DatenbankFehler
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen_ha import (
    DOMAIN,
    als_json,
    db_pfad,
    einrichten,
    eintrag_anlegen,
    gesamter_logtext,
    im_thread,
    kontext,
    zeilen_der_integration,
)

URSACHE = "URSACHE-AUFFAELLIG-6631"


def _wal_groesse(pfad: Path) -> int:
    wal = pfad.with_name(pfad.name + "-wal")
    return wal.stat().st_size if wal.exists() else 0


async def test_sicherung_leert_wal_und_haelt_schreibauftraege_an(hass):
    eintrag = await einrichten(hass)
    await im_thread(eintrag, zugriff.einstellung_setzen, "probe", [1], kontext())
    await backup.async_pre_backup(hass)
    assert await hass.async_add_executor_job(_wal_groesse, db_pfad(hass)) == 0
    sicherung = eintrag.runtime_data.sicherung
    assert sicherung.beginn is not None
    assert sicherung.beginn.utcoffset() == timedelta(0)

    schreiben = eintrag.runtime_data.datenbank.ausfuehren(
        lambda v: zugriff.einstellung_setzen(v, "waehrend", [2], kontext())
    )
    await asyncio.sleep(0.3)
    assert not schreiben.done()

    await backup.async_post_backup(hass)
    await asyncio.wait_for(asyncio.wrap_future(schreiben), timeout=10)
    assert await im_thread(eintrag, zugriff.einstellung_lesen, "waehrend") == [2]
    assert sicherung.ende is not None
    assert sicherung.ende >= sicherung.beginn
    assert sicherung.ende.utcoffset() == timedelta(0)
    assert sicherung.status == "ok"

    ergebnis = als_json(
        await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    )
    assert ergebnis["sicherung"]["status"] == "ok"
    assert ergebnis["sicherung"]["beginn"] == sicherung.beginn.isoformat()
    assert ergebnis["sicherung"]["ende"] == sicherung.ende.isoformat()


async def test_sicherung_ohne_eintrag_tut_nichts(hass):
    await backup.async_pre_backup(hass)
    await backup.async_post_backup(hass)
    assert not await hass.async_add_executor_job(db_pfad(hass).exists)


async def test_sicherung_bei_nicht_geladenem_eintrag_tut_nichts(hass, monkeypatch):
    eintrag_anlegen(hass)
    aufrufe = []
    monkeypatch.setattr(
        Datenbank, "sicherung_vorbereiten", lambda *a, **k: aufrufe.append(a)
    )
    monkeypatch.setattr(
        Datenbank, "sicherung_beenden", lambda *a, **k: aufrufe.append(a)
    )
    await backup.async_pre_backup(hass)
    await backup.async_post_backup(hass)
    assert aufrufe == []


async def test_sicherung_nach_entladen_tut_nichts(hass):
    """Die geschlossene Datenbank ist konsistent; kein Fehler bei der Sicherung."""
    eintrag = await einrichten(hass)
    assert await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
    await backup.async_pre_backup(hass)
    await backup.async_post_backup(hass)


async def test_datenbankfehler_bricht_die_sicherung_ab(hass, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    eintrag = await einrichten(hass)

    def kaputt(selbst, *args, **kwargs):
        try:
            raise OSError(URSACHE)
        except OSError as ursache:
            raise DatenbankFehler(f"{URSACHE} {db_pfad(hass)}") from ursache

    monkeypatch.setattr(Datenbank, "sicherung_vorbereiten", kaputt)
    with pytest.raises(HomeAssistantError) as fehler:
        await backup.async_pre_backup(hass)
    assert fehler.value.translation_domain == DOMAIN
    assert fehler.value.translation_key == "sicherung_nicht_moeglich"
    assert URSACHE not in str(fehler.value)
    assert eintrag.runtime_data.sicherung.status == "fehler"

    zeilen = [
        s for s in zeilen_der_integration(caplog) if "DatenbankFehler" in s.getMessage()
    ]
    assert len(zeilen) == 1
    assert zeilen[0].exc_info is None
    text = gesamter_logtext(caplog)
    assert URSACHE not in text
    assert str(db_pfad(hass)) not in text

    # Auch nach dem Ende der Sicherung bleibt der Fehler sichtbar.
    await backup.async_post_backup(hass)
    assert eintrag.runtime_data.sicherung.status == "fehler"
    ergebnis = als_json(
        await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    )
    assert ergebnis["sicherung"]["status"] == "fehler"
    assert URSACHE not in str(ergebnis)
