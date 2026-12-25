"""AP5: Aktionen, Lebenszyklus-Sperre und Diagnose-Version (Pflicht 9, D10, D11)."""

from __future__ import annotations

import ast
import asyncio
import json
import threading
from pathlib import Path
from unittest import mock

import pytest
import yaml
from homeassistant import loader
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.setup import async_setup_component

from custom_components.car_cost_pilot import diagnostics
from custom_components.car_cost_pilot.kern.daten import migrationen

from .hilfen_ap05 import TEXTE_DE, WURZEL, aktion, fehlertext
from .hilfen_ha import DOMAIN, db_pfad, einrichten, hinweis, roh
from .hilfen_ws import (
    TEXTE,
    Umgebung,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)
from .test_startfehler import _mit_zusatzschritt

AKTIONEN = ("import_ausfuehren", "migration_zuruecksetzen", "migration_freigeben")
KEINE_KOPIE = "Keine Sicherungskopie vorhanden."
INTEGRATION = WURZEL / "custom_components" / DOMAIN


def _daten(name: str) -> dict:
    return {"import_id": "unbekannt"} if name == "import_ausfuehren" else {}


@pytest.fixture
def spione(monkeypatch) -> dict:
    """Beobachtet die Funktionen der Migration, ohne sie zu verändern."""
    ergebnis = {}
    for name in ("zuruecksetzen", "migration_freigeben"):
        ergebnis[name] = mock.Mock(wraps=getattr(migrationen, name))
        monkeypatch.setattr(migrationen, name, ergebnis[name])
    return ergebnis


# ------------------------------------------------------------------ Registrierung
async def test_genau_drei_aktionen(umgebung):
    assert set(umgebung.hass.services.async_services()[DOMAIN]) == set(AKTIONEN)


def test_beschreibung_in_services_yaml():
    inhalt = yaml.safe_load((INTEGRATION / "services.yaml").read_text("utf-8"))
    assert set(inhalt) == set(AKTIONEN)
    assert "import_id" in inhalt["import_ausfuehren"]["fields"]


async def test_aktionen_ohne_eintrag_registriert(hass):
    assert await async_setup_component(hass, DOMAIN, {})
    assert set(hass.services.async_services()[DOMAIN]) == set(AKTIONEN)


async def test_import_ohne_geladenen_eintrag(umgebung):
    await umgebung.hass.config_entries.async_unload(umgebung.eintrag.entry_id)
    with pytest.raises(Exception) as fehler:
        await aktion(umgebung, "import_ausfuehren", _daten("import_ausfuehren"))
    assert fehlertext(fehler.value) == TEXTE["nicht_bereit"]


# ------------------------------------------------------------------------- Rechte
@pytest.mark.parametrize("name", AKTIONEN)
@pytest.mark.parametrize(
    "profil", [None, "erfassen", "finanz", "beide", "ohne", "unbekannt"]
)
async def test_ohne_benutzer_und_ohne_admin_abgelehnt(umgebung, spione, name, profil):
    if profil is None:
        kontext = Context()
    elif profil == "unbekannt":
        kontext = Context(user_id="ef" * 16)
    else:
        kontext = Context(user_id=umgebung.benutzer[profil].id)
    vorher = await umgebung.dump()
    with pytest.raises(Exception) as fehler:
        await aktion(umgebung, name, _daten(name), context=kontext)
    text = fehlertext(fehler.value)
    assert (
        type(fehler.value).__name__ == "Unauthorized" or text == TEXTE["unauthorized"]
    )
    assert umgebung.benutzer["admin"].id not in text
    for spion in spione.values():
        spion.assert_not_called()
    assert umgebung.eintrag.state is ConfigEntryState.LOADED
    assert await umgebung.dump() == vorher


# ---------------------------------------------------------------------- Migration
async def _mit_sicherungskopie(hass, hass_ws_client, monkeypatch) -> Umgebung:
    """Eintrag mit Zusatzschritt und Sicherungskopie des Stands davor."""
    schritte = _mit_zusatzschritt(monkeypatch)
    pfad = db_pfad(hass)

    def vorbereiten() -> None:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        migrationen.migrieren(pfad, schritte=migrationen.SCHRITTE[:-1])
        migrationen.migrieren(pfad, schritte=schritte)

    await hass.async_add_executor_job(vorbereiten)
    return await Umgebung(hass, hass_ws_client).aufbauen(daten=False)


