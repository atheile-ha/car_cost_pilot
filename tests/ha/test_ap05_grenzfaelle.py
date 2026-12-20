"""AP5: Randfälle des Befehlsrahmens, der Ansichten und der Migrationsaktionen.

Sollwerte: AP05.md Teil A (Fehlercodes, Sicherungspause) und Teil C (Ansichten,
Aktionen). Alle Werte sind erfunden.
"""

from __future__ import annotations

import logging
import threading
from unittest import mock
from urllib.parse import urlsplit

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from custom_components.car_cost_pilot import diagnostics
from custom_components.car_cost_pilot.kern.daten import export_import, migrationen
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen_ap05 import IMPORT_URL, aktion, fehlertext
from .hilfen_ha import (
    DOMAIN,
    gesamter_logtext,
    roh,
    zeilen_der_integration,
)
from .hilfen_ws import (
    BESITZ,
    TEXTE,
    anlegen,
    benutzer_anlegen,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)
from .test_aktionen import _mit_sicherungskopie

WERT = "WERT-AUFF-7373"
MIGRATION = ("migration_zuruecksetzen", "migration_freigeben")


@pytest.fixture
def spione(monkeypatch) -> dict:
    """Beobachtet die Funktionen der Migration, ohne sie zu verändern."""
    ergebnis = {}
    for name in ("zuruecksetzen", "migration_freigeben"):
        ergebnis[name] = mock.Mock(wraps=getattr(migrationen, name))
        monkeypatch.setattr(migrationen, name, ergebnis[name])
    return ergebnis


# ------------------------------------------- Pause beginnt erst nach der Vorprüfung
@pytest.fixture
def pause_beim_auftrag(umgebung, monkeypatch):
    """Die Sicherungspause beginnt unmittelbar vor dem nächsten Datenbankauftrag."""
    datenbank = umgebung.eintrag.runtime_data.datenbank
    original = Datenbank.ausfuehren
    bremse = threading.Timer(10, datenbank.sicherung_beenden)
    ersetzung = pytest.MonkeyPatch()

    def ausfuehren(db, *args, **kwargs):
        ersetzung.undo()
        db.sicherung_vorbereiten()
        bremse.start()
        return original(db, *args, **kwargs)

    def scharfstellen() -> None:
        ersetzung.setattr(Datenbank, "ausfuehren", ausfuehren)

    yield scharfstellen
    ersetzung.undo()
    bremse.cancel()
    datenbank.sicherung_beenden()


@pytest.mark.parametrize("befehl", ["fahrzeuge", "tankung_speichern"])
async def test_befehl_bei_spaet_beginnender_pause(umgebung, pause_beim_auftrag, befehl):
    eingabe = await umgebung.eingabe(befehl, "admin")
    await umgebung.client("admin")
    vorher = await umgebung.dump()
    pause_beim_auftrag()
    await umgebung.erwarte("sicherung_laeuft", befehl, **eingabe)
    umgebung.eintrag.runtime_data.datenbank.sicherung_beenden()
    assert await umgebung.dump() == vorher


async def test_aktion_bei_spaet_beginnender_pause(umgebung, pause_beim_auftrag):
    pause_beim_auftrag()
    with pytest.raises(HomeAssistantError) as fehler:
        await aktion(umgebung, "import_ausfuehren", {"import_id": "unbekannt"})
    assert fehlertext(fehler.value) == TEXTE["sicherung_laeuft"]


async def test_import_ansicht_bei_spaet_beginnender_pause(
    umgebung, pause_beim_auftrag, hass_client
):
    client = await hass_client(umgebung.token["admin"])
    pause_beim_auftrag()
    antwort = await client.post(IMPORT_URL, data=b"{}")
    assert antwort.status >= 400
    assert await antwort.json() == {
        "code": "sicherung_laeuft",
        "message": TEXTE["sicherung_laeuft"],
    }


async def test_diagnose_bei_spaet_beginnender_pause(umgebung, pause_beim_auftrag):
    pause_beim_auftrag()
    ergebnis = await diagnostics.async_get_config_entry_diagnostics(
        umgebung.hass, umgebung.eintrag
    )
    assert ergebnis["datenbank"] == "sicherung_laeuft"
    assert ergebnis["geladen"] is True


# ------------------------------------------------------------------- HTTP-Ansichten
async def test_import_ansicht_interner_fehler(
    umgebung, hass_client, monkeypatch, caplog
):
    client = await hass_client(umgebung.token["admin"])
    vorher = await umgebung.dump()

    def kaputt(*args, **kwargs):
        raise RuntimeError(f"/geheim/pfad {WERT} SELECT * FROM fahrzeug")

    caplog.clear()
    with monkeypatch.context() as m:
        m.setattr(export_import, "vorschau", kaputt)
        antwort = await client.post(IMPORT_URL, data=b"{}")
    assert antwort.status >= 500
    assert await antwort.json() == {
        "code": "unknown_error",
        "message": TEXTE["unknown_error"],
    }
    assert await umgebung.dump() == vorher
    zeilen = [z for z in zeilen_der_integration(caplog) if z.levelno >= logging.ERROR]
    assert len(zeilen) == 1
    assert "RuntimeError" in zeilen[0].getMessage()
    assert zeilen[0].exc_info is None
    assert WERT not in gesamter_logtext(caplog)
    assert "/geheim" not in gesamter_logtext(caplog)


