"""AP5: Demodatensatz, Einspielskript, Manifest und Schichtung."""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import pytest
from awesomeversion import AwesomeVersion

from tests import demodaten_erzeugen

WURZEL = Path(__file__).resolve().parents[2]
INTEGRATION = WURZEL / "custom_components" / "car_cost_pilot"
DEMODATEN = WURZEL / "demodaten" / "demodaten.json"
SKRIPT = WURZEL / "dev" / "demodaten-einspielen.sh"


@pytest.fixture(scope="module")
def demo() -> dict:
    return json.loads(DEMODATEN.read_text(encoding="utf-8"))


def _je_fahrzeug(demo: dict, tabelle: str) -> dict[str, list]:
    ergebnis = {z["id"]: [] for z in demo["tabellen"]["fahrzeug"]}
    for zeile in demo["tabellen"][tabelle]:
        ergebnis[zeile["fahrzeug_id"]].append(zeile)
    return ergebnis


def test_kopf(demo):
    assert (demo["format"], demo["version"], demo["schema_version"]) == (
        "car_cost_pilot",
        1,
        1,
    )
    assert demo["synthetisch"] is True
    assert demo["tabellen"]["berechtigung"] == []


def test_zwei_verbrenner_mit_kauf(demo):
    fahrzeuge = demo["tabellen"]["fahrzeug"]
    assert len(fahrzeuge) == 2
    assert {f["antrieb"] for f in fahrzeuge} == {"verbrenner"}
    assert all(f.get("fin") is None for f in fahrzeuge)
    for besitze in _je_fahrzeug(demo, "besitz").values():
        assert [b["art"] for b in besitze] == ["kauf"]


def test_rund_zwei_jahre_tankungen(demo):
    for tankungen in _je_fahrzeug(demo, "tankung").values():
        assert 40 <= len(tankungen) <= 60
        zeiten = sorted(datetime.fromisoformat(t["zeitpunkt"]) for t in tankungen)
        assert 600 <= (zeiten[-1] - zeiten[0]).days <= 800
        assert zeiten[-1].date() <= date(2026, 12, 13)
        km = [t["km"] for t in sorted(tankungen, key=lambda t: t["zeitpunkt"])]
        assert km == sorted(km) and len(set(km)) == len(km)


def test_kostenposten_mit_positionen(demo):
    for liste in _je_fahrzeug(demo, "kostenposten").values():
        assert 15 <= len(liste) <= 25
        mit_positionen = [p for p in liste if p.get("positionen")]
        assert mit_positionen
        for p in mit_positionen:
            assert sum(x["betrag_cent"] for x in p["positionen"]) == p["betrag_cent"]


def test_regeln_restwerte_listen_einstellungen(demo):
    for regeln in _je_fahrzeug(demo, "regel").values():
        assert Counter(r["modus"] for r in regeln) == {
            "automatisch": 1,
            "bestaetigung": 1,
        }
    for restwerte in _je_fahrzeug(demo, "restwert").values():
        assert restwerte
    schluessel = {e["schluessel"] for e in demo["tabellen"]["einstellung"]}
    assert {
        "auswahl_tags",
        "auswahl_unterarten",
        "auswahl_kraftstoffsorten",
        "papierkorb_tage",
        "protokoll_monate",
    } <= schluessel


def test_demodaten_entsprechen_dem_erzeuger(tmp_path):
    ziel = tmp_path / "demodaten.json"
    demodaten_erzeugen.schreiben(ziel)
    assert ziel.read_text(encoding="utf-8") == DEMODATEN.read_text(encoding="utf-8")


def test_datenpruefung_des_repositorys():
    ergebnis = subprocess.run(
        ["python3", str(WURZEL / ".github" / "scripts" / "datenpruefung.py")],
        check=False,
        capture_output=True,
        text=True,
        cwd=WURZEL,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr


# ------------------------------------------------------------------ Einspielskript
def test_einspielskript():
    text = SKRIPT.read_text(encoding="utf-8")
    for teil in (
        "demodaten/demodaten.json",
        "HA_TOKEN",
        "ha-test/token",
        "http://localhost:8123",
        "api/car_cost_pilot/import",
        "car_cost_pilot/import_ausfuehren",
        "return_response",
        "(j/n)",
        "curl",
        "python3",
    ):
        assert teil in text, teil
    assert "eyJ" not in text  # kein Token im Repository
    bash = shutil.which("bash")
    ergebnis = subprocess.run(
        [bash, "-n", str(SKRIPT)], check=False, capture_output=True, text=True
    )
    assert ergebnis.returncode == 0, ergebnis.stderr


# ------------------------------------------------------------ Manifest, Schichtung
def test_manifest():
    manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["dependencies"] == ["http"]
    assert AwesomeVersion(manifest["version"]) >= AwesomeVersion("0.5.0")


def test_export_import_ohne_home_assistant():
    pfad = INTEGRATION / "kern" / "daten" / "export_import.py"
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    namen = [
        alias.name
        for knoten in ast.walk(baum)
        if isinstance(knoten, ast.Import)
        for alias in knoten.names
    ] + [
        knoten.module or ""
        for knoten in ast.walk(baum)
        if isinstance(knoten, ast.ImportFrom)
    ]
    assert [n for n in namen if n.startswith("homeassistant")] == []


@pytest.mark.parametrize(
    "pfad",
    sorted(
        p
        for p in INTEGRATION.rglob("*.py")
        if "kern" not in p.relative_to(INTEGRATION).parts
    ),
    ids=lambda p: p.relative_to(INTEGRATION).as_posix(),
)
def test_adapter_ohne_sqlite3(pfad):
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    namen = [
        alias.name
        for knoten in ast.walk(baum)
        if isinstance(knoten, ast.Import)
        for alias in knoten.names
    ]
    assert "sqlite3" not in namen
