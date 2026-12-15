"""Gemeinsame Einstellungen für die Tests mit der Home-Assistant-Testumgebung."""

from pathlib import Path

import pytest
from pytest_homeassistant_custom_component import plugins

import custom_components

# Fehler 005: Die Pakete `pytest-aiohttp` und `pytest-homeassistant-custom-component`
# liefern beide eine Fixture `aiohttp_client`. Welche gilt, hängt von der Reihenfolge ab,
# in der pytest die Plugins lädt (Reihenfolge der Einträge im Paketverzeichnis, je
# Installation verschieden). Nur die Fassung von Home Assistant erlaubt es, nach dem
# Start des Testservers noch Ansichten zu registrieren (`websocket_api` wird erst beim
# ersten WebSocket-Client eingerichtet); bei der anderen scheitert das mit
# "Cannot register a resource into frozen router". Eine Fixture im Ordner der Tests
# schlägt beide, unabhängig von der Ladereihenfolge.
aiohttp_client = plugins.aiohttp_client

# Die Testumgebung bringt ein eigenes Paket `custom_components` mit und lädt es vor
# den Tests. Der Ordner des Repositorys wird vorangestellt, damit Home Assistant die
# Integration aus dem Repository findet.
EIGENE_INTEGRATIONEN = str(Path(__file__).resolve().parents[2] / "custom_components")
custom_components.__path__[:0] = [EIGENE_INTEGRATIONEN]


@pytest.fixture(autouse=True)
def eigene_integrationen_zulassen(enable_custom_integrations):
    """Integrationen unter custom_components in der Testumgebung laden lassen."""
    return enable_custom_integrations


@pytest.fixture(autouse=True)
def konfigurationsordner(hass, tmp_path):
    """Eigener, leerer Konfigurationsordner je Test (AP4: die Datenbank liegt dort).

    Ohne diese Fixture läge die Datenbank im Konfigurationsordner der Testumgebung
    und bliebe zwischen den Tests erhalten.
    """
    ordner = tmp_path / "konfiguration"
    ordner.mkdir()
    hass.config.config_dir = str(ordner)
    return ordner
