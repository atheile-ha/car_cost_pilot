"""AP7a: zusätzliche Regeln für die Dateien unter frontend/ (Teil C)."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

_BASIS = Path(__file__).with_name("test_oberflaeche_regeln.py")
_SPEC = importlib.util.spec_from_file_location("oberflaeche_regeln_ap6", _BASIS)
assert _SPEC and _SPEC.loader
_AP6 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_AP6)

FRONTEND: Path = _AP6.FRONTEND
DATEIEN: list[Path] = _AP6.DATEIEN
NEU = ("eingabe.js", "formular.js", "bausteine/tankung-formular.js")
BROWSERDIALOG = re.compile(r"(?<![\w$.])(?:window\s*\.\s*)?(alert|confirm|prompt)\s*\(")


def dialoge(quelle: str) -> list[str]:
    """Aufrufe von alert, confirm und prompt im Code (ohne Kommentare und Zeichenketten)."""
    code, _ = _AP6.zerlegen(quelle)
    return [m.group(1) for m in BROWSERDIALOG.finditer(code)]


@pytest.mark.parametrize("name", NEU)
def test_neue_dateien_sind_vorhanden_und_nicht_leer(name):
    pfad = FRONTEND / name
    assert pfad.is_file(), name
    assert pfad.read_text(encoding="utf-8").strip(), name


@pytest.mark.parametrize(
    "pfad", DATEIEN, ids=lambda p: p.relative_to(FRONTEND).as_posix()
)
def test_keine_browserdialoge(pfad):
    assert dialoge(pfad.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    "quelle",
    [
        "alert('x')",
        "if (confirm('x')) { f(); }",
        "const a = prompt ('x');",
        "window.confirm('x')",
        "window . alert('x')",
        "x = () => { alert(1); };",
    ],
)
def test_selbsttest_erkennt_browserdialoge(quelle):
    assert dialoge(quelle)


@pytest.mark.parametrize(
    "quelle",
    [
        "const t = 'Confirm the alert, then prompt';",
        "// confirm(x) ist verboten",
        "/* alert(1) */",
        "this.confirmDelete(id);",
        "const bestaetigen = true; alertText = 'x';",
        "elem.alert(1);",
        "const promptText = `confirm(${x})`;",
    ],
)
def test_selbsttest_laesst_erlaubtes_zu(quelle):
    assert dialoge(quelle) == []
