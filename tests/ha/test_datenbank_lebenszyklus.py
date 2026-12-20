"""AP4 Teil A: Einrichtung, Entladen und Beenden mit der Datenbank (G2, Datenmodell §1)."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from unittest import mock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP

from custom_components.car_cost_pilot import laufzeit
from custom_components.car_cost_pilot.kern.daten import zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import DatenbankFehler
from custom_components.car_cost_pilot.kern.daten.migrationen import SCHRITTE
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen_ha import (
    DOMAIN,
    db_pfad,
    einrichten,
    eintrag_anlegen,
    gesamter_logtext,
    im_thread,
    kontext,
    roh,
    zeilen_der_integration,
)

URSACHE = "URSACHE-AUFFAELLIG-7310"
INTEGRATIONSORDNER = (
    Path(__file__).resolve().parents[2] / "custom_components" / "car_cost_pilot"
)


def _wal_leer(pfad: Path) -> bool:
    wal = pfad.with_name(pfad.name + "-wal")
    return not wal.exists() or wal.stat().st_size == 0


def _datenbanken_im_integrationsordner() -> list[Path]:
    return [p for p in INTEGRATIONSORDNER.rglob("*") if ".db" in p.name]


async def test_einrichtung_legt_datenbank_im_konfigurationsordner_an(hass):
    vorher = await hass.async_add_executor_job(_datenbanken_im_integrationsordner)
    eintrag = await einrichten(hass)
    assert eintrag.state is ConfigEntryState.LOADED
    pfad = db_pfad(hass)
    assert pfad == Path(hass.config.path("car_cost_pilot", "car_cost_pilot.db"))
    assert await hass.async_add_executor_job(pfad.is_file)
    assert await roh(hass, "PRAGMA user_version") == [(SCHRITTE[-1].version,)]
    assert await roh(hass, "PRAGMA journal_mode") == [("wal",)]
    nachher = await hass.async_add_executor_job(_datenbanken_im_integrationsordner)
    assert nachher == vorher
    www = Path(hass.config.config_dir) / "www"
    assert not await hass.async_add_executor_job(www.exists)


async def test_laufzeitdaten_des_eintrags(hass):
    eintrag = await einrichten(hass)
    daten = eintrag.runtime_data
    assert isinstance(daten, laufzeit.Laufzeit)
    assert isinstance(daten.datenbank, Datenbank)
    assert isinstance(daten.aufgaben, laufzeit.Aufgabenstand)
    assert isinstance(daten.sicherung, laufzeit.Sicherungsstand)
    assert daten.sicherung.beginn is None
    assert daten.sicherung.ende is None
    assert daten.sicherung.status is None
    assert daten.aufgaben.laeuft is False
    assert daten.aufgaben.beendet is False
    assert DOMAIN not in hass.data


async def test_laufzeit_ist_dataclass_mit_slots():
    for klasse in (
        laufzeit.Laufzeit,
        laufzeit.Aufgabenstand,
        laufzeit.Sicherungsstand,
        laufzeit.Aufgabenergebnis,
    ):
        assert hasattr(klasse, "__dataclass_fields__"), klasse
    assert hasattr(laufzeit.Laufzeit, "__slots__")
    ergebnis = laufzeit.Aufgabenergebnis(status="ok", anzahl=3)
    assert ergebnis.ungueltig == 0
    assert ergebnis.fehlerart is None


async def test_laufzeit_typ_fuer_den_eintrag():
    assert laufzeit.CarCostPilotConfigEntry is not None


async def test_oeffnen_und_schliessen_nicht_im_event_loop(hass, monkeypatch):
    threads: dict[str, list[int]] = {"oeffnen": [], "schliessen": []}
    echt_oeffnen = Datenbank.oeffnen
    echt_schliessen = Datenbank.schliessen

    def oeffnen(selbst):
        threads["oeffnen"].append(threading.get_ident())
        return echt_oeffnen(selbst)

    def schliessen(selbst):
        threads["schliessen"].append(threading.get_ident())
        return echt_schliessen(selbst)

    monkeypatch.setattr(Datenbank, "oeffnen", oeffnen)
    monkeypatch.setattr(Datenbank, "schliessen", schliessen)
    eintrag = await einrichten(hass)
    assert await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
    assert threads["oeffnen"]
    assert threads["schliessen"]
    loop_thread = hass.loop_thread_id
    assert loop_thread not in threads["oeffnen"]
    assert loop_thread not in threads["schliessen"]


async def test_entladen_schliesst_datenbank_und_leert_wal(hass):
    eintrag = await einrichten(hass)
    await im_thread(eintrag, zugriff.einstellung_setzen, "probe", [1], kontext())
    datenbank = eintrag.runtime_data.datenbank
    assert await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
    assert eintrag.state is ConfigEntryState.NOT_LOADED
    assert await hass.async_add_executor_job(_wal_leer, db_pfad(hass))
    with pytest.raises(DatenbankFehler):
        datenbank.ausfuehren(lambda v: 1).result(timeout=10)
    assert await roh(hass, "SELECT wert FROM einstellung WHERE schluessel = 'probe'")


async def test_erneutes_laden_oeffnet_wieder(hass):
    eintrag = await einrichten(hass)
    await im_thread(eintrag, zugriff.einstellung_setzen, "probe", [2], kontext())
    assert await hass.config_entries.async_reload(eintrag.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert eintrag.state is ConfigEntryState.LOADED
    assert await im_thread(eintrag, zugriff.einstellung_lesen, "probe") == [2]


async def test_beenden_von_home_assistant_schliesst_datenbank(hass):
    eintrag = await einrichten(hass)
    await im_thread(eintrag, zugriff.einstellung_setzen, "probe", [3], kontext())
    datenbank = eintrag.runtime_data.datenbank
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert eintrag.runtime_data.aufgaben.beendet is True
    with pytest.raises(DatenbankFehler):
        datenbank.ausfuehren(lambda v: 1).result(timeout=10)
    assert await hass.async_add_executor_job(_wal_leer, db_pfad(hass))


async def test_doppeltes_schliessen_ist_unschaedlich(hass, caplog):
    caplog.set_level(logging.DEBUG)
    eintrag = await einrichten(hass)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
    assert eintrag.state is ConfigEntryState.NOT_LOADED
    fehler = [s for s in zeilen_der_integration(caplog) if s.levelno >= logging.WARNING]
    assert fehler == []


async def test_stopp_nach_entladen_ohne_wirkung(hass, caplog, monkeypatch):
    """Die Abmeldung beim Entladen entfernt den Stopp-Listener."""
    caplog.set_level(logging.DEBUG)
    eintrag = await einrichten(hass)
    assert await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
    ersatz = mock.create_autospec(Datenbank.schliessen)
    monkeypatch.setattr(Datenbank, "schliessen", ersatz)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    ersatz.assert_not_called()
    assert [s for s in caplog.records if s.levelno >= logging.ERROR] == []


@pytest.mark.parametrize("anlass", ["entladen", "beenden"])
async def test_fehler_beim_schliessen_wird_ohne_interna_gemeldet(
    hass, caplog, monkeypatch, anlass
):
    """Schlägt das Schließen fehl, steht nur der Klassenname im Log."""
    caplog.set_level(logging.DEBUG)
    eintrag = await einrichten(hass)
    stand = eintrag.runtime_data.aufgaben
    echt_schliessen = Datenbank.schliessen

    def schliessen_mit_fehler(selbst):
        echt_schliessen(selbst)
        raise DatenbankFehler(f"{URSACHE} /pfad/{URSACHE}/car_cost_pilot.db")

    monkeypatch.setattr(Datenbank, "schliessen", schliessen_mit_fehler)
    if anlass == "entladen":
        assert await hass.config_entries.async_unload(eintrag.entry_id)
        assert eintrag.state is ConfigEntryState.NOT_LOADED
    else:
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert stand.beendet is True
    fehler = [s for s in zeilen_der_integration(caplog) if s.levelno >= logging.ERROR]
    assert len(fehler) == 1
    assert "DatenbankFehler" in fehler[0].getMessage()
    assert fehler[0].exc_info is None
    assert URSACHE not in gesamter_logtext(caplog)


async def test_entfernen_laesst_datei_unveraendert_und_neue_einrichtung_nutzt_sie(
    hass,
):
    eintrag = await einrichten(hass)
    fz = await im_thread(
        eintrag,
        zugriff.anlegen,
        "fahrzeug",
        {
            "name": "Testwagen Grau",
            "hersteller": "Beispielwerke",
            "modell": "Kombi 2.0",
            "antrieb": "verbrenner",
            "kraftstoffart": "diesel",
        },
        kontext(),
    )
    assert await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
    pfad = db_pfad(hass)
    inhalt = await hass.async_add_executor_job(pfad.read_bytes)

    await hass.config_entries.async_remove(eintrag.entry_id)
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(DOMAIN) == []
    assert await hass.async_add_executor_job(pfad.read_bytes) == inhalt

    neu = await einrichten(hass, eintrag_anlegen(hass))
    assert neu.state is ConfigEntryState.LOADED
    gelesen = await im_thread(neu, zugriff.lesen, "fahrzeug", fz)
    assert gelesen["name"] == "Testwagen Grau"


async def test_keine_eigene_entfernen_funktion():
    """G2: Beim Entfernen bleibt die Datenbank erhalten (kein async_remove_entry)."""
    import custom_components.car_cost_pilot as integration

    assert not hasattr(integration, "async_remove_entry")


async def test_nach_dem_test_laeuft_kein_datenbank_thread(hass):
    """Die Testumgebung prüft verbliebene Threads; hier zusätzlich ausdrücklich."""
    vorher = set(threading.enumerate())
    eintrag = await einrichten(hass)
    neu = [
        t
        for t in set(threading.enumerate()) - vorher
        if not t.name.startswith(("SyncWorker", "ImportExecutor"))
    ]
    assert neu
    assert await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
    assert [t for t in neu if t.is_alive()] == []
