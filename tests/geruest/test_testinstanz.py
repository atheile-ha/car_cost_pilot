"""Lokale Testinstanz: dev/compose.yaml und dev/installieren.sh (AP00-testinstanz §4, §6).

Das Installationsskript wird mit einem erfundenen Quell-Repository, einem eigenen
HOME und einem Ersatz für `docker` ausgeführt, der den Container `ha-test`
nachbildet (siehe `tests/testinstanz_hilfen.py`). Laut §6 löscht und kopiert das
Skript über den Container (`docker exec`, `docker cp`) und schreibt nicht direkt in
`~/ha-test/config`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from tests.testinstanz_hilfen import (
    TAG,
    WURZEL,
    docker_aufrufe,
    installieren,
    umgebung_anlegen,
)

ZIEL_IM_CONTAINER = "/config/custom_components/car_cost_pilot"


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
    return umgebung_anlegen(tmp_path)


def _alle_dateien(ordner: Path) -> list[str]:
    return sorted(p.relative_to(ordner).as_posix() for p in ordner.rglob("*"))


def test_installation_kopiert_nur_die_integration_und_startet_neu(umgebung):
    ergebnis = installieren(umgebung["env"], TAG)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert sorted(p.name for p in umgebung["ziel"].iterdir()) == [
        "__init__.py",
        "manifest.json",
    ]
    assert _alle_dateien(umgebung["config"]) == [
        "custom_components",
        "custom_components/car_cost_pilot",
        "custom_components/car_cost_pilot/__init__.py",
        "custom_components/car_cost_pilot/manifest.json",
    ]
    assert docker_aufrufe(umgebung)[-1] == "restart ha-test"
    assert list(umgebung["temp"].iterdir()) == []


def test_installation_ueber_den_container(umgebung):
    """Löschen und Kopieren laufen über docker exec bzw. docker cp."""
    ergebnis = installieren(umgebung["env"], TAG)
    assert ergebnis.returncode == 0, ergebnis.stderr
    aufrufe = docker_aufrufe(umgebung)
    assert f"exec ha-test rm -rf {ZIEL_IM_CONTAINER}" in aufrufe
    kopieren = [a for a in aufrufe if a.startswith("cp ")]
    assert len(kopieren) == 1
    assert kopieren[0].endswith(f" ha-test:{ZIEL_IM_CONTAINER}")
    assert aufrufe.index(f"exec ha-test rm -rf {ZIEL_IM_CONTAINER}") < aufrufe.index(
        kopieren[0]
    )


def test_installation_schreibt_nicht_direkt_in_die_konfiguration(umgebung):
    ergebnis = installieren(umgebung["env"], TAG)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _alle_dateien(umgebung["host_config"]) == []


def test_installation_ersetzt_alte_fassung_und_schont_daten(umgebung):
    config = umgebung["config"]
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

    ergebnis = installieren(umgebung["env"], TAG)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert not alt.exists()
    assert (umgebung["ziel"] / "manifest.json").is_file()
    assert not (umgebung["ziel"] / "car_cost_pilot").exists()
    assert andere.read_text() == "{}\n"
    assert datenbank.read_bytes() == b"erfundener Inhalt"
    assert konfiguration.read_text() == "default_config:\n"


def test_ohne_repository_adresse_abbruch(umgebung):
    env = {k: v for k, v in umgebung["env"].items() if k != "REPO_URL"}
    ergebnis = installieren(env, TAG)
    assert ergebnis.returncode != 0
    assert "REPO_URL" in ergebnis.stderr
    assert not umgebung["ziel"].exists()
    assert docker_aufrufe(umgebung) == []


def test_ohne_tag_abbruch(umgebung):
    ergebnis = installieren(umgebung["env"])
    assert ergebnis.returncode != 0
    assert not umgebung["ziel"].exists()
    assert docker_aufrufe(umgebung) == []


def test_unbekannter_tag_laesst_installation_unveraendert(umgebung):
    bestehend = umgebung["ziel"] / "manifest.json"
    bestehend.parent.mkdir(parents=True)
    bestehend.write_text("bisher\n")
    ergebnis = installieren(umgebung["env"], "gibt-es-nicht")
    assert ergebnis.returncode != 0
    assert bestehend.read_text() == "bisher\n"
    assert docker_aufrufe(umgebung) == []
    assert list(umgebung["temp"].iterdir()) == []


def test_ohne_laufenden_container_abbruch_ohne_neustart(umgebung):
    env = {**umgebung["env"], "CONTAINER_LAEUFT": "0"}
    ergebnis = installieren(env, TAG)
    assert ergebnis.returncode != 0
    assert len(docker_aufrufe(umgebung)) == 1
    assert "restart ha-test" not in docker_aufrufe(umgebung)
    assert list(umgebung["temp"].iterdir()) == []
