"""AP4 Teil A: Fehler beim Öffnen, Reparaturhinweise und Fix-Flow (G5, G8, AP1 N3)."""

from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path
from unittest import mock

import pytest
from homeassistant.components.repairs import repairs_flow_manager
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.car_cost_pilot import diagnostics
from custom_components.car_cost_pilot.kern.daten import migrationen
from custom_components.car_cost_pilot.kern.daten.fehler import (
    DatenbankFehler,
    MigrationAngehalten,
    MigrationsFehler,
    StartpruefungFehler,
    UngueltigeDaten,
)
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen_ha import (
    ALLE_HINWEISE,
    DOMAIN,
    START_HINWEISE,
    als_json,
    db_pfad,
    einrichten,
    eintrag_anlegen,
    gesamter_logtext,
    hinweis,
    im_thread,
    offene_hinweise,
    roh,
    zeilen_der_integration,
)

PFADTEIL = "PFAD-AUFFAELLIG-4417"
URSACHE = "URSACHE-AUFFAELLIG-8823"

# (Ausnahme, Reparaturhinweis, Schwere, behebbar)
FAELLE = [
    (MigrationAngehalten, "migration_angehalten", ir.IssueSeverity.WARNING, True),
    (MigrationsFehler, "migration_fehlgeschlagen", ir.IssueSeverity.ERROR, False),
    (
        StartpruefungFehler,
        "startpruefung_fehlgeschlagen",
        ir.IssueSeverity.ERROR,
        False,
    ),
    (DatenbankFehler, "startpruefung_fehlgeschlagen", ir.IssueSeverity.ERROR, False),
    (UngueltigeDaten, "startpruefung_fehlgeschlagen", ir.IssueSeverity.ERROR, False),
]


@pytest.fixture
def auffaelliger_ordner(hass, tmp_path) -> Path:
    """Konfigurationsordner mit auffälligem Pfadbestandteil."""
    ordner = tmp_path / PFADTEIL / "konfiguration"
    ordner.mkdir(parents=True)
    hass.config.config_dir = str(ordner)
    return ordner


def _fehler_beim_oeffnen(monkeypatch, klasse, aufrufe=None):
    """`oeffnen` löst die Ausnahme aus; Meldung und Ursache enthalten Auffälliges."""

    def oeffnen(selbst):
        if aufrufe is not None:
            aufrufe.append(selbst)
        try:
            raise OSError(f"{URSACHE} /{PFADTEIL}/car_cost_pilot.db")
        except OSError as ursache:
            raise klasse(f"{URSACHE} {PFADTEIL}") from ursache

    monkeypatch.setattr(Datenbank, "oeffnen", oeffnen)


@pytest.mark.parametrize(("klasse", "kennung", "schwere", "behebbar"), FAELLE)
async def test_startfehler_reparaturhinweis_und_zustand(
    hass, auffaelliger_ordner, monkeypatch, caplog, klasse, kennung, schwere, behebbar
):
    # HA schreibt auf DEBUG den Konfigpfad beim Speichern seiner eigenen Daten;
    # diesen Speicher ausblenden, den Gesamtlog sonst weiter prüfen.
    # Reihenfolge ist wichtig: set_level(DEBUG) auf Wurzel zuletzt.
    caplog.set_level(logging.INFO, logger="homeassistant.helpers.storage")
    caplog.set_level(logging.DEBUG)
    _fehler_beim_oeffnen(monkeypatch, klasse)
    eintrag = eintrag_anlegen(hass)
    assert not await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done()

    assert eintrag.state is ConfigEntryState.SETUP_ERROR
    assert eintrag.error_reason_translation_key == kennung
    assert offene_hinweise(hass) == {kennung}
    eintrag_hinweis = hinweis(hass, kennung)
    assert eintrag_hinweis.severity is schwere
    assert eintrag_hinweis.is_fixable is behebbar
    assert eintrag_hinweis.translation_key == kennung
    platzhalter = eintrag_hinweis.translation_placeholders or {}
    assert PFADTEIL not in str(platzhalter)
    assert URSACHE not in str(platzhalter)

    # Log: genau eine Fehlerzeile mit dem Klassennamen, ohne Traceback und Interna.
    fehler = [s for s in zeilen_der_integration(caplog) if s.levelno >= logging.ERROR]
    assert len(fehler) == 1
    assert klasse.__name__ in fehler[0].getMessage()
    assert fehler[0].exc_info is None
    text = gesamter_logtext(caplog)
    assert PFADTEIL not in text
    assert URSACHE not in text
    assert str(auffaelliger_ordner) not in text
    # Home Assistant protokolliert den ConfigEntryError selbst; geprüft wird,
    # dass die Integration keinen Traceback schreibt und nirgends Interna stehen.
    for satz in zeilen_der_integration(caplog):
        assert satz.exc_info is None
        assert "Traceback" not in satz.getMessage()

    # Grund des Eintrags und Diagnose ohne Interna.
    assert PFADTEIL not in str(eintrag.reason)
    assert URSACHE not in str(eintrag.reason)
    ergebnis = als_json(
        await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    )
    assert PFADTEIL not in str(ergebnis)
    assert URSACHE not in str(ergebnis)


