"""AP1: Aufbau der Datenbankschicht und Ausnahmen."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from custom_components.car_cost_pilot.kern.daten import fehler

WURZEL = Path(__file__).resolve().parents[3]
DATEN = WURZEL / "custom_components" / "car_cost_pilot" / "kern" / "daten"
MODULE = [
    "fehler",
    "verbindung",
    "migrationen",
    "pruefungen",
    "zugriff",
    "papierkorb",
    "protokoll",
]


@pytest.mark.parametrize("modul", MODULE)
def test_modul_vorhanden(modul):
    assert (DATEN / f"{modul}.py").is_file()


def _importierte_module(datei: Path) -> set[str]:
    baum = ast.parse(datei.read_text(encoding="utf-8"))
    namen = set()
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Import):
            namen.update(a.name for a in knoten.names)
        elif isinstance(knoten, ast.ImportFrom) and knoten.module:
            namen.add(knoten.module)
    return namen


def test_kern_ohne_home_assistant():
    dateien = sorted(DATEN.rglob("*.py"))
    assert dateien
    for datei in dateien:
        for name in _importierte_module(datei):
            assert not name.startswith("homeassistant"), datei.name


def test_hilfsfunktion_erkennt_importe(tmp_path):
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import homeassistant.core\nfrom os import path\nfrom . import x\n",
        encoding="utf-8",
    )
    assert _importierte_module(probe) == {"homeassistant.core", "os"}


@pytest.mark.parametrize(
    "klasse",
    [
        fehler.StartpruefungFehler,
        fehler.MigrationsFehler,
        fehler.MigrationAngehalten,
        fehler.UngueltigeDaten,
        fehler.NichtGefunden,
    ],
)
def test_ausnahmen_erben_von_datenbankfehler(klasse):
    assert issubclass(klasse, fehler.DatenbankFehler)
    assert issubclass(fehler.DatenbankFehler, Exception)


def test_migration_angehalten_ist_migrationsfehler():
    assert issubclass(fehler.MigrationAngehalten, fehler.MigrationsFehler)


def test_ausnahmen_unabhaengig():
    assert not issubclass(fehler.UngueltigeDaten, fehler.NichtGefunden)
    assert not issubclass(fehler.NichtGefunden, fehler.UngueltigeDaten)
    assert not issubclass(fehler.StartpruefungFehler, fehler.MigrationsFehler)
