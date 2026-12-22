"""AP7c, Pflichtprüfung 7: Demodatensatz in einer leeren migrierten Datenbank.

Alle Werte sind erfunden (Datei `demodaten/demodaten.json`).
"""

from __future__ import annotations

import json

import pytest

from .hilfen_ap05 import DEMODATEN, vorschau
from .hilfen_ws import Umgebung


@pytest.fixture
async def eingespielt(hass, hass_ws_client, hass_client):
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    client = await hass_client(umgebung.token["admin"])
    inhalt = json.loads(await hass.async_add_executor_job(DEMODATEN.read_bytes))
    ergebnis = await vorschau(client, inhalt)
    assert ergebnis["pruefbericht"]["gueltig"] is True, ergebnis["pruefbericht"]
    await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    yield umgebung, inhalt["tabellen"]
    await umgebung.schliessen()


async def test_p7_fuenf_aktive_mit_beendeten_sechs_fahrzeuge(eingespielt):
    umgebung, _ = eingespielt
    aktiv = (await umgebung.ok("fahrzeuge", mit_beendeten=False))["eintraege"]
    alle = (await umgebung.ok("fahrzeuge", mit_beendeten=True))["eintraege"]
    assert len(aktiv) == 5
    assert len(alle) == 6
    assert {e["id"] for e in aktiv} < {e["id"] for e in alle}


async def test_p7_inhalt_des_demodatensatzes(eingespielt):
    umgebung, tabellen = eingespielt
    fahrzeuge = tabellen["fahrzeug"]
    beendet = {
        b["fahrzeug_id"]
        for b in tabellen["besitz"]
        if b.get("ende") and not b.get("ende_geplant")
    }
    antriebe_aktiv = {f["antrieb"] for f in fahrzeuge if f["id"] not in beendet}
    assert {"verbrenner", "phev", "elektro"} <= antriebe_aktiv
    assert beendet

    assert any(r["modus"] == "bestaetigung" for r in tabellen["regel"])
    assert any(k["status"] == "offen" for k in tabellen["kostenposten"])

    teil = [t for t in tabellen["tankung"] if not t["voll"]]
    assert any(
        t["fuellstand_prozent"] and t["fuellstand_vorher_prozent"] is None for t in teil
    )
    assert any(t["fuellstand_prozent"] and t["fuellstand_vorher_prozent"] for t in teil)
    assert any(
        "tankinhalt_geschaetzt" in t["merker"] and t["fuellstand_prozent"] is None
        for t in tabellen["tankung"]
    )

    for fahrzeug in fahrzeuge:
        assert fahrzeug["fahrzeugbild"]
        bild = await umgebung.ok("fahrzeugbild", fahrzeug_id=fahrzeug["id"])
        assert bild["gross"]


async def test_p3_demodaten_version_5_mit_gas_diesel_hybrid_und_ladestand(eingespielt):
    _, tabellen = eingespielt
    fahrzeuge = tabellen["fahrzeug"]

    def ids(tabelle: str, **mit) -> set:
        return {
            z["fahrzeug_id"]
            for z in tabellen[tabelle]
            if all(z.get(k) == v for k, v in mit.items())
        }

    gas = {f["id"] for f in fahrzeuge if f["kraftstoffart"] == "cng"}
    assert gas & ids("tankung")
    hybrid = {
        f["id"]
        for f in fahrzeuge
        if f["antrieb"] == "phev" and f["kraftstoffart"] == "diesel"
    }
    assert (
        hybrid
        & ids("tankung")
        & ids("ladung")
        & ids("kostenposten", kategorie="wartung", unterart="AdBlue")
    )
    ladungen = tabellen["ladung"]
    assert any(z.get("soc_nach") is None for z in ladungen)
    assert any(z.get("soc_nach") is not None for z in ladungen)
