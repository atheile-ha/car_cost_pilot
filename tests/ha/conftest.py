"""Gemeinsame Einstellungen für die Tests mit der Home-Assistant-Testumgebung."""

from pathlib import Path

import pytest

import custom_components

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
