"""FIX-006: Rauchtest AP6, Ansicht „Fahrzeuge“ mit den Demodaten.

Ablauf wie auf der Testinstanz: Demodaten über den Import einspielen, danach
als Admin und als Benutzer mit eingetragenen Rechten die Fahrzeuge abrufen.
"""

from __future__ import annotations

import json

import pytest

from custom_components.car_cost_pilot.kern.daten import zugriff

from .hilfen_ap05 import DEMODATEN, vorschau
from .hilfen_ha import kontext
from .hilfen_ws import Umgebung

NAMEN = {
    "Musterkombi",
    "Stadtflitzer",
    "Pendlerlimousine",
    "Stromer",
    "Erdgaskombi",
}


@pytest.fixture
async def instanz(hass, hass_ws_client, hass_client):
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    client = await hass_client(umgebung.token["admin"])
    inhalt = json.loads(DEMODATEN.read_text(encoding="utf-8"))
    ergebnis = await vorschau(client, inhalt)
    await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    yield umgebung
    await umgebung.schliessen()


async def test_fix_006_admin_sieht_demofahrzeuge_mit_kaufpreis(instanz):
    antwort = await instanz.ok("fahrzeuge", mit_beendeten=False)
    eintraege = antwort["eintraege"]
    assert {e["name"] for e in eintraege} == NAMEN
    assert {e["besitz"]["kaufpreis_cent"] for e in eintraege} == {
        2150000,
        1380000,
        3290000,
        1760000,
        None,
    }


@pytest.mark.parametrize(
    ("profil", "mit_preis"), [("erfassen", False), ("beide", True)]
)
async def test_fix_006_benutzer_mit_rechten_sehen_fahrzeuge(instanz, profil, mit_preis):
    await instanz.db(
        zugriff.berechtigung_setzen,
        instanz.benutzer[profil].id,
        True,
        mit_preis,
        kontext(benutzer=instanz.benutzer["admin"].id),
    )
    rechte = await instanz.ok("rechte", profil=profil)
    assert rechte["erfassen"] is True
    antwort = await instanz.ok("fahrzeuge", profil=profil, mit_beendeten=False)
    eintraege = antwort["eintraege"]
    assert {e["name"] for e in eintraege} == NAMEN
    assert all(("kaufpreis_cent" in e["besitz"]) is mit_preis for e in eintraege)
