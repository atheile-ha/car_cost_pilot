"""Gemeinsame Einstellungen für die Tests des Kerns (ohne Home Assistant)."""

from pathlib import Path

import custom_components

# Die Testumgebung bringt ein eigenes Paket `custom_components` mit. Der Ordner des
# Repositorys wird vorangestellt, damit der Kern aus dem Repository geladen wird.
EIGENE_INTEGRATIONEN = str(Path(__file__).resolve().parents[2] / "custom_components")
custom_components.__path__[:0] = [EIGENE_INTEGRATIONEN]
