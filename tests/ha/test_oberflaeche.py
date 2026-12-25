"""AP6 Teil B1: Panel und statische Dateien (Pflichtprüfungen 1 und 2)."""

from __future__ import annotations

import json
import re
import shutil
import sys
import threading
from pathlib import Path

import pytest
from homeassistant.config_entries import ConfigEntryState
from yarl import URL

from custom_components.car_cost_pilot import oberflaeche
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
    # Nur Version und Dateistand dürfen an alle Benutzer gehen.
    assert set(panel.config) == {"version", "stand", "_panel_custom"}
    assert re.fullmatch(r"[0-9a-f]{10}", panel.config["stand"])
    eigen = panel.config["_panel_custom"]
    assert eigen["name"] == "car-cost-pilot-panel"
    assert eigen["embed_iframe"] is False
    assert eigen["module_url"] == f"{_pfad(hass)}/panel.js"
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
def _pfad(hass) -> str:
    stand = _panels(hass)[KENNUNG].config["stand"]
    return f"/car_cost_pilot_static/{VERSION}-{stand}"


async def test_panel_js_ohne_anmeldung_mit_cache_kopfzeile(hass, hass_client_no_auth):
    await einrichten(hass)
    client = await hass_client_no_auth()
    antwort = await client.get(f"{_pfad(hass)}/panel.js")
    assert antwort.status == 200
    quelle = (INTEGRATION / "frontend" / "panel.js").read_bytes()
    assert await antwort.read() == quelle
    assert "max-age" in antwort.headers.get("Cache-Control", "")


async def test_unterordner_und_vendor_abrufbar(hass, hass_client_no_auth):
    await einrichten(hass)
    client = await hass_client_no_auth()
    for datei in ("ansichten/fahrzeuge.js", "vendor/lit/lit-all.min.js"):
        assert (await client.get(f"{_pfad(hass)}/{datei}")).status == 200, datei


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
    antwort = await client.get(URL(f"{_pfad(hass)}/{ziel}", encoded=True))
    assert antwort.status != 200, ziel
    inhalt = await antwort.read()
    assert b'"domain"' not in inhalt
    assert b"async_setup_entry" not in inhalt


async def test_statischer_pfad_nur_einmal_nach_neuladen(hass, hass_client_no_auth):
    eintrag = await einrichten(hass)
    assert await hass.config_entries.async_reload(eintrag.entry_id)
    await hass.async_block_till_done()
    client = await hass_client_no_auth()
    assert (await client.get(f"{_pfad(hass)}/panel.js")).status == 200


async def test_p1_adresse_ohne_dateistand_ist_weg(hass, hass_client_no_auth):
    await einrichten(hass)
    client = await hass_client_no_auth()
    alt = f"/car_cost_pilot_static/{VERSION}/panel.js"
    assert (await client.get(alt)).status == 404


# ------------------------------------------------------------------- Dateistand
_GEOEFFNET: list[tuple[str, int]] = []
_BEOBACHTET: list[str] = []


def _mitschreiben(ereignis, argumente):
    if ereignis != "open" or not _BEOBACHTET:
        return
    pfad = str(argumente[0])
    if pfad.startswith(_BEOBACHTET[0]):
        _GEOEFFNET.append((pfad, threading.get_ident()))


sys.addaudithook(_mitschreiben)


@pytest.fixture
def ordner(tmp_path, monkeypatch) -> Path:
    """Kopie von frontend/ als ausgelieferter Ordner."""
    ziel = tmp_path / "ausgeliefert" / "frontend"
    shutil.copytree(INTEGRATION / "frontend", ziel)
    monkeypatch.setattr(oberflaeche, "_ORDNER", ziel)
    return ziel


def _byte_aendern(ordner: Path) -> None:
    datei = ordner / "vendor/lit/lit-all.min.js"
    inhalt = bytearray(datei.read_bytes())
    inhalt[-1] ^= 1
    datei.write_bytes(bytes(inhalt))


def _umbenennen(ordner: Path) -> None:
    (ordner / "ansichten/fahrzeuge.js").rename(ordner / "ansichten/anders.js")


def _neue_datei(ordner: Path) -> None:
    (ordner / "ansichten/neu.js").write_bytes(b"")


def _daneben(ordner: Path) -> None:
    (ordner.parent / "manifest.json").write_bytes(b"{}")


# Je Testfall ein Start (eine Instanz je Test ist möglich): der erste Fall
# merkt sich den Stand der unveränderten Kopie, die übrigen vergleichen damit.
_AUSGANG: list[str] = []


@pytest.mark.parametrize(
    ("aenderung", "gleich"),
    [
        (lambda ordner: None, True),
        (_daneben, True),
        (_byte_aendern, False),
        (_umbenennen, False),
        (_neue_datei, False),
    ],
    ids=["ausgang", "datei_daneben", "ein_byte", "umbenannt", "neue_datei"],
)
async def test_p1_dateistand(hass, ordner, aenderung, gleich):
    aenderung(ordner)
    await einrichten(hass)
    stand = _panels(hass)[KENNUNG].config["stand"]
    if not _AUSGANG:
        _AUSGANG.append(stand)
    assert (stand == _AUSGANG[0]) is gleich


async def test_p1_stand_einmal_je_start_im_executor(hass, ordner):
    _GEOEFFNET.clear()
    _BEOBACHTET.append(str(ordner))
    try:
        eintrag = await einrichten(hass)
        assert await hass.config_entries.async_reload(eintrag.entry_id)
        await hass.async_block_till_done()
    finally:
        _BEOBACHTET.clear()
    dateien = sorted(str(p) for p in ordner.rglob("*") if p.is_file())
    assert sorted(pfad for pfad, _ in _GEOEFFNET) == dateien
    assert threading.get_ident() not in {faden for _, faden in _GEOEFFNET}
