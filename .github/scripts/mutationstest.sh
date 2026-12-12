#!/usr/bin/env bash
# Mutationstests für den Rechenkern (kern/rechnen) mit mutmut.
# Läuft nur unter Linux/macOS (fork): in der WSL2-Ubuntu-Distribution oder in der CI.
# Voraussetzung: requirements_test.txt installiert; mutmut-Konfiguration in pyproject.toml (AP0).
# Aufruf: bash .github/scripts/mutationstest.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

rm -rf mutants
mutmut run
mutmut results --all true | tee /tmp/mutmut-ergebnis.txt | python .github/scripts/mutationsquote.py --min 95
