"""Lokale Testinstanz: dev/compose.yaml und dev/installieren.sh (AP00-testinstanz §4, §6).

Das Installationsskript wird mit einem erfundenen Quell-Repository, einem eigenen
HOME und einem Ersatz für `docker` ausgeführt, der nur seine Argumente protokolliert.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

WURZEL = Path(__file__).resolve().parents[2]
SKRIPT = WURZEL / "dev" / "installieren.sh"
TAG = "ap00-probe"

GIT_UMGEBUNG = {
    "GIT_AUTHOR_NAME": "Testperson",
    "GIT_AUTHOR_EMAIL": "testperson@example.invalid",
    "GIT_COMMITTER_NAME": "Testperson",
    "GIT_COMMITTER_EMAIL": "testperson@example.invalid",
    "GIT_CONFIG_NOSYSTEM": "1",
}


# dev/compose.yaml


def _dienst() -> dict:
    compose = yaml.safe_load(
        (WURZEL / "dev" / "compose.yaml").read_text(encoding="utf-8")
    )
    return compose["services"]["homeassistant"]


def test_image_mit_fester_version_aus_pflichtvariable():
    image = _dienst()["image"]
    name, _, tag = image.partition(":")
    assert name == "ghcr.io/home-assistant/home-assistant"
    assert tag.startswith("${HA_VERSION:?")
    assert "stable" not in image
    assert "latest" not in image


def test_konfiguration_ausserhalb_des_repositorys():
    assert _dienst()["volumes"] == ["${HOME}/ha-test/config:/config"]


def test_container_einstellungen():
    dienst = _dienst()
    assert dienst["container_name"] == "ha-test"
    assert dienst["network_mode"] == "host"
    assert dienst["environment"]["TZ"] == "Europe/Berlin"
    assert "privileged" not in dienst
    assert "devices" not in dienst


# dev/installieren.sh


@pytest.fixture
def umgebung(tmp_path: Path) -> dict:
    """Quell-Repository mit Tag, leeres HOME, Ersatz für docker."""
    quelle = tmp_path / "quelle"
    integration = quelle / "custom_components" / "car_cost_pilot"
    integration.mkdir(parents=True)
    (integration / "manifest.json").write_text('{"domain": "car_cost_pilot"}\n')
    (integration / "__init__.py").write_text('"""Probe."""\n')
    (quelle / "README.md").write_text("Probe\n")
    git_umgebung = {**os.environ, **GIT_UMGEBUNG, "HOME": str(tmp_path)}
    for argumente in (
        ["init", "-q"],
        ["add", "."],
        ["commit", "-q", "-m", "Probe"],
        ["tag", TAG],
    ):
        subprocess.run(
            ["git", *argumente],
            cwd=quelle,
            check=True,
            capture_output=True,
            env=git_umgebung,
        )

    werkzeuge = tmp_path / "werkzeuge"
    werkzeuge.mkdir()
    protokoll = tmp_path / "docker.log"
    docker = werkzeuge / "docker"
    docker.write_text(f'#!/bin/sh\necho "$@" >> "{protokoll}"\n')
    docker.chmod(0o755)

    home = tmp_path / "home"
    home.mkdir()
    temp = tmp_path / "temp"
    temp.mkdir()
    env = {
        **os.environ,
        **GIT_UMGEBUNG,
        "HOME": str(home),
        "TMPDIR": str(temp),
        "PATH": os.pathsep.join([str(werkzeuge), os.environ["PATH"]]),
        "REPO_URL": quelle.as_uri(),
    }
    return {
        "env": env,
        "home": home,
        "temp": temp,
        "protokoll": protokoll,
        "ziel": home / "ha-test" / "config" / "custom_components" / "car_cost_pilot",
    }


def _installieren(env: dict, *argumente: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [shutil.which("bash") or "bash", str(SKRIPT), *argumente],
        check=False,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def _docker_aufrufe(umgebung: dict) -> list[str]:
    protokoll = umgebung["protokoll"]
    return protokoll.read_text().splitlines() if protokoll.exists() else []


def test_installation_kopiert_nur_die_integration_und_startet_neu(umgebung):
    ergebnis = _installieren(umgebung["env"], TAG)
    assert ergebnis.returncode == 0, ergebnis.stderr
    ziel = umgebung["ziel"]
    assert sorted(p.name for p in ziel.iterdir()) == ["__init__.py", "manifest.json"]
    assert not (ziel.parent.parent / "README.md").exists()
    assert _docker_aufrufe(umgebung) == ["restart ha-test"]
    assert list(umgebung["temp"].iterdir()) == []


def test_installation_ersetzt_alte_fassung_und_schont_daten(umgebung):
    config = umgebung["home"] / "ha-test" / "config"
    alt = umgebung["ziel"] / "veraltet.py"
    alt.parent.mkdir(parents=True)
    alt.write_text("X = 1\n")
    andere = config / "custom_components" / "andere" / "manifest.json"
    andere.parent.mkdir(parents=True)
    andere.write_text("{}\n")
    datenbank = config / "car_cost_pilot" / "car_cost_pilot.db"
    datenbank.parent.mkdir(parents=True)
    datenbank.write_bytes(b"erfundener Inhalt")
    konfiguration = config / "configuration.yaml"
    konfiguration.write_text("default_config:\n")

    ergebnis = _installieren(umgebung["env"], TAG)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert not alt.exists()
    assert (umgebung["ziel"] / "manifest.json").is_file()
    assert andere.read_text() == "{}\n"
    assert datenbank.read_bytes() == b"erfundener Inhalt"
    assert konfiguration.read_text() == "default_config:\n"


def test_ohne_repository_adresse_abbruch(umgebung):
    env = {k: v for k, v in umgebung["env"].items() if k != "REPO_URL"}
    ergebnis = _installieren(env, TAG)
    assert ergebnis.returncode != 0
    assert "REPO_URL" in ergebnis.stderr
    assert not umgebung["ziel"].exists()
    assert _docker_aufrufe(umgebung) == []


def test_ohne_tag_abbruch(umgebung):
    ergebnis = _installieren(umgebung["env"])
    assert ergebnis.returncode != 0
    assert not umgebung["ziel"].exists()
    assert _docker_aufrufe(umgebung) == []


def test_unbekannter_tag_laesst_installation_unveraendert(umgebung):
    bestehend = umgebung["ziel"] / "manifest.json"
    bestehend.parent.mkdir(parents=True)
    bestehend.write_text("bisher\n")
    ergebnis = _installieren(umgebung["env"], "gibt-es-nicht")
    assert ergebnis.returncode != 0
    assert bestehend.read_text() == "bisher\n"
    assert _docker_aufrufe(umgebung) == []
    assert list(umgebung["temp"].iterdir()) == []
