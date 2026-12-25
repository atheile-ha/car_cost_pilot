"""FIX-011: Eine Unterart muss zur Kategorie des Kostenpostens passen.

Alle Werte sind erfunden.
"""

from __future__ import annotations

import pytest

from .hilfen_ws import posten, umgebung_fixture  # noqa: F401

ABGELEHNT = ("invalid_format", "ungueltige_daten")


async def _listen_setzen(u) -> None:
    await u.ok(
        "auswahlliste_speichern",
        liste="unterarten",
        werte={"versicherung": ["Haftpflicht"], "wartung": ["Inspektion"]},
    )


async def test_fix_011_passende_unterart_wird_gespeichert(umgebung):
    await _listen_setzen(umgebung)
    antwort = await umgebung.ok(
        "kostenposten_speichern",
        werte=posten(umgebung.ids["a"], "2025-07-01", unterart="Inspektion"),
    )
    assert antwort["unterart"] == "Inspektion"


@pytest.mark.parametrize("weg", ["anlegen", "kategorie_wechseln", "unterart_aendern"])
async def test_fix_011_unterart_einer_anderen_kategorie_wird_abgelehnt(umgebung, weg):
    await _listen_setzen(umgebung)
    a = umgebung.ids["a"]
    if weg == "anlegen":
        daten = {"werte": posten(a, "2025-07-01", unterart="Haftpflicht")}
    else:
        kategorie, unterart = (
            ("versicherung", "Haftpflicht")
            if weg == "kategorie_wechseln"
            else ("wartung", "Inspektion")
        )
        vorhandener = await umgebung.ok(
            "kostenposten_speichern",
            werte=posten(a, "2025-07-01", kategorie=kategorie, unterart=unterart),
        )
        daten = {
            "eintrag_id": vorhandener["id"],
            "werte": {"kategorie": "wartung"}
            if weg == "kategorie_wechseln"
            else {"unterart": "Haftpflicht"},
        }
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("kostenposten_speichern", **daten)
    assert fehler["code"] in ABGELEHNT, fehler
    assert await umgebung.dump() == vorher
