"""AP7a Teil D: Kostenposten mit Positionen und offene Posten gegen das echte Backend.

Die Fälle stammen aus `tests/frontend/kosten-faelle.json` (gleiche Fälle wie im Formular).
Alle Werte sind erfunden; Sollwerte stammen aus `docs/arbeitspakete/AP07a.md` (D2, D4, Pflichtprüfung 10).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from .hilfen_ws import (
    posten,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

FAELLE = json.loads(
    (Path(__file__).resolve().parents[1] / "frontend" / "kosten-faelle.json").read_text(
        encoding="utf-8"
    )
)


async def _gespeichert(umgebung, bezeichnung: str) -> dict:
    liste = await umgebung.ok("kostenposten", "admin", fahrzeug_id=umgebung.ids["a"])
    treffer = [z for z in liste["eintraege"] if z["bezeichnung"] == bezeichnung]
    assert len(treffer) == 1, treffer
    return treffer[0]


@pytest.mark.parametrize("fall", FAELLE, ids=[f["name"] for f in FAELLE])
async def test_positionen_werden_wie_im_formular_gesendet_gespeichert(umgebung, fall):
    werte = posten(umgebung.ids["a"], "2026-03-15") | fall["werte"]
    await umgebung.ok("kostenposten_speichern", "beide", werte=werte)
    zeile = await _gespeichert(umgebung, fall["werte"]["bezeichnung"])
    assert zeile["betrag_cent"] == fall["werte"]["betrag_cent"]
    assert zeile["positionen"] == fall["werte"]["positionen"]
    assert sum(p["betrag_cent"] for p in zeile["positionen"]) == zeile["betrag_cent"]


async def test_summe_muss_zu_den_positionen_passen(umgebung):
    werte = posten(
        umgebung.ids["a"],
        "2026-03-15",
        bezeichnung="Falsche Summe",
        km=1000,
        betrag_cent=1,
        positionen=[{"bezeichnung": "Eins", "betrag_cent": 100}],
    )
    await umgebung.fehler("kostenposten_speichern", "beide", werte=werte)


async def test_ohne_positionen_ist_null_zulaessig_und_leere_liste_nicht(umgebung):
    a = umgebung.ids["a"]
    await umgebung.ok(
        "kostenposten_speichern",
        "beide",
        werte=posten(
            a, "2026-03-15", bezeichnung="Ohne Positionen", positionen=None, km=5
        ),
    )
    assert (await _gespeichert(umgebung, "Ohne Positionen"))["positionen"] is None
    await umgebung.fehler(
        "kostenposten_speichern",
        "beide",
        werte=posten(a, "2026-03-15", bezeichnung="Leere Liste", positionen=[], km=5),
    )


@pytest.mark.parametrize("feldname", ["status", "regel_id", "regel_faellig_am"])
async def test_kein_status_und_keine_regelfelder_ueber_den_befehl(umgebung, feldname):
    werte = posten(umgebung.ids["a"], "2026-03-15", km=5) | {feldname: "offen"}
    await umgebung.fehler("kostenposten_speichern", "beide", werte=werte)


async def test_bestaetigen_unveraendert_bucht_den_vorgeschlagenen_betrag(umgebung):
    vorher = await umgebung.lesen("kostenposten", umgebung.ids["offen_beide"])
    await umgebung.ok(
        "posten_bestaetigen", "beide", eintrag_id=umgebung.ids["offen_beide"]
    )
    nachher = await umgebung.lesen("kostenposten", umgebung.ids["offen_beide"])
    assert nachher["status"] == "gebucht"
    assert nachher["betrag_cent"] == vorher["betrag_cent"]
    assert nachher["datum"] == vorher["datum"]


@pytest.mark.parametrize(
    "aenderung",
    [{"betrag_cent": -4200}, {"datum": "2026-02-02"}, {"bemerkung": "Geändert"}],
)
async def test_bestaetigen_ueberschreibt_nur_gesendete_felder(umgebung, aenderung):
    kennung = umgebung.ids["offen_beide"]
    vorher = await umgebung.lesen("kostenposten", kennung)
    await umgebung.ok("posten_bestaetigen", "beide", eintrag_id=kennung, **aenderung)
    nachher = await umgebung.lesen("kostenposten", kennung)
    assert nachher["status"] == "gebucht"
    for schluessel in ("betrag_cent", "datum", "bemerkung"):
        erwartet = aenderung.get(schluessel, vorher[schluessel])
        assert nachher[schluessel] == erwartet, schluessel