async def test_zuruecksetzen_und_freigeben(hass, hass_ws_client, monkeypatch):
    umgebung = await _mit_sicherungskopie(hass, hass_ws_client, monkeypatch)
    eintrag = umgebung.eintrag
    assert await roh(hass, "PRAGMA user_version") == [
        (migrationen.SCHRITTE[-1].version,)
    ]

    await aktion(umgebung, "migration_zuruecksetzen")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert eintrag.state is ConfigEntryState.SETUP_ERROR
    assert eintrag.error_reason_translation_key == "migration_angehalten"
    assert hinweis(hass, "migration_angehalten") is not None
    assert await roh(hass, "PRAGMA user_version") == [
        (migrationen.SCHRITTE[-2].version,)
    ]
    await umgebung.erwarte("nicht_bereit", "fahrzeuge")

    await aktion(umgebung, "migration_freigeben")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert eintrag.state is ConfigEntryState.LOADED
    assert hinweis(hass, "migration_angehalten") is None
    assert await roh(hass, "PRAGMA user_version") == [
        (migrationen.SCHRITTE[-1].version,)
    ]
    await umgebung.ok("fahrzeuge")


async def test_p3_zuruecksetzen_fuehrt_auf_stand_4(hass, hass_ws_client):
    """Aus Stand 4 auf 5 gehoben; Zurücksetzen holt die Sicherungskopie zurück."""
    pfad = db_pfad(hass)

    def stand_4() -> None:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        migrationen.migrieren(pfad, schritte=migrationen.SCHRITTE[:4])

    await hass.async_add_executor_job(stand_4)
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    assert await roh(hass, "PRAGMA user_version") == [(5,)]
    assert list(pfad.parent.glob("*vor_v5.db"))

    await aktion(umgebung, "migration_zuruecksetzen")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert umgebung.eintrag.state is ConfigEntryState.SETUP_ERROR
    assert umgebung.eintrag.error_reason_translation_key == "migration_angehalten"
    assert await roh(hass, "PRAGMA user_version") == [(4,)]
    spalten = {zeile[1] for zeile in await roh(hass, "PRAGMA table_info(ladung)")}
    assert not spalten & {"original_betrag_cent", "kurs_eur", "land"}


async def test_zuruecksetzen_ohne_sicherungskopie(umgebung):
    vorher = await umgebung.dump()
    with pytest.raises(Exception) as fehler:
        await aktion(umgebung, "migration_zuruecksetzen")
    assert fehlertext(fehler.value) == KEINE_KOPIE
    await umgebung.hass.async_block_till_done(wait_background_tasks=True)
    assert umgebung.eintrag.state is ConfigEntryState.LOADED
    assert await umgebung.dump() == vorher
    await umgebung.ok("fahrzeuge")


async def test_freigeben_bei_geladenem_eintrag(umgebung, spione):
    """Wie der Fix-Flow: keine zweite Verbindung neben dem Datenbank-Thread."""
    try:
        await aktion(umgebung, "migration_freigeben")
    except Exception as fehler:
        assert fehlertext(fehler)
    spione["migration_freigeben"].assert_not_called()
    assert umgebung.eintrag.state is ConfigEntryState.LOADED


# ------------------------------------------------------------- Lebenszyklus-Sperre
class Blockade:
    """Hält eine Funktion im Executor an, bis sie freigegeben wird."""

    def __init__(self, monkeypatch, name: str) -> None:
        self.erreicht = threading.Event()
        self.weiter = threading.Event()
        self.aufrufe = 0
        original = getattr(migrationen, name)

        def angehalten(*args, **kwargs):
            self.aufrufe += 1
            self.erreicht.set()
            assert self.weiter.wait(10)
            return original(*args, **kwargs)

        monkeypatch.setattr(migrationen, name, angehalten)

    async def warten(self) -> None:
        erreicht = await asyncio.to_thread(self.erreicht.wait, 5)
        assert erreicht, "Funktion wurde nicht erreicht"


