"""Fixtures für die Tests der Datenbankschicht (AP1)."""

from __future__ import annotations

import pytest

from .hilfen_uhr import FesteUhr


@pytest.fixture
def uhr() -> FesteUhr:
    return FesteUhr()


@pytest.fixture
def db_pfad(tmp_path):
    """Datenbankpfad in einem noch nicht vorhandenen Unterordner."""
    return tmp_path / "konfiguration" / "car_cost_pilot" / "car_cost_pilot.db"


@pytest.fixture
def db(db_pfad, uhr):
    """Geöffnete Datenbank mit Schema; wird nach dem Test geschlossen."""
    # Erst hier importiert, damit die Schematests unabhängig von der Schicht laufen.
    from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

    datenbank = Datenbank(db_pfad, uhr=uhr)
    datenbank.oeffnen()
    yield datenbank
    datenbank.schliessen()