@pytest.mark.parametrize(("klasse", "kennung", "schwere", "behebbar"), FAELLE)
async def test_startfehler_ohne_wiederholung(
    hass, monkeypatch, freezer, klasse, kennung, schwere, behebbar
):
    aufrufe = []
    _fehler_beim_oeffnen(monkeypatch, klasse, aufrufe)
    eintrag = eintrag_anlegen(hass)
    await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done()
    assert len(aufrufe) == 1
    for _ in range(3):
        freezer.tick(timedelta(minutes=30))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
    assert len(aufrufe) == 1
    assert eintrag.state is ConfigEntryState.SETUP_ERROR


async def test_echte_kaputte_datei_ergibt_startpruefung(hass, auffaelliger_ordner):
    pfad = db_pfad(hass)

    def kaputt_anlegen():
        pfad.parent.mkdir(parents=True)
        pfad.write_bytes(b"erfundener inhalt, keine datenbank " * 200)
        return pfad.read_bytes()

    inhalt = await hass.async_add_executor_job(kaputt_anlegen)
    eintrag = eintrag_anlegen(hass)
    assert not await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done()
    assert eintrag.state is ConfigEntryState.SETUP_ERROR
    assert offene_hinweise(hass) == {"startpruefung_fehlgeschlagen"}
    assert await hass.async_add_executor_job(pfad.read_bytes) == inhalt


async def test_erfolgreiches_einrichten_entfernt_starthinweise(hass):
    for kennung in START_HINWEISE:
        ir.async_create_issue(
            hass,
            DOMAIN,
            kennung,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=kennung,
        )
    eintrag = await einrichten(hass)
    assert eintrag.state is ConfigEntryState.LOADED
    for kennung in START_HINWEISE:
        assert hinweis(hass, kennung) is None


