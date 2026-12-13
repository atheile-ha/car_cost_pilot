"""AP5 Teil C: Komplettexport über signierten Einmal-Link (Pflicht 8, H4, H6)."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from homeassistant.util import dt as dt_util

from custom_components.car_cost_pilot.kern.daten import migrationen

from .hilfen_ap05 import METASPALTEN, TABELLEN
from .hilfen_ha import roh
from .hilfen_ws import umgebung_fixture  # noqa: F401  (Fixture `umgebung`)


async def _vorbereiten(umgebung) -> dict:
    return await umgebung.ok("export_vorbereiten")


async def _laden(client, url: str) -> tuple[bytes, dict]:
    antwort = await client.get(url)
    assert antwort.status == 200, antwort.status
    return await antwort.read(), antwort.headers


async def _inhalt(umgebung, client) -> dict:
    roh_inhalt, _ = await _laden(client, (await _vorbereiten(umgebung))["url"])
    return json.loads(roh_inhalt.decode("utf-8"))


async def test_antwort_mit_signiertem_kurzlebigem_link(umgebung):
    antwort = await _vorbereiten(umgebung)
    assert set(antwort) == {"url", "gueltig_bis"}
    teile = urlsplit(antwort["url"])
    assert teile.scheme == teile.netloc == ""
    assert teile.path.startswith("/api/car_cost_pilot/export/")
    assert "authSig" in parse_qs(teile.query)
    assert len(teile.path.rsplit("/", 1)[1]) >= 32
    rest = datetime.fromisoformat(antwort["gueltig_bis"]) - dt_util.utcnow()
    assert timedelta(seconds=50) < rest <= timedelta(seconds=60)
    zweite = await _vorbereiten(umgebung)
    assert urlsplit(zweite["url"]).path != teile.path


async def test_einmaliger_abruf_mit_kopfzeilen(umgebung, hass_client_no_auth):
    client = await hass_client_no_auth()
    url = (await _vorbereiten(umgebung))["url"]
    heute = {dt_util.now().date(), dt_util.utcnow().date()}
    _, kopf = await _laden(client, url)
    treffer = re.fullmatch(
        r'attachment; filename="car_cost_pilot_export_(\d{4}-\d{2}-\d{2})\.json"',
        kopf["Content-Disposition"],
    )
    assert treffer and datetime.fromisoformat(treffer[1]).date() in heute
    assert kopf["Cache-Control"] == "no-store"
    assert (await client.get(url)).status == 404


async def test_nur_ein_offener_export(umgebung, hass_client_no_auth):
    client = await hass_client_no_auth()
    erste = (await _vorbereiten(umgebung))["url"]
    zweite = (await _vorbereiten(umgebung))["url"]
    assert (await client.get(erste)).status == 404
    assert (await client.get(zweite)).status == 200


async def test_abgelaufener_link(umgebung, hass_client_no_auth, hass_client, freezer):
    ohne_anmeldung = await hass_client_no_auth()
    admin = await hass_client(umgebung.token["admin"])
    url = (await _vorbereiten(umgebung))["url"]
    freezer.tick(timedelta(seconds=61))
    # Die abgelaufene Signatur weist bereits Home Assistant ab.
    assert (await ohne_anmeldung.get(url)).status in (401, 404)
    # Der Schlüssel selbst ist ebenfalls abgelaufen.
    assert (await admin.get(urlsplit(url).path)).status == 404


@pytest.mark.parametrize("profil", ["erfassen", "finanz", "beide", "ohne"])
async def test_ansicht_prueft_admin(umgebung, hass_client, hass_client_no_auth, profil):
    fremd = await hass_client(umgebung.token[profil])
    ohne_anmeldung = await hass_client_no_auth()
    url = (await _vorbereiten(umgebung))["url"]
    pfad = urlsplit(url).path
    assert (await ohne_anmeldung.get(pfad)).status == 401
    antwort = await fremd.get(pfad)
    assert antwort.status in (401, 403)
    assert b"car_cost_pilot" not in await antwort.read()
    # Der abgewiesene Abruf verbraucht den Link nicht.
    assert (await ohne_anmeldung.get(url)).status == 200


async def test_format_und_inhalt(umgebung, hass_client_no_auth):
    client = await hass_client_no_auth()
    weg = await umgebung.papierkorb_posten()
    await roh(
        umgebung.hass,
        "INSERT INTO einstellung (schluessel, wert) VALUES (?, ?)",
        ("migration_angehalten", json.dumps({"version": 1})),
    )
    url = (await _vorbereiten(umgebung))["url"]
    roh_inhalt, _ = await _laden(client, url)
    assert b"\n " not in roh_inhalt
    text = roh_inhalt.decode("utf-8")
    daten = json.loads(text)
    assert list(daten) == [
        "format",
        "version",
        "schema_version",
        "erstellt",
        "synthetisch",
        "tabellen",
    ]
    assert (daten["format"], daten["version"]) == ("car_cost_pilot", 1)
    assert daten["schema_version"] == max(s.version for s in migrationen.SCHRITTE)
    assert daten["synthetisch"] is False
    assert datetime.fromisoformat(daten["erstellt"]).utcoffset() == timedelta(0)
    assert list(daten["tabellen"]) == list(TABELLEN)
    for name, zeilen in daten["tabellen"].items():
        for zeile in zeilen:
            assert not METASPALTEN & set(zeile), name
        ids = [zeile["id"] for zeile in zeilen if "id" in zeile]
        assert ids == sorted(ids)
    assert weg not in text
    assert "migration_angehalten" not in text
    assert "protokoll" not in daten["tabellen"]


async def test_fachliche_spalten_und_werte(umgebung, hass_client_no_auth):
    client = await hass_client_no_auth()
    daten = (await _inhalt(umgebung, client))["tabellen"]
    ids = umgebung.ids
    posten = {z["id"]: z for z in daten["kostenposten"]}[ids["posten_positionen"]]
    assert posten["positionen"][0] == {"bezeichnung": "Material", "betrag_cent": 10_000}
    assert posten["betrag_cent"] == 25_000
    assert set(posten) == {
        "id",
        "fahrzeug_id",
        "datum",
        "kategorie",
        "unterart",
        "bezeichnung",
        "betrag_cent",
        "positionen",
        "km",
        "leistung_von",
        "leistung_bis",
        "durchgefuehrt_von",
        "material",
        "bemerkung",
        "tags",
        "regel_id",
        "regel_faellig_am",
        "status",
    }
    rechte = {z["benutzer_id"]: z for z in daten["berechtigung"]}
    finanz = rechte[umgebung.benutzer["finanz"].id]
    assert (finanz["erfassen"], finanz["finanzdetails"]) == (False, True)


async def test_kinder_eines_geloeschten_fahrzeugs_fehlen(umgebung, hass_client_no_auth):
    client = await hass_client_no_auth()
    await umgebung.ok("fahrzeug_loeschen", eintrag_id=umgebung.ids["b"])
    daten = (await _inhalt(umgebung, client))["tabellen"]
    text = json.dumps(daten)
    assert umgebung.ids["b"] not in text
    assert umgebung.ids["tankung_b1"] not in text
    assert umgebung.ids["a"] in text


async def test_export_ist_deterministisch(umgebung, hass_client_no_auth, freezer):
    client = await hass_client_no_auth()
    freezer.move_to(datetime.now(UTC))
    erste, _ = await _laden(client, (await _vorbereiten(umgebung))["url"])
    zweite, _ = await _laden(client, (await _vorbereiten(umgebung))["url"])
    assert erste == zweite
