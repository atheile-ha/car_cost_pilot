"""Gemeinsame Einstellungen für die Tests mit der Home-Assistant-Testumgebung."""

import pytest


@pytest.fixture(autouse=True)
def eigene_integrationen_zulassen(enable_custom_integrations):
    """Integrationen unter custom_components in der Testumgebung laden lassen."""
    return enable_custom_integrations
