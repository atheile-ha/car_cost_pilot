"""AP7b-K A3 (FIX-008): Kein Test greift auf Dateien zu, die nicht im Repository sind.

In Python zählen Zeichenketten im Programmtext (nicht in Kommentaren und
Docstrings), in anderen Dateien alle Zeilen außer Kommentarzeilen.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parents[1]
# aus Teilen, damit die Datenpruefung den Begriff hier nicht findet
_K = "clau" + "de"
VERBOTEN = re.compile(rf"(^|[/\\\"'`])(docs|\.{_K})($|[/\\\"'`])|{_K.upper()}\.md")
ENDUNGEN = {".py", ".js", ".mjs", ".json", ".yml", ".yaml", ".sql", ".sh", ".toml"}
AUSGENOMMEN = {"steuerung", "__pycache__", "node_modules"}
# Zeichenketten, die nur Eingabedaten einer geprüften Funktion sind, kein Zugriff
TESTDATEN = {
    "geruest/test_datenpruefung.py": {"docs/stand.md", "docs/arbeitspakete/AP00.md"},
    "geruest/test_qualitaetskonfiguration.py": {"docs/stand.md"},
}


def _zeichenketten(quelltext: str) -> list[str]:
    baum = ast.parse(quelltext)
    docstrings = {
        id(k.value)
        for k in ast.walk(baum)
        if isinstance(k, ast.Expr) and isinstance(k.value, ast.Constant)
    }
    return [
        k.value
        for k in ast.walk(baum)
        if isinstance(k, ast.Constant)
        and isinstance(k.value, str)
        and id(k) not in docstrings
    ]


def verweise(name: str, inhalt: str) -> list[str]:
    if name.endswith(".py"):
        stellen = _zeichenketten(inhalt)
    else:
        stellen = [
            z for z in inhalt.splitlines() if not z.lstrip().startswith(("//", "*"))
        ]
    return [s for s in stellen if VERBOTEN.search(s)]


def test_kein_test_verweist_auf_nicht_verfolgte_dateien():
    funde = {}
    for datei in sorted(TESTS.rglob("*")):
        relativ = datei.relative_to(TESTS)
        if (
            datei.suffix not in ENDUNGEN
            or AUSGENOMMEN & set(relativ.parts)
            or datei == Path(__file__).resolve()
        ):
            continue
        name = relativ.as_posix()
        treffer = set(verweise(name, datei.read_text(encoding="utf-8")))
        treffer -= TESTDATEN.get(name, set())
        if treffer:
            funde[name] = sorted(treffer)
    assert funde == {}


@pytest.mark.parametrize(
    ("name", "inhalt"),
    [
        ("probe.py", 'pfad = WURZEL / "docs" / "schema.sql"'),
        ("probe.py", 'open("docs/schema.sql")'),
        ("probe.py", f'pfad = WURZEL / ".{_K}"'),
        ("probe.py", 'text = lesen(f"{wurzel}/' + _K.upper() + '.md")'),
        ("probe.js", 'readFileSync("../../docs/soll.png");'),
        ("probe.js", 'join(wurzel, "docs", "soll.png");'),
    ],
)
def test_kuenstlicher_zugriff_wird_gefunden(name, inhalt):
    assert verweise(name, inhalt)


@pytest.mark.parametrize(
    ("name", "inhalt"),
    [
        ("probe.py", '"""Sollwerte: `docs/beispiel.md`."""\n# docs/x\nwert = 1'),
        ("probe.py", 'name = "dokumente"'),
        ("probe.js", "// siehe docs/beispiel.md"),
    ],
)
def test_erwaehnung_ohne_zugriff_ist_erlaubt(name, inhalt):
    assert verweise(name, inhalt) == []
