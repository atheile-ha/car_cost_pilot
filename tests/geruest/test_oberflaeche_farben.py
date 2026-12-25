"""Farben der Oberfläche stehen nur in --ccp-Variablen (AP7c, Pflichtprüfung 22)."""

from __future__ import annotations

import re
from pathlib import Path

FRONTEND = (
    Path(__file__).resolve().parents[2]
    / "custom_components"
    / "car_cost_pilot"
    / "frontend"
)
FARBE = re.compile(
    r"(?<![&\w])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|\b(?:rgb|hsl)a?\(\s*\d"
)
DEFINITION = re.compile(r"--ccp-[\w-]+\s*:[^;]*;")
RUECKFALL = re.compile(r"var\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)")


def test_p22_farben_nur_als_variablen() -> None:
    funde = []
    for datei in sorted(FRONTEND.rglob("*.js")):
        if "vendor" in datei.parts:
            continue
        inhalt = datei.read_text(encoding="utf-8")
        rest = RUECKFALL.sub("", DEFINITION.sub("", inhalt))
        funde += [
            f"{datei.name}: {treffer.group()}" for treffer in FARBE.finditer(rest)
        ]
    assert funde == []
