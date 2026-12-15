"""AP6 Teil B1: Panel und statische Dateien (Pflichtprüfungen 1 und 2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from homeassistant.config_entries import ConfigEntryState
from yarl import URL

from custom_components.car_cost_pilot.kern.daten.fehler import DatenbankFehler
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen_ha import einrichten, eintrag_anlegen

INTEGRATION = Path(__file__).resolve().parents[2] / "custom_components/car_cost_pilot"
VERSION = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))[
    "version"
]
PANELS = "frontend_panels"
KENNUNG = "car_cost_pilot"


def _version_tupel(text: str) -> tuple[int, ...]:
    return tuple(int(teil) for teil in text.split("."))


def _panels(hass) -> dict:
    return hass.data.get(PANELS, {})


def _eigene_panels(hass) -> list:
    return [p for p in _panels(hass).values() if p.frontend_url_path == KENNUNG]


def test_version_ab_ap06():
    assert _version_tupel(VERSION) >= (0, 6, 0)


# ------------------------------------------------------------------------ Panel
async def test_panel_nach_dem_einrichten(hass):
    await einrichten(hass)
    panel = _panels(hass)[KENNUNG]
    assert len(_eigene_panels(hass)) == 1
    assert panel.component_name == "custom"
    assert panel.sidebar_title == "Car Cost Pilot"
    assert panel.sidebar_icon == "mdi:car-info"
    # Sichtbar für alle angemeldeten Benutzer, auch Nicht-Admins (I4).
    assert panel.require_admin is False
    assert panel.config_panel_domain is None
    assert panel.config["version"] == VERSION
    # Nur die Version darf an alle Benutzer gehen.
    assert set(panel.config) == {"version", "_panel_custom"}
    eigen = panel.config["_panel_custom"]
    assert eigen["name"] == "car-cost-pilot-panel"
    assert eigen["embed_iframe"] is False
    assert eigen["module_url"] == f"/car_cost_pilot_static/{VERSION}/panel.js"
    assert not eigen.get("handle_safe_area")
    assert "js_url" not in eigen


async def test_panel_nach_dem_entladen_weg(hass):
    eintrag = await einrichten(hass)
    assert KENNUNG in _panels(hass)
    assert await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
    assert eintrag.state is ConfigEntryState.NOT_LOADED
    assert KENNUNG not in _panels(hass)


async def test_panel_nach_erneutem_laden_genau_eines(hass):
    eintrag = await einrichten(hass)
    for _ in range(2):
        assert await hass.config_entries.async_reload(eintrag.entry_id)
        await hass.async_block_till_done()
        assert eintrag.state is ConfigEntryState.LOADED
        assert len(_eigene_panels(hass)) == 1
        assert _panels(hass)[KENNUNG].config["version"] == VERSION


async def test_panel_nicht_vor_dem_oeffnen_der_datenbank(hass, monkeypatch):
    """Das Panel kommt als letzter Schritt nach dem Öffnen der Datenbank."""
    zustand = {}
    original = Datenbank.oeffnen

    def oeffnen(selbst):
        zustand["panel_vorher"] = KENNUNG in _panels(hass)
        return original(selbst)

    monkeypatch.setattr(Datenbank, "oeffnen", oeffnen)
    await einrichten(hass)
    assert zustand["panel_vorher"] is False
    assert KENNUNG in _panels(hass)


async def test_kein_panel_bei_startfehler_der_datenbank(hass, monkeypatch):
    def oeffnen(selbst):
        raise DatenbankFehler("Datenbank nicht zu öffnen")

    monkeypatch.setattr(Datenbank, "oeffnen", oeffnen)
    eintrag = eintrag_anlegen(hass)
    assert not await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done()
    assert eintrag.state is ConfigEntryState.SETUP_ERROR
    assert KENNUNG not in _panels(hass)


# ------------------------------------------------------------- statischer Pfad
PFAD = f"/car_cost_pilot_static/{VERSION}"


async def test_panel_js_ohne_anmeldung_mit_cache_kopfzeile(hass, hass_client_no_auth):
    await einrichten(hass)
    client = await hass_client_no_auth()
    antwort = await client.get(f"{PFAD}/panel.js")
    assert antwort.status == 200
    quelle = (INTEGRATION / "frontend" / "panel.js").read_bytes()
    assert await antwort.read() == quelle
    assert "max-age" in antwort.headers.get("Cache-Control", "")


async def test_unterordner_und_vendor_abrufbar(hass, hass_client_no_auth):
    await einrichten(hass)
    client = await hass_client_no_auth()
    for datei in ("ansichten/fahrzeuge.js", "vendor/lit/lit-all.min.js"):
        assert (await client.get(f"{PFAD}/{datei}")).status == 200, datei


async def test_alter_versionspfad_nicht_abrufbar(hass, hass_client_no_auth):
    await einrichten(hass)
    client = await hass_client_no_auth()
    assert (await client.get("/car_cost_pilot_static/0.0.1/panel.js")).status == 404


@pytest.mark.parametrize(
    "ziel",
    [
        "../manifest.json",
        "%2e%2e/manifest.json",
        "%2e%2e/__init__.py",
        "ansichten/%2e%2e/%2e%2e/manifest.json",
        "..%2fmanifest.json",
        "%2e%2e%2f%2e%2e%2fcustom_components/car_cost_pilot/manifest.json",
        "manifest.json",
        "nicht_vorhanden.js",
    ],
)
async def test_dateien_ausserhalb_von_frontend_nicht_abrufbar(
    hass, hass_client_no_auth, ziel
):
    await einrichten(hass)
    client = await hass_client_no_auth()
    antwort = await client.get(URL(f"{PFAD}/{ziel}", encoded=True))
    assert antwort.status != 200, ziel
    inhalt = await antwort.read()
    assert b'"domain"' not in inhalt
    assert b"async_setup_entry" not in inhalt


async def test_statischer_pfad_nur_einmal_nach_neuladen(hass, hass_client_no_auth):
    eintrag = await einrichten(hass)
    assert await hass.config_entries.async_reload(eintrag.entry_id)
    await hass.async_block_till_done()
    client = await hass_client_no_auth()
    assert (await client.get(f"{PFAD}/panel.js")).status == 200
