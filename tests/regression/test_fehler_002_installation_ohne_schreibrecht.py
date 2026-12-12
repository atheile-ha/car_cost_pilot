"""Fehler 002 (AP0-Abnahme): dev/installieren.sh scheitert an fehlendem Schreibrecht.

Aufruf: REPO_URL=… bash dev/installieren.sh ap00
Tatsächlich: „cp: cannot create directory '…/ha-test/config/custom_components/
car_cost_pilot': Permission denied“. Der Container läuft als root; von Home
Assistant angelegte Ordner unter ~/ha-test/config gehören root.
Erwartet (AP00-testinstanz §6): Das Skript löscht und kopiert über den Container
(docker exec, docker cp), ohne sudo, und gelingt auch dann.

Nachgestellt: Der Ordner `custom_components` in ~/ha-test/config samt alter
Fassung der Integration ist für den aufrufenden Benutzer schreibgeschützt.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.testinstanz_hilfen import (
    TAG,
    docker_aufrufe,
    installieren,
    umgebung_anlegen,
)


@pytest.fixture
def umgebung(tmp_path: Path):
    umgebung = umgebung_anlegen(tmp_path)
    fremd = umgebung["host_config"] / "custom_components"
    alt = fremd / "car_cost_pilot"
    alt.mkdir(parents=True)
    (alt / "alt.py").write_text("X = 1\n")
    (umgebung["ziel"]).mkdir(parents=True)
    (umgebung["ziel"] / "alt.py").write_text("X = 1\n")
    for ordner in (alt, fremd):
        ordner.chmod(0o555)
    yield umgebung
    for ordner in (fremd, alt):
        ordner.chmod(0o755)


def test_fehler_002_installation_ohne_schreibrecht_gelingt(umgebung):
    ergebnis = installieren(umgebung["env"], TAG)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert "Permission denied" not in ergebnis.stderr
    assert sorted(p.name for p in umgebung["ziel"].iterdir()) == [
        "__init__.py",
        "manifest.json",
    ]
    assert docker_aufrufe(umgebung)[-1] == "restart ha-test"


def test_fehler_002_ohne_sudo(umgebung):
    ergebnis = installieren(umgebung["env"], TAG)
    skript = Path(__file__).resolve().parents[2] / "dev" / "installieren.sh"
    befehle = [
        zeile
        for zeile in skript.read_text(encoding="utf-8").splitlines()
        if not zeile.lstrip().startswith("#")
    ]
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert [zeile for zeile in befehle if "sudo" in zeile] == []