async def test_nach_behebung_laden_entfernt_den_hinweis(hass, monkeypatch):
    echt = Datenbank.oeffnen
    _fehler_beim_oeffnen(monkeypatch, StartpruefungFehler)
    eintrag = eintrag_anlegen(hass)
    await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done()
    assert offene_hinweise(hass) == {"startpruefung_fehlgeschlagen"}
    monkeypatch.setattr(Datenbank, "oeffnen", echt)
    assert await hass.config_entries.async_reload(eintrag.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert eintrag.state is ConfigEntryState.LOADED
    assert offene_hinweise(hass) == set()


async def test_texte_der_starthinweise_vorhanden(hass):
    """Jeder mögliche Reparaturhinweis hat einen Text (Übersetzungen geladen)."""
    from homeassistant.helpers.translation import async_get_translations

    await einrichten(hass)
    for sprache in ("de", "en"):
        texte = await async_get_translations(hass, sprache, "issues", [DOMAIN])
        for kennung in ALLE_HINWEISE:
            assert f"component.{DOMAIN}.issues.{kennung}.title" in texte
        texte = await async_get_translations(hass, sprache, "exceptions", [DOMAIN])
        for kennung in (*START_HINWEISE, "sicherung_nicht_moeglich"):
            assert f"component.{DOMAIN}.exceptions.{kennung}.message" in texte


# --------------------------------------------------------------------- Fix-Flow
ZUSATZ = migrationen.Migration(
    max(s.version for s in migrationen.SCHRITTE) + 1,
    "CREATE TABLE zusatz_probe (wert INTEGER) STRICT;",
)


def _mit_zusatzschritt(monkeypatch) -> list:
    """Die Integration bringt hier einen weiteren Schritt mit (wie in AP1)."""
    schritte = [*migrationen.SCHRITTE, ZUSATZ]
    original = migrationen.SCHRITTE
    monkeypatch.setattr(migrationen, "SCHRITTE", schritte)
    vorgaben = migrationen.migrieren.__defaults__ or ()
    monkeypatch.setattr(
        migrationen.migrieren,
        "__defaults__",
        tuple(schritte if w is original else w for w in vorgaben),
    )
    return schritte


def _gesperrte_datenbank(pfad: Path, schritte) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    migrationen.migrieren(pfad, schritte=migrationen.SCHRITTE[:-1])
    migrationen.migrieren(pfad, schritte=schritte)
    migrationen.zuruecksetzen(pfad)


async def _gesperrt_einrichten(hass, monkeypatch):
    schritte = _mit_zusatzschritt(monkeypatch)
    await hass.async_add_executor_job(_gesperrte_datenbank, db_pfad(hass), schritte)
    eintrag = eintrag_anlegen(hass)
    assert not await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done()
    assert eintrag.state is ConfigEntryState.SETUP_ERROR
    assert offene_hinweise(hass) == {"migration_angehalten"}
    assert await async_setup_component(hass, "repairs", {})
    await hass.async_block_till_done()
    return eintrag


async def _fix_flow(hass):
    verwaltung = repairs_flow_manager(hass)
    ergebnis = await verwaltung.async_init(
        DOMAIN, data={"issue_id": "migration_angehalten"}
    )
    while ergebnis["type"] is FlowResultType.FORM:
        ergebnis = await verwaltung.async_configure(ergebnis["flow_id"], {})
    await hass.async_block_till_done(wait_background_tasks=True)
    return ergebnis


async def test_echte_sperre_ergibt_migration_angehalten(hass, monkeypatch):
    eintrag = await _gesperrt_einrichten(hass, monkeypatch)
    assert eintrag.error_reason_translation_key == "migration_angehalten"
    assert hinweis(hass, "migration_angehalten").is_fixable is True


async def test_fix_flow_hebt_sperre_auf_und_laedt(hass, monkeypatch):
    eintrag = await _gesperrt_einrichten(hass, monkeypatch)
    ergebnis = await _fix_flow(hass)
    assert ergebnis["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert eintrag.state is ConfigEntryState.LOADED
    assert hinweis(hass, "migration_angehalten") is None
    sperre = await roh(
        hass, "SELECT wert FROM einstellung WHERE schluessel = 'migration_angehalten'"
    )
    assert sperre == []
    tabellen = await im_thread(
        eintrag,
        lambda v: [
            z[0]
            for z in v.execute(
                "SELECT name FROM sqlite_master WHERE name = 'zusatz_probe'"
            )
        ],
    )
    assert tabellen == ["zusatz_probe"]


async def test_fix_flow_migrationsfehler_bricht_ab(hass, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    eintrag = await _gesperrt_einrichten(hass, monkeypatch)
    pfad = db_pfad(hass)

    def zerstoeren():
        pfad.write_bytes(b"erfundener inhalt " + URSACHE.encode() * 300)

    await hass.async_add_executor_job(zerstoeren)
    ergebnis = await _fix_flow(hass)
    assert ergebnis["type"] is FlowResultType.ABORT
    assert ergebnis["reason"] == "freigabe_fehlgeschlagen"
    assert eintrag.state is ConfigEntryState.SETUP_ERROR
    assert hinweis(hass, "migration_angehalten") is not None
    text = gesamter_logtext(caplog)
    assert "MigrationsFehler" in text
    assert URSACHE not in text
    assert str(pfad) not in text
    # Den Traceback des ConfigEntryError beim Einrichten schreibt Home Assistant.
    for satz in zeilen_der_integration(caplog):
        assert satz.exc_info is None
        assert "Traceback" not in satz.getMessage()


@pytest.mark.parametrize(
    "zustand",
    [
        ConfigEntryState.SETUP_IN_PROGRESS,
        ConfigEntryState.SETUP_RETRY,
        ConfigEntryState.UNLOAD_IN_PROGRESS,
        ConfigEntryState.FAILED_UNLOAD,
    ],
)
async def test_ap4_n3_fix_flow_nur_bei_fehlerhaftem_eintrag(hass, monkeypatch, zustand):
    """AP4 N3: Kein Freigeben, solange die Integration die Datei öffnen könnte.

    Sonst entstünde neben dem Datenbank-Thread eine zweite Verbindung.
    """
    eintrag = await _gesperrt_einrichten(hass, monkeypatch)
    freigeben = mock.Mock(wraps=migrationen.migration_freigeben)
    monkeypatch.setattr(migrationen, "migration_freigeben", freigeben)
    eintrag.mock_state(hass, zustand)
    ergebnis = await _fix_flow(hass)
    eintrag.mock_state(hass, ConfigEntryState.SETUP_ERROR)

    assert ergebnis["type"] is FlowResultType.ABORT
    assert ergebnis["reason"] == "nicht_noetig"
    freigeben.assert_not_called()
    assert await roh(hass, SPERRE_ZAEHLEN) == [(1,)]
    assert hinweis(hass, "migration_angehalten") is not None


SPERRE_ZAEHLEN = (
    "SELECT count(*) FROM einstellung WHERE schluessel = 'migration_angehalten'"
)


async def test_ap4_n3_fix_flow_bei_fehlerhaftem_eintrag_weiter_moeglich(
    hass, monkeypatch
):
    """Gegenprobe zu AP4 N3: Im Zustand SETUP_ERROR wird freigegeben."""
    eintrag = await _gesperrt_einrichten(hass, monkeypatch)
    assert await roh(hass, SPERRE_ZAEHLEN) == [(1,)]
    ergebnis = await _fix_flow(hass)
    assert ergebnis["type"] is FlowResultType.CREATE_ENTRY
    assert eintrag.state is ConfigEntryState.LOADED


async def test_fix_flow_bei_geladenem_eintrag_nicht_noetig(hass):
    eintrag = await einrichten(hass)
    assert await async_setup_component(hass, "repairs", {})
    ir.async_create_issue(
        hass,
        DOMAIN,
        "migration_angehalten",
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="migration_angehalten",
    )
    ergebnis = await _fix_flow(hass)
    assert ergebnis["type"] is FlowResultType.ABORT
    assert ergebnis["reason"] == "nicht_noetig"
    assert eintrag.state is ConfigEntryState.LOADED