@pytest.mark.parametrize("zweite", ["migration_zuruecksetzen", "migration_freigeben"])
async def test_nur_eine_aktion_gleichzeitig(hass, hass_ws_client, monkeypatch, zweite):
    umgebung = await _mit_sicherungskopie(hass, hass_ws_client, monkeypatch)
    blockade = Blockade(monkeypatch, "zuruecksetzen")
    erste = asyncio.create_task(aktion(umgebung, "migration_zuruecksetzen"))
    try:
        await blockade.warten()
        with pytest.raises(Exception) as fehler:
            async with asyncio.timeout(5):
                await aktion(umgebung, zweite)
        assert fehlertext(fehler.value) == TEXTE["nicht_bereit"]
        await umgebung.erwarte("nicht_bereit", "fahrzeuge")
    finally:
        blockade.weiter.set()
        await erste
        await hass.async_block_till_done(wait_background_tasks=True)
    assert blockade.aufrufe == 1


async def test_fix_flow_nur_unter_der_sperre(hass, hass_ws_client, monkeypatch):
    umgebung = await _mit_sicherungskopie(hass, hass_ws_client, monkeypatch)
    await aktion(umgebung, "migration_zuruecksetzen")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await async_setup_component(hass, "repairs", {})
    blockade = Blockade(monkeypatch, "migration_freigeben")
    erste = asyncio.create_task(aktion(umgebung, "migration_freigeben"))
    try:
        await blockade.warten()
        async with asyncio.timeout(5):
            ergebnis = await _fix_flow_ohne_warten(hass)
        assert ergebnis["reason"] == "nicht_bereit"
    finally:
        blockade.weiter.set()
        await erste
        await hass.async_block_till_done(wait_background_tasks=True)
    assert blockade.aufrufe == 1
    assert umgebung.eintrag.state is ConfigEntryState.LOADED


async def _fix_flow_ohne_warten(hass):
    """Wie `_fix_flow`, ohne auf die noch laufende Aktion zu warten."""
    from homeassistant.components.repairs import repairs_flow_manager
    from homeassistant.data_entry_flow import FlowResultType

    verwaltung = repairs_flow_manager(hass)
    ergebnis = await verwaltung.async_init(
        DOMAIN, data={"issue_id": "migration_angehalten"}
    )
    while ergebnis["type"] is FlowResultType.FORM:
        ergebnis = await verwaltung.async_configure(ergebnis["flow_id"], {})
    return ergebnis


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_abbruchgrund_nicht_bereit_hat_text(sprache):
    pfad = TEXTE_DE.with_name(f"{sprache}.json")
    texte = json.loads(pfad.read_text("utf-8"))
    abbrueche = texte["issues"]["migration_angehalten"]["fix_flow"]["abort"]
    assert abbrueche["nicht_bereit"].strip()


async def test_fix_flow_weiterhin_moeglich(hass, hass_ws_client, monkeypatch):
    umgebung = await _mit_sicherungskopie(hass, hass_ws_client, monkeypatch)
    await aktion(umgebung, "migration_zuruecksetzen")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await async_setup_component(hass, "repairs", {})
    ergebnis = await _fix_flow_ohne_warten(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert ergebnis["type"].value == "create_entry"
    assert umgebung.eintrag.state is ConfigEntryState.LOADED


# ------------------------------------------------------------- Diagnose (D11)
async def test_diagnose_version_ueber_home_assistant(hass, monkeypatch):
    eintrag = await einrichten(hass)
    original = loader.async_get_integration

    async def ersetzt(hass_, domain):
        integration = await original(hass_, domain)
        version = "9.9.9" if domain == DOMAIN else integration.version
        return mock.Mock(version=version, wraps=integration)

    with monkeypatch.context() as ersetzung:
        ersetzung.setattr(loader, "async_get_integration", ersetzt)
        ersetzung.setattr(diagnostics, "async_get_integration", ersetzt, raising=False)
        ergebnis = await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    assert str(ergebnis["integration_version"]) == "9.9.9"


def test_diagnose_liest_das_manifest_nicht():
    baum = ast.parse(Path(diagnostics.__file__).read_text("utf-8"))
    texte = [
        k.value
        for k in ast.walk(baum)
        if isinstance(k, ast.Constant) and isinstance(k.value, str)
    ]
    assert "manifest.json" not in texte
