"""AP7c Teil B7, Pflichtprüfung 25: strings.json und translations/*.json stimmen überein."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

KOMPONENTE = (
    Path(__file__).resolve().parents[2] / "custom_components" / "car_cost_pilot"
)


def _flach(wert: object, vorsatz: str = "") -> dict[str, str]:
    if isinstance(wert, dict):
        ergebnis: dict[str, str] = {}
        for schluessel, inhalt in wert.items():
            ergebnis.update(
                _flach(inhalt, f"{vorsatz}.{schluessel}" if vorsatz else schluessel)
            )
        return ergebnis
    return {vorsatz: str(wert)}


def _platzhalter(text: str) -> list[str]:
    return sorted(re.findall(r"\{([^}]+)\}", text))


def vergleiche(bezug: dict[str, str], andere: dict[str, str]) -> list[str]:
    probleme = [f"fehlt {k}" for k in bezug if k not in andere]
    probleme += [f"überzählig {k}" for k in andere if k not in bezug]
    probleme += [
        f"Platzhalter {k}"
        for k in bezug
        if k in andere and _platzhalter(bezug[k]) != _platzhalter(andere[k])
    ]
    probleme += [f"leer {k}" for k, v in andere.items() if not v.strip()]
    return probleme


def _laden(pfad: Path) -> dict[str, str]:
    return _flach(json.loads(pfad.read_text(encoding="utf-8")))


def test_p25_strings_json_existiert_und_ist_nicht_leer() -> None:
    assert len(_laden(KOMPONENTE / "strings.json")) > 10


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_p25_uebersetzung_hat_dieselben_schluessel_und_platzhalter_wie_strings_json(
    sprache: str,
) -> None:
    bezug = _laden(KOMPONENTE / "strings.json")
    assert (
        vergleiche(bezug, _laden(KOMPONENTE / "translations" / f"{sprache}.json")) == []
    )


def test_p25_jede_vorhandene_uebersetzung_ist_vollstaendig() -> None:
    bezug = _laden(KOMPONENTE / "strings.json")
    dateien = sorted((KOMPONENTE / "translations").glob("*.json"))
    assert {d.stem for d in dateien} >= {"de", "en"}
    for datei in dateien:
        assert vergleiche(bezug, _laden(datei)) == [], datei.name


def test_p25_ein_fehlender_englischer_schluessel_wird_gemeldet() -> None:
    en = _laden(KOMPONENTE / "translations" / "en.json")
    kaputt = dict(en)
    erster = next(iter(kaputt))
    del kaputt[erster]
    assert vergleiche(en, kaputt) == [f"fehlt {erster}"]