async def test_export_nach_entladen_nicht_mehr_abrufbar(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    url = (await umgebung.ok("export_vorbereiten"))["url"]
    await umgebung.hass.config_entries.async_unload(umgebung.eintrag.entry_id)
    antwort = await client.get(urlsplit(url).path)
    assert antwort.status == 404
    assert b"tabellen" not in await antwort.read()


# ------------------------------------------------------- Fehler des Rechenkerns
@pytest.mark.parametrize("fall", ["ohne_besitz", "besitz_in_der_zukunft"])
async def test_nicht_berechenbares_fahrzeug(umgebung, fall):
    """Fehler des Rechenkerns sind kein interner Fehler (AP2 N1, D3)."""
    kennung = await umgebung.leeres_fahrzeug()
    if fall == "besitz_in_der_zukunft":
        werte = BESITZ | {"fahrzeug_id": kennung, "beginn": "2099-01-01"}
        await umgebung.db(anlegen, "besitz", werte, None)
    for befehl, eingabe in (
        ("kennzahlen", {"fahrzeug_id": kennung}),
        ("vergleich", {"fahrzeug_ids": [kennung]}),
    ):
        fehler = await umgebung.erwarte("ungueltige_daten", befehl, **eingabe)
        assert fehler["message"]
        assert kennung not in fehler["message"]
    # Ohne Auswahl bleibt der Vergleich der übrigen Fahrzeuge verfügbar.
    assert len((await umgebung.ok("vergleich"))["eintraege"]) == 2


# ------------------------------------------- Datensätze eines gelöschten Fahrzeugs
@pytest.mark.parametrize(
    ("befehl", "name", "werte"),
    [
        ("tankung_speichern", "tankung_a1", {"km": 10600}),
        ("tankung_loeschen", "tankung_a1", None),
        ("kostenposten_speichern", "posten_positionen", {"bemerkung": "neu"}),
        ("kostenposten_loeschen", "posten_positionen", None),
        ("besitz_speichern", "besitz_a", {"km_beginn": 1}),
        ("besitz_loeschen", "besitz_a", None),
        ("restwert_loeschen", "restwert_a", None),
        ("regel_loeschen", "regel_a", None),
        ("posten_bestaetigen", "offen_admin", None),
    ],
)
async def test_kinder_eines_geloeschten_fahrzeugs_sind_nicht_vorhanden(
    umgebung, befehl, name, werte
):
    await umgebung.ok("fahrzeug_loeschen", eintrag_id=umgebung.ids["a"])
    eingabe = {"eintrag_id": umgebung.ids[name]}
    if werte is not None:
        eingabe["werte"] = werte
    vorher = await umgebung.dump()
    await umgebung.erwarte("not_found", befehl, **eingabe)
    assert await umgebung.dump() == vorher


# ------------------------------------------------------------------ Migrationsaktion
@pytest.mark.parametrize("name", MIGRATION)
async def test_migrationsaktion_ohne_eintrag(hass, spione, name):
    assert await async_setup_component(hass, DOMAIN, {})
    admin = await benutzer_anlegen(hass, "Test admin", admin=True)
    with pytest.raises(HomeAssistantError) as fehler:
        await hass.services.async_call(
            DOMAIN, name, {}, blocking=True, context=Context(user_id=admin.id)
        )
    assert fehlertext(fehler.value) == TEXTE["nicht_bereit"]
    for spion in spione.values():
        spion.assert_not_called()


@pytest.mark.parametrize("name", MIGRATION)
async def test_migrationsaktion_in_unklarem_zustand(umgebung, spione, name):
    """Ist die Datei womöglich noch offen, wird sie nicht angefasst."""
    hass, eintrag = umgebung.hass, umgebung.eintrag
    eintrag.mock_state(hass, ConfigEntryState.FAILED_UNLOAD)
    try:
        with pytest.raises(HomeAssistantError) as fehler:
            await aktion(umgebung, name)
    finally:
        eintrag.mock_state(hass, ConfigEntryState.LOADED)
    assert fehlertext(fehler.value) == TEXTE["nicht_bereit"]
    for spion in spione.values():
        spion.assert_not_called()


async def test_zuruecksetzen_wenn_entladen_scheitert(hass, hass_ws_client, monkeypatch):
    umgebung = await _mit_sicherungskopie(hass, hass_ws_client, monkeypatch)
    spion = mock.Mock()
    with monkeypatch.context() as m:
        m.setattr(migrationen, "zuruecksetzen", spion)
        m.setattr(
            hass.config_entries, "async_unload", mock.AsyncMock(return_value=False)
        )
        with pytest.raises(HomeAssistantError) as fehler:
            await aktion(umgebung, "migration_zuruecksetzen")
    assert fehlertext(fehler.value) == TEXTE["nicht_bereit"]
    spion.assert_not_called()
    assert await roh(hass, "PRAGMA user_version") == [
        (migrationen.SCHRITTE[-1].version,)
    ]


async def test_zuruecksetzen_bei_entladenem_eintrag(hass, hass_ws_client, monkeypatch):
    umgebung = await _mit_sicherungskopie(hass, hass_ws_client, monkeypatch)
    assert await hass.config_entries.async_unload(umgebung.eintrag.entry_id)
    await aktion(umgebung, "migration_zuruecksetzen")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await roh(hass, "PRAGMA user_version") == [
        (migrationen.SCHRITTE[-2].version,)
    ]
    assert umgebung.eintrag.state is ConfigEntryState.SETUP_ERROR
    assert umgebung.eintrag.error_reason_translation_key == "migration_angehalten"
