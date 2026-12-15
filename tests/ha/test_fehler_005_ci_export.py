"""Fehler 005: Export- und Importtests scheitern in der CI, lokal laufen sie grün.

In der CI schlugen genau die 15 Tests fehl, die einen HTTP-Client (`hass_client`
oder `hass_client_no_auth`) anlegen, bevor sie den ersten WebSocket-Befehl senden
(`test_export.py`, `test_import.py`, `test_ap05_grenzfaelle.py`; Meldung
`assert False`). Alle Tests, die den WebSocket-Client zuerst anlegen (Fixture `leer`
in `test_import.py` ruft `umgebung.client("admin")` vor dem HTTP-Client auf) oder nur
einen der beiden Zugänge verwenden, liefen. Lokal ist die Reihenfolge ohne Wirkung.

`assert False` ist die Darstellung von `assert await async_setup_component(hass,
"websocket_api", {})` in der Fixture `hass_ws_client` und von `assert
antwort["success"]` in `Umgebung.ok`. Die Fälle unten trennen die Bedingungen, damit
ein CI-Lauf die Ursache eingrenzt: Reihenfolge der Clients, Grunddaten ja/nein, Art
des HTTP-Clients, Befehl mit und ohne Datenbankzugriff, Einrichtung von
`websocket_api` nach dem Start des HTTP-Servers, Abruf des signierten Links.
Ursache (nachgestellt mit `-p no:homeassistant -p
pytest_homeassistant_custom_component.plugins`): zwei Plugins liefern die Fixture
`aiohttp_client`, und die Ladereihenfolge der Plugins war in der CI umgekehrt. Behoben
durch die Fixture in `conftest.py`; siehe `docs/pruefberichte/FIX-005.md`.
Sollwerte: AP05 Teil B (Befehle, Antwort von `export_vorbereiten`) und Teil C
(Einmal-Link, nur Admins).
"""

from __future__ import annotations

import json
from urllib.parse import urlsplit

import pytest
from homeassistant.setup import async_setup_component

from .hilfen_ws import Umgebung

BEFEHLE = ("rechte", "fahrzeuge", "export_vorbereiten")


@pytest.fixture(name="bauen")
async def bauen_fixture(hass, hass_ws_client):
    """Fabrik für Umgebungen mit oder ohne Grunddaten; schließt alle am Ende."""
    gebaut: list[Umgebung] = []

    async def bauen(daten: bool) -> Umgebung:
        umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=daten)
        gebaut.append(umgebung)
        return umgebung

    yield bauen
    for umgebung in gebaut:
        await umgebung.schliessen()


@pytest.mark.parametrize("client", ["ohne", "bearer", "ohne_anmeldung"])
@pytest.mark.parametrize("daten", [True, False], ids=["mit_daten", "leer"])
@pytest.mark.parametrize("befehl", BEFEHLE)
async def test_fehler_005_befehl_nach_http_client(
    bauen, hass_client, hass_client_no_auth, befehl, daten, client
):
    """Der erste WebSocket-Befehl gelingt, auch wenn vorher ein HTTP-Client lief."""
    umgebung = await bauen(daten)
    if client == "bearer":
        await hass_client(umgebung.token["admin"])
    elif client == "ohne_anmeldung":
        await hass_client_no_auth()
    ergebnis = await umgebung.ok(befehl)
    assert ergebnis is not None
    if befehl == "export_vorbereiten":
        assert set(ergebnis) == {"url", "gueltig_bis"}


@pytest.mark.parametrize("daten", [True, False], ids=["mit_daten", "leer"])
@pytest.mark.parametrize("client", ["bearer", "ohne_anmeldung"])
async def test_fehler_005_signierter_link_wird_abgerufen(
    bauen, hass_client, hass_client_no_auth, client, daten
):
    """Der signierte Einmal-Link liefert die Datei (Teil C), mit und ohne Grunddaten."""
    umgebung = await bauen(daten)
    if client == "bearer":
        http = await hass_client(umgebung.token["admin"])
    else:
        http = await hass_client_no_auth()
    url = (await umgebung.ok("export_vorbereiten"))["url"]
    # Mit Anmeldung genügt der Pfad; ohne Anmeldung trägt nur die Signatur.
    ziel = urlsplit(url).path if client == "bearer" else url
    antwort = await http.get(ziel)
    assert antwort.status == 200, antwort.status
    inhalt = json.loads(await antwort.read())
    assert inhalt["format"] == "car_cost_pilot"
    assert bool(inhalt["tabellen"]["fahrzeug"]) is daten


@pytest.mark.parametrize("client", ["bearer", "ohne_anmeldung"])
async def test_fehler_005_websocket_api_nach_dem_start_des_http_servers(
    hass, bauen, hass_client, hass_client_no_auth, client
):
    """Einrichtung von `websocket_api` gelingt, nachdem der HTTP-Server lief."""
    umgebung = await bauen(False)
    if client == "bearer":
        await hass_client(umgebung.token["admin"])
    else:
        await hass_client_no_auth()
    # Der Router darf nicht gesperrt sein, sonst kann keine Ansicht mehr hinzukommen.
    assert not hass.http.app.router.frozen
    assert await async_setup_component(hass, "websocket_api", {})
    assert "websocket_api" in hass.config.components


@pytest.mark.parametrize("daten", [True, False], ids=["mit_daten", "leer"])
@pytest.mark.parametrize("befehl", BEFEHLE)
async def test_fehler_005_websocket_zuerst_dann_http_client(
    bauen, hass_client_no_auth, befehl, daten
):
    """Umgekehrte Reihenfolge (wie die Fixture `leer`): WebSocket vor dem HTTP-Client."""
    umgebung = await bauen(daten)
    await umgebung.client("admin")
    await hass_client_no_auth()
    assert await umgebung.ok(befehl) is not None


def test_fehler_005_aiohttp_client_unabhaengig_von_der_ladereihenfolge(request):
    """Ursache des Fehlers: zwei Plugins liefern `aiohttp_client`; es gilt die aus dem Testordner.

    `pytest-aiohttp` und `pytest-homeassistant-custom-component` definieren beide
    `aiohttp_client`. Ohne Fixture im Testordner gewinnt das später geladene Plugin;
    die Reihenfolge ist je Installation verschieden. Nur die Fassung von Home Assistant
    lässt nach dem Start des Testservers noch Ansichten zu (sonst "Cannot register a
    resource into frozen router"). Zum Nachstellen der Gegenreihenfolge:
    `pytest -p no:homeassistant -p pytest_homeassistant_custom_component.plugins`.
    """
    gueltig = request._fixturemanager.getfixturedefs("aiohttp_client", request.node)[-1]
    assert gueltig.func.__module__ == "pytest_homeassistant_custom_component.plugins"
    assert gueltig.baseid.endswith("tests/ha"), gueltig.baseid


async def test_fehler_005_zwei_befehle_hintereinander_nach_http_client(
    bauen, hass_client_no_auth
):
    """Auch der zweite und dritte Befehl über dieselbe Verbindung gelingen."""
    umgebung = await bauen(True)
    await hass_client_no_auth()
    for befehl in ("fahrzeuge", "export_vorbereiten", "export_vorbereiten"):
        await umgebung.ok(befehl)
