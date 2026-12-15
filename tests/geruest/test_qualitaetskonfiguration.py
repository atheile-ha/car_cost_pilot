"""Qualitätskonfiguration des Projekts (AP0, Umsetzungsplan §3 und §7.1)."""

from __future__ import annotations

import importlib.metadata
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[2]
RECHENKERN = "custom_components/car_cost_pilot/kern/rechnen"


def _pyproject() -> dict:
    return tomllib.loads((WURZEL / "pyproject.toml").read_text(encoding="utf-8"))


def _anforderungen() -> dict[str, str]:
    zeilen = (WURZEL / "requirements_test.txt").read_text(encoding="utf-8")
    eintraege = [
        zeile.split("#", 1)[0].strip()
        for zeile in zeilen.splitlines()
        if zeile.split("#", 1)[0].strip()
    ]
    fest = [
        re.fullmatch(r"([A-Za-z0-9_.\-\[\]]+)==([A-Za-z0-9_.+\-]+)", e)
        for e in eintraege
    ]
    assert all(fest), f"nicht fest versioniert: {eintraege}"
    return {treffer.group(1).lower(): treffer.group(2) for treffer in fest}


# pyproject.toml


def test_pyproject_mit_ruff_und_pytest():
    werkzeuge = _pyproject()["tool"]
    assert "ruff" in werkzeuge
    assert "ini_options" in werkzeuge["pytest"]


def test_abdeckung_mit_zweigen_und_schwelle_100():
    abdeckung = _pyproject()["tool"]["coverage"]
    assert abdeckung["run"]["branch"] is True
    assert float(abdeckung["report"]["fail_under"]) == 100.0


def test_mutmut_mutiert_den_rechenkern():
    # mutmut 3.10 kennt `source_paths` als Nachfolger von `paths_to_mutate`.
    mutmut = _pyproject()["tool"]["mutmut"]
    pfade = mutmut.get("source_paths", mutmut.get("paths_to_mutate"))
    liste = [pfade] if isinstance(pfade, str) else pfade
    assert RECHENKERN in [pfad.rstrip("/") for pfad in liste]


# requirements_test.txt und .python-version


def test_testwerkzeuge_fest_versioniert():
    anforderungen = _anforderungen()
    for paket in ("pytest-homeassistant", "pytest-timeout", "ruff", "mutmut"):
        assert paket in anforderungen


@pytest.mark.parametrize(
    "paket", ["pytest-homeassistant", "pytest-timeout", "ruff", "mutmut"]
)
def test_installierte_version_entspricht_der_festlegung(paket):
    assert importlib.metadata.version(paket) == _anforderungen()[paket]


def test_testpaket_home_assistant_und_hacs_haben_dieselbe_version():
    """AP7a Teil A (J9): Testpaket, Home Assistant und Mindestversion werden gemeinsam angehoben."""
    hacs = json.loads((WURZEL / "hacs.json").read_text(encoding="utf-8"))
    testpaket = importlib.metadata.version("pytest-homeassistant")
    assert testpaket == _anforderungen()["pytest-homeassistant"]
    assert importlib.metadata.version("homeassistant") == testpaket
    assert hacs["homeassistant"] == testpaket


def test_testpaket_in_der_sperrdatei_entspricht_der_festlegung():
    sperre = (WURZEL / "requirements_test.lock").read_text(encoding="utf-8")
    soll = _anforderungen()["pytest-homeassistant"]
    assert re.search(
        rf"^pytest-homeassistant=={re.escape(soll)} ", sperre, re.MULTILINE
    )


def test_altes_testpaket_ist_nicht_installiert():
    with pytest.raises(importlib.metadata.PackageNotFoundError):
        importlib.metadata.version("pytest-homeassistant-custom-component")
    assert "pytest-homeassistant-custom-component" not in _anforderungen()


@pytest.mark.parametrize("paket", ["pytest", "pytest-cov", "homeassistant"])
def test_pytest_abdeckung_und_home_assistant_vorhanden(paket):
    assert importlib.metadata.version(paket)


def test_python_version_entspricht_der_festlegung():
    soll = (WURZEL / ".python-version").read_text(encoding="utf-8").strip()
    ist = f"{sys.version_info.major}.{sys.version_info.minor}"
    assert ist == soll or f"{ist}.{sys.version_info.micro}" == soll


# package.json und Lockfile


def _package() -> dict:
    return json.loads((WURZEL / "package.json").read_text(encoding="utf-8"))


def _lock() -> dict:
    return json.loads((WURZEL / "package-lock.json").read_text(encoding="utf-8"))


def test_frontend_werkzeuge_fest_versioniert():
    abhaengigkeiten = {
        **_package().get("dependencies", {}),
        **_package()["devDependencies"],
    }
    assert {"vitest", "@vitest/coverage-v8", "jsdom"} <= abhaengigkeiten.keys()
    unfest = {
        n: v
        for n, v in abhaengigkeiten.items()
        if not re.fullmatch(r"\d+\.\d+\.\d+", v)
    }
    assert unfest == {}


def test_keine_auslieferungsabhaengigkeiten_im_frontend():
    """Die ausgelieferte Oberfläche hat keine Build-Kette (nur Testwerkzeuge)."""
    assert _package().get("dependencies", {}) == {}


def test_npm_test_startet_vitest_mit_abdeckung():
    skript = _package()["scripts"]["test"]
    assert "vitest" in skript
    assert "--coverage" in skript
    assert "--watch" not in skript


def test_lockfile_passt_zu_package_json():
    lock = _lock()
    assert lock["lockfileVersion"] >= 2
    wurzel = lock["packages"][""]
    assert wurzel.get("devDependencies", {}) == _package()["devDependencies"]
    for name, version in _package()["devDependencies"].items():
        assert lock["packages"][f"node_modules/{name}"]["version"] == version


def test_vitest_konfiguration_vorhanden():
    kandidaten = sorted(WURZEL.glob("vitest.config.*"))
    assert [k.suffix for k in kandidaten] in ([".js"], [".mjs"])


# CI: Schwellen dürfen nicht abgeschwächt sein


def test_ci_prueft_mit_zweigabdeckung_und_schwelle_100():
    ci = (WURZEL / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "--cov-branch" in ci
    assert "--cov-fail-under=100" in ci
    assert "ruff check ." in ci
    assert "ruff format --check ." in ci
    assert "npm test" in ci
    assert "python .github/scripts/datenpruefung.py" in ci
    assert "hassfest" in ci
    assert "hacs/action" in ci
    assert "bash .github/scripts/mutationstest.sh" in ci


# .gitignore: Daten und lokale Pfade


@pytest.mark.parametrize(
    "pfad",
    [
        "tabelle.xlsx",
        "makro.xlsm",
        "alt.xls",
        "fahrten.csv",
        "daten/fahrten.db",
        "fahrten.db-wal",
        "fahrten.db-shm",
        "daten.sqlite",
        "daten.sqlite3",
        "import_fahrzeuge.json",
        "export_2030.json",
        "daten/fahrzeuge_import.json",
        "daten/fahrzeuge_export.json",
        "docs/stand.md",
        "tests/steuerung/test_lokal.py",
        "mutants/paket.py",
        "node_modules/vitest/package.json",
        ".coverage",
    ],
)
def test_daten_und_lokale_pfade_sind_ignoriert(pfad):
    ergebnis = subprocess.run(
        ["git", "check-ignore", "-q", "--no-index", pfad],
        check=False,
        cwd=WURZEL,
        capture_output=True,
    )
    assert ergebnis.returncode == 0
