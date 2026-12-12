"""Hilfen für die Tests von dev/installieren.sh (AP00-testinstanz §6).

Statt Docker wird ein Ersatz `docker` in den Suchpfad gelegt. Er protokolliert jeden
Aufruf und bildet den Container `ha-test` nach: Pfade unter `/config` im Container
liegen im Ordner `container/config` der Testumgebung. Erlaubt sind nur
`docker exec ha-test mkdir|rm …`, `docker cp <quelle> ha-test:<ziel>` und
`docker restart ha-test`. Mit `CONTAINER_LAEUFT=0` scheitert jeder Aufruf.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
SKRIPT = WURZEL / "dev" / "installieren.sh"
TAG = "ap00-probe"

GIT_UMGEBUNG = {
    "GIT_AUTHOR_NAME": "Testperson",
    "GIT_AUTHOR_EMAIL": "testperson@example.invalid",
    "GIT_COMMITTER_NAME": "Testperson",
    "GIT_COMMITTER_EMAIL": "testperson@example.invalid",
    "GIT_CONFIG_NOSYSTEM": "1",
}

DOCKER_ERSATZ = r"""#!/usr/bin/env bash
echo "$*" >> "$DOCKER_PROTOKOLL"
[ "${CONTAINER_LAEUFT:-1}" = 1 ] || { echo "container not running" >&2; exit 1; }
abbilden() {
  case "$1" in
    /config|/config/*) printf '%s' "$CONTAINER_WURZEL$1" ;;
    *) exit 1 ;;
  esac
}
case "$1" in
  exec)
    [ "$2" = ha-test ] || exit 1
    befehl="$3"
    shift 3
    case "$befehl" in mkdir|rm) ;; *) exit 1 ;; esac
    argumente=()
    for a in "$@"; do
      case "$a" in
        -*) argumente+=("$a") ;;
        *) argumente+=("$(abbilden "$a")") ;;
      esac
    done
    exec "$befehl" "${argumente[@]}"
    ;;
  cp)
    [ "${3%%:*}" = ha-test ] || exit 1
    exec cp -a "$2" "$(abbilden "${3#ha-test:}")"
    ;;
  restart)
    [ "$2" = ha-test ] || exit 1
    ;;
  *) exit 1 ;;
esac
"""


def umgebung_anlegen(tmp_path: Path) -> dict:
    """Quell-Repository mit Tag, eigenes HOME, nachgebildeter Container."""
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
    docker = werkzeuge / "docker"
    docker.write_text(DOCKER_ERSATZ)
    docker.chmod(0o755)

    home = tmp_path / "home"
    (home / "ha-test" / "config").mkdir(parents=True)
    container = tmp_path / "container"
    (container / "config").mkdir(parents=True)
    temp = tmp_path / "temp"
    temp.mkdir()
    protokoll = tmp_path / "docker.log"
    env = {
        **os.environ,
        **GIT_UMGEBUNG,
        "HOME": str(home),
        "TMPDIR": str(temp),
        "PATH": os.pathsep.join([str(werkzeuge), os.environ["PATH"]]),
        "REPO_URL": quelle.as_uri(),
        "DOCKER_PROTOKOLL": str(protokoll),
        "CONTAINER_WURZEL": str(container),
    }
    return {
        "env": env,
        "home": home,
        "temp": temp,
        "protokoll": protokoll,
        "config": container / "config",
        "ziel": container / "config" / "custom_components" / "car_cost_pilot",
        "host_config": home / "ha-test" / "config",
    }


def installieren(env: dict, *argumente: str) -> subprocess.CompletedProcess[str]:
    """dev/installieren.sh mit der gegebenen Umgebung ausführen."""
    return subprocess.run(
        [shutil.which("bash") or "bash", str(SKRIPT), *argumente],
        check=False,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def docker_aufrufe(umgebung: dict) -> list[str]:
    """Protokollierte Aufrufe des Docker-Ersatzes."""
    protokoll = umgebung["protokoll"]
    return protokoll.read_text().splitlines() if protokoll.exists() else []
