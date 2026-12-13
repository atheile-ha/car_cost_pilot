"""AP4: Architekturregeln für Adapter und neue Kernmodule (Architektur §2, §3, §6.2)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[2]
INTEGRATION = WURZEL / "custom_components" / "car_cost_pilot"
ADAPTER = sorted(INTEGRATION.glob("*.py")) + sorted(INTEGRATION.glob("befehle/**/*.py"))
KERNMODULE = [
    INTEGRATION / "kern" / "daten" / "regelbuchung.py",
    INTEGRATION / "kern" / "daten" / "diagnose.py",
]
NEUE_ADAPTERMODULE = [
    "laufzeit.py",
    "aufgaben.py",
    "backup.py",
    "diagnostics.py",
    "repairs.py",
]
ERLAUBT = (
    "homeassistant.core",
    "homeassistant.config_entries",
    "homeassistant.const",
    "homeassistant.exceptions",
    "homeassistant.data_entry_flow",
    "homeassistant.helpers",
    "homeassistant.util.dt",
    "homeassistant.components.repairs",
    # AP05 Teile A bis C: WebSocket-Befehle, HTTP-Ansichten, Diagnose-Version (D11)
    "homeassistant.components.websocket_api",
    "homeassistant.components.http",
    "homeassistant.loader",
    "homeassistant.auth.models",
)


def _importe(pfad: Path) -> list[str]:
    """Vollständige Modulnamen aller Importe (bei `from x import y` auch `x.y`)."""
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    namen: list[str] = []
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Import):
            namen.extend(alias.name for alias in knoten.names)
        elif isinstance(knoten, ast.ImportFrom) and knoten.module:
            namen.extend(f"{knoten.module}.{alias.name}" for alias in knoten.names)
    return namen


def _erlaubt(name: str) -> bool:
    return any(name == e or name.startswith(e + ".") for e in ERLAUBT)


def test_neue_adaptermodule_vorhanden():
    vorhanden = {p.name for p in ADAPTER}
    assert set(NEUE_ADAPTERMODULE) <= vorhanden


@pytest.mark.parametrize("pfad", ADAPTER, ids=lambda p: p.name)
def test_adapter_nur_oeffentliche_home_assistant_module(pfad):
    fremd = [
        n for n in _importe(pfad) if n.startswith("homeassistant") and not _erlaubt(n)
    ]
    assert fremd == []


@pytest.mark.parametrize("pfad", ADAPTER, ids=lambda p: p.name)
def test_adapter_ohne_sqlite3(pfad):
    assert [n for n in _importe(pfad) if n.split(".")[0] == "sqlite3"] == []


@pytest.mark.parametrize("pfad", KERNMODULE, ids=lambda p: p.name)
def test_kernmodule_ohne_home_assistant(pfad):
    assert [n for n in _importe(pfad) if n.startswith("homeassistant")] == []


def test_selbsttest_erlaubt():
    assert _erlaubt("homeassistant.helpers.issue_registry")
    assert _erlaubt("homeassistant.const.EVENT_HOMEASSISTANT_STOP")
    assert not _erlaubt("homeassistant.components.backup")
    assert not _erlaubt("homeassistant.helpersx")
    assert not _erlaubt("homeassistant.util.json")


def test_selbsttest_importe(tmp_path):
    datei = tmp_path / "probe.py"
    datei.write_text(
        "import sqlite3\nfrom homeassistant import core\nfrom . import x\n",
        encoding="utf-8",
    )
    assert _importe(datei) == ["sqlite3", "homeassistant.core"]
