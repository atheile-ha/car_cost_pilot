"""AP7c Teil A: Füllstand vorher, Standardwerte, eigene Einstellungen, Vorschläge, Schreibweise.

Sollwerte: `docs/arbeitspakete/AP07c.md` (Teil A, Pflichtprüfungen 2 bis 6). Alle Werte
sind erfunden. Die Nummer der Pflichtprüfung steht im Testnamen (`test_pN_…`).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from .hilfen_ap05 import datei, fahrzeugzeile, hochladen, kennung
from .hilfen_ws import (
    BESITZ,
    FEHLENDE_ID,
    PROFILE,
    Umgebung,
    alle_schluessel,
    darf,
    posten,
    tankung,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

UNGUELTIG = ("invalid_format", "ungueltige_daten")
WURZEL = Path(__file__).resolve().parents[2]


def _feld_genannt(fehler: dict, feld: str) -> None:
    assert fehler["code"] == "ungueltige_daten", fehler
    assert feld in fehler["message"], fehler


def _teil(umgebung, **abweichung) -> dict:
    return tankung(umgebung.ids["a"], "2025-07-01", 12500, voll=False, **abweichung)


async def _tankungen(umgebung, profil="admin") -> list[dict]:
    liste = await umgebung.ok("tankungen", profil, fahrzeug_id=umgebung.ids["a"])
    return [z for z in liste["eintraege"] if z["km"] == 12500]


# ------------------------------------------------- P2: Füllstand vorher (A2)
@pytest.mark.parametrize(
    ("vorher", "nachher"),
    [(0, None), (99, None), (20, None), (20, 60), (0, 1), (98, 99), (99, 100)],
)
async def test_p2_vorher_nachher_gueltig(umgebung, vorher, nachher):
    werte = _teil(umgebung, fuellstand_vorher_prozent=vorher)
    if nachher is not None:
        werte["fuellstand_prozent"] = nachher
    await umgebung.ok("tankung_speichern", "erfassen", werte=werte)
    zeile = (await _tankungen(umgebung, "erfassen"))[0]
    assert zeile["fuellstand_vorher_prozent"] == vorher
    assert zeile.get("fuellstand_prozent") == nachher


@pytest.mark.parametrize(
    "abweichung",
    [
        {"fuellstand_vorher_prozent": -1},
        {"fuellstand_vorher_prozent": 100},
        {"fuellstand_vorher_prozent": "leer"},
        {"fuellstand_vorher_prozent": 20.5},
        {"fuellstand_vorher_prozent": 50, "fuellstand_prozent": 50},
        {"fuellstand_vorher_prozent": 60, "fuellstand_prozent": 40},
        {"voll": True, "fuellstand_vorher_prozent": 10},
    ],
    ids=["negativ", "100", "text", "bruch", "gleich", "umgekehrt", "voll"],
)
async def test_p2_vorher_ungueltig_nennt_das_feld(umgebung, abweichung):
    werte = _teil(umgebung) | abweichung
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("tankung_speichern", werte=werte)
    _feld_genannt(fehler, "fuellstand_vorher_prozent")
    assert "leer" not in fehler["message"]
    assert await umgebung.dump() == vorher


async def test_p2_aenderung_auf_voll_mit_vorher_abgelehnt(umgebung):
    await umgebung.ok(
        "tankung_speichern", werte=_teil(umgebung, fuellstand_vorher_prozent=30)
    )
    kennung_ = (await _tankungen(umgebung))[0]["id"]
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "tankung_speichern", eintrag_id=kennung_, werte={"voll": True}
    )
    _feld_genannt(fehler, "fuellstand_vorher_prozent")
    assert await umgebung.dump() == vorher


async def test_p2_vorher_in_listen_und_kennzahlen_sichtbar_wie_nachher(umgebung):
    await umgebung.ok(
        "tankung_speichern", werte=_teil(umgebung, fuellstand_vorher_prozent=30)
    )
    for profil in ("erfassen", "beide", "admin"):
        zeile = (await _tankungen(umgebung, profil))[0]
        assert zeile["fuellstand_vorher_prozent"] == 30
    kennzahlen = await umgebung.ok("kennzahlen", "admin", fahrzeug_id=umgebung.ids["a"])
    assert "aus_fuellstand" in alle_schluessel(kennzahlen)
    liste = await umgebung.ok("tankungsliste", "admin", fahrzeug_id=umgebung.ids["a"])
    assert "aus_fuellstand" in alle_schluessel(liste)


async def _export(umgebung, client) -> dict:
    url = (await umgebung.ok("export_vorbereiten"))["url"]
    antwort = await client.get(urlsplit(url).path)
    assert antwort.status == 200
    return json.loads((await antwort.read()).decode("utf-8"))


async def test_p2_export_enthaelt_vorher_in_jeder_zeile(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    await umgebung.ok(
        "tankung_speichern", werte=_teil(umgebung, fuellstand_vorher_prozent=35)
    )
    zeilen = (await _export(umgebung, client))["tabellen"]["tankung"]
    assert all("fuellstand_vorher_prozent" in z for z in zeilen)
    assert [z for z in zeilen if z["fuellstand_vorher_prozent"] == 35]


@pytest.fixture
async def leer(hass, hass_ws_client, hass_client):
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    await umgebung.client("admin")
    yield umgebung, await hass_client(umgebung.token["admin"])
    await umgebung.schliessen()


def _datei(**felder) -> dict:
    fz = fahrzeugzeile(1)
    zeile = {"id": kennung(3)} | tankung(fz["id"], "2025-02-10", 10500)
    return datei(
        {
            "fahrzeug": [fz],
            "besitz": [{"id": kennung(2), "fahrzeug_id": fz["id"]} | BESITZ],
            "tankung": [zeile | felder],
        }
    )


@pytest.mark.parametrize("vorher", [0, 99, None])
async def test_p2_import_mit_und_ohne_vorher(leer, vorher):
    umgebung, client = leer
    felder = {"voll": 0}
    if vorher is not None:
        felder["fuellstand_vorher_prozent"] = vorher
    status, koerper = await hochladen(client, _datei(**felder))
    assert status == 200, (status, koerper)
    assert koerper["pruefbericht"]["gueltig"] is True, koerper["pruefbericht"]
    await umgebung.ok("import_ausfuehren", import_id=koerper["import_id"])
    gelesen = await umgebung.lesen("tankung", kennung(3))
    assert gelesen["fuellstand_vorher_prozent"] == vorher


@pytest.mark.parametrize(
    "felder",
    [
        {"voll": 0, "fuellstand_vorher_prozent": -1},
        {"voll": 0, "fuellstand_vorher_prozent": 100},
        {"voll": 1, "fuellstand_vorher_prozent": 10},
        {"voll": 0, "fuellstand_vorher_prozent": 60, "fuellstand_prozent": 40},
    ],
)
async def test_p2_import_mit_ungueltigem_vorher_abgelehnt(leer, felder):
    umgebung, client = leer
    vorher = await umgebung.dump()
    status, koerper = await hochladen(client, _datei(**felder))
    gueltig = status == 200 and koerper["pruefbericht"]["gueltig"]
    assert not gueltig, koerper
    assert await umgebung.dump() == vorher


# --------------------------------------------- P3: Standard Land und Währung
async def test_p3_standardwerte_ohne_eintrag(umgebung):
    einstellungen = await umgebung.ok("einstellungen")
    assert einstellungen["standard_land"] == "DE"
    assert einstellungen["standard_waehrung"] == "EUR"
    for profil in ("erfassen", "finanz", "beide", "admin"):
        antwort = await umgebung.ok("auswahllisten", profil)
        assert antwort["vorgaben"] == {"land": "DE", "waehrung": "EUR"}


async def test_p3_lesen_speichert_nichts(umgebung):
    vorher = await umgebung.dump()
    await umgebung.ok("einstellungen")
    await umgebung.ok("auswahllisten", "erfassen")
    assert await umgebung.dump() == vorher


async def test_p3_speichern_und_lesen(umgebung):
    await umgebung.ok(
        "einstellungen_speichern", standard_land="AT", standard_waehrung="CHF"
    )
    einstellungen = await umgebung.ok("einstellungen")
    assert (einstellungen["standard_land"], einstellungen["standard_waehrung"]) == (
        "AT",
        "CHF",
    )
    assert (await umgebung.ok("auswahllisten", "erfassen"))["vorgaben"] == {
        "land": "AT",
        "waehrung": "CHF",
    }


@pytest.mark.parametrize(
    ("feld", "wert"),
    [
        ("standard_land", "de"),
        ("standard_land", "DEU"),
        ("standard_land", "D"),
        ("standard_land", ""),
        ("standard_land", None),
        ("standard_land", 12),
        ("standard_waehrung", "eur"),
        ("standard_waehrung", "EU"),
        ("standard_waehrung", "EURO"),
        ("standard_waehrung", None),
        ("standard_waehrung", 3),
    ],
)
async def test_p3_ungueltige_werte_abgelehnt(umgebung, feld, wert):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("einstellungen_speichern", **{feld: wert})
    assert fehler["code"] in UNGUELTIG, fehler
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("profil", ["erfassen", "finanz", "beide", "ohne"])
async def test_p3_nur_admin_darf_speichern(umgebung, profil):
    vorher = await umgebung.dump()
    await umgebung.erwarte(
        "unauthorized", "einstellungen_speichern", profil, standard_land="AT"
    )
    assert await umgebung.dump() == vorher


async def test_p3_im_protokoll_und_im_export(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    await umgebung.ok("einstellungen_speichern", standard_land="AT")
    inhalt = await _export(umgebung, client)
    eintraege = {z["schluessel"]: z["wert"] for z in inhalt["tabellen"]["einstellung"]}
    assert eintraege["standard_land"] == "AT"
    assert "standard_land" in json.dumps(await umgebung.ok("protokoll"))


async def test_p3_import_uebernimmt_standardwerte(leer):
    umgebung, client = leer
    inhalt = datei(
        {"einstellung": [{"schluessel": "standard_waehrung", "wert": "CHF"}]}
    )
    status, koerper = await hochladen(client, inhalt)
    assert status == 200, (status, koerper)
    assert koerper["pruefbericht"]["gueltig"] is True, koerper["pruefbericht"]
    await umgebung.ok("import_ausfuehren", import_id=koerper["import_id"])
    assert (await umgebung.ok("einstellungen"))["standard_waehrung"] == "CHF"


@pytest.mark.parametrize(
    ("schluessel", "wert"),
    [("standard_land", "de"), ("standard_land", 12), ("standard_waehrung", "EURO")],
)
async def test_p3_import_mit_ungueltigem_standardwert_abgelehnt(leer, schluessel, wert):
    umgebung, client = leer
    vorher = await umgebung.dump()
    inhalt = datei({"einstellung": [{"schluessel": schluessel, "wert": wert}]})
    status, koerper = await hochladen(client, inhalt)
    assert not (status == 200 and koerper["pruefbericht"]["gueltig"]), koerper
    assert await umgebung.dump() == vorher


# ----------------------------------------------- P4: eigene Einstellungen (A3)
@pytest.mark.parametrize("profil", [p for p in PROFILE if p != "ohne"])
async def test_p4_standard_ist_auto(umgebung, profil):
    antwort = await umgebung.ok("eigene_einstellungen", profil)
    assert antwort == {"darstellung": "auto"}


@pytest.mark.parametrize("wert", ["hell", "dunkel", "auto"])
async def test_p4_speichern_und_lesen_je_benutzer(umgebung, wert):
    await umgebung.ok(
        "eigene_einstellung_speichern", "erfassen", schluessel="darstellung", wert=wert
    )
    assert await umgebung.ok("eigene_einstellungen", "erfassen") == {
        "darstellung": wert
    }
    assert await umgebung.ok("eigene_einstellungen", "finanz") == {
        "darstellung": "auto"
    }
    assert await umgebung.ok("eigene_einstellungen", "admin") == {"darstellung": "auto"}


@pytest.mark.parametrize(
    "eingabe",
    [
        {"schluessel": "sprache", "wert": "de"},
        {"schluessel": "darstellung", "wert": "bunt"},
        {"schluessel": "darstellung", "wert": None},
        {"schluessel": "darstellung", "wert": 3},
        {"schluessel": 5, "wert": "hell"},
    ],
)
async def test_p4_ungueltig_aendert_nichts(umgebung, eingabe):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "eigene_einstellung_speichern", "erfassen", **eingabe
    )
    assert fehler["code"] in UNGUELTIG, fehler
    assert "bunt" not in fehler["message"]
    assert await umgebung.dump() == vorher


async def test_p4_unbekannter_schluessel_ist_ungueltige_daten(umgebung):
    await umgebung.erwarte(
        "ungueltige_daten",
        "eigene_einstellung_speichern",
        "erfassen",
        schluessel="sprache",
        wert="de",
    )


async def test_p4_benutzer_id_in_der_eingabe_ist_invalid_format(umgebung):
    vorher = await umgebung.dump()
    await umgebung.erwarte(
        "invalid_format",
        "eigene_einstellung_speichern",
        "erfassen",
        schluessel="darstellung",
        wert="hell",
        benutzer_id=umgebung.benutzer["finanz"].id,
    )
    await umgebung.erwarte(
        "invalid_format",
        "eigene_einstellungen",
        "erfassen",
        benutzer_id=umgebung.benutzer["finanz"].id,
    )
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    "befehl", ["eigene_einstellungen", "eigene_einstellung_speichern"]
)
@pytest.mark.parametrize("profil", list(PROFILE))
async def test_p4_rechte(umgebung, befehl, profil):
    eingabe = await umgebung.eingabe(befehl, profil)
    vorher = await umgebung.dump()
    if darf(profil, befehl):
        await umgebung.ok(befehl, profil, **eingabe)
    else:
        await umgebung.erwarte("unauthorized", befehl, profil, **eingabe)
        assert await umgebung.dump() == vorher


async def test_p4_aenderung_im_protokoll_und_nicht_im_export(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    await umgebung.ok(
        "eigene_einstellung_speichern",
        "erfassen",
        schluessel="darstellung",
        wert="hell",
    )
    assert "benutzer_einstellung" in json.dumps(await umgebung.ok("protokoll"))
    inhalt = await _export(umgebung, client)
    assert "benutzer_einstellung" not in json.dumps(inhalt)


async def test_p4_import_lehnt_die_tabelle_ab(leer):
    _, client = leer
    inhalt = datei(
        {
            "benutzer_einstellung": [
                {
                    "benutzer_id": "x",
                    "schluessel": "darstellung",
                    "wert": "hell",
                    "geaendert_am": "2025-01-01T00:00:00Z",
                }
            ]
        }
    )
    status, koerper = await hochladen(client, inhalt)
    assert not (status == 200 and koerper["pruefbericht"]["gueltig"]), koerper


# ------------------------------------------------------ P5: Vorschläge (A4)
async def _posten(umgebung, fahrzeug, datum, benutzer=None, **felder):
    from .hilfen_ws import anlegen

    return await umgebung.db(
        anlegen, "kostenposten", posten(fahrzeug, datum, **felder), benutzer
    )


async def test_p5_durchgefuehrt_von_zusammenfuehren_sortieren_filtern(umgebung):
    a, b = umgebung.ids["a"], umgebung.ids["b"]
    for datum, fz, name in [
        ("2025-01-01", a, "Werkstatt Müller"),
        ("2025-02-01", a, "werkstatt müller"),
        ("2025-03-01", b, "Werkstatt Müller"),
        ("2025-04-01", a, "Autohaus Beta"),
        ("2025-05-01", b, "Autohaus Beta"),
        ("2025-06-01", a, "Zeitnah Garage"),
        ("2025-06-02", a, ""),
        ("2025-06-03", a, "x" * 121),
    ]:
        await _posten(umgebung, fz, datum, durchgefuehrt_von=name)
    werte = (
        await umgebung.ok("kostenposten_vorschlaege", "admin", feld="durchgefuehrt_von")
    )["werte"]
    assert werte[:3] == ["Werkstatt Müller", "Autohaus Beta", "Zeitnah Garage"]
    assert "" not in werte
    assert "x" * 121 not in werte
    assert len({w.casefold() for w in werte}) == len(werte)


async def test_p5_material_je_fahrzeug_und_pflichtangaben(umgebung):
    a, b = umgebung.ids["a"], umgebung.ids["b"]
    await _posten(umgebung, a, "2025-01-01", material="Öl 5W30")
    await _posten(umgebung, a, "2025-01-02", material="öl 5w30")
    await _posten(umgebung, b, "2025-01-03", material="Bremsscheiben")
    antwort = await umgebung.ok(
        "kostenposten_vorschlaege", "admin", feld="material", fahrzeug_id=a
    )
    assert "Bremsscheiben" not in antwort["werte"]
    assert len([w for w in antwort["werte"] if w.casefold() == "öl 5w30"]) == 1
    await umgebung.erwarte(
        "ungueltige_daten", "kostenposten_vorschlaege", "admin", feld="material"
    )
    await umgebung.erwarte(
        "ungueltige_daten",
        "kostenposten_vorschlaege",
        "admin",
        feld="durchgefuehrt_von",
        fahrzeug_id=a,
    )
    await umgebung.erwarte(
        "ungueltige_daten", "kostenposten_vorschlaege", "admin", feld="bezeichnung"
    )
    await umgebung.erwarte(
        "not_found",
        "kostenposten_vorschlaege",
        "admin",
        feld="material",
        fahrzeug_id=FEHLENDE_ID,
    )


async def test_p5_papierkorb_wird_ausgeschlossen(umgebung):
    from custom_components.car_cost_pilot.kern.daten import papierkorb

    from .hilfen_ha import kontext

    kennung_ = await _posten(umgebung, umgebung.ids["a"], "2025-03-01", material="Weg")
    await umgebung.db(
        lambda v: papierkorb.loeschen(v, "kostenposten", kennung_, kontext())
    )
    antwort = await umgebung.ok(
        "kostenposten_vorschlaege",
        "admin",
        feld="material",
        fahrzeug_id=umgebung.ids["a"],
    )
    assert "Weg" not in antwort["werte"]


async def test_p5_nur_eigene_eintraege_bei_nur_erfassen(umgebung):
    a = umgebung.ids["a"]
    eigener = umgebung.benutzer["erfassen"].id
    await _posten(
        umgebung, a, "2025-01-01", eigener, durchgefuehrt_von="Eigene Werkstatt"
    )
    await _posten(umgebung, a, "2025-01-02", None, durchgefuehrt_von="Fremde Werkstatt")
    for profil, erwartet in (("erfassen", {"Eigene Werkstatt"}), ("finanz", None)):
        werte = (
            await umgebung.ok(
                "kostenposten_vorschlaege", profil, feld="durchgefuehrt_von"
            )
        )["werte"]
        if erwartet:
            assert set(werte) == erwartet
        else:
            assert {"Eigene Werkstatt", "Fremde Werkstatt"} <= set(werte)


async def test_p5_hoechstens_200_werte(umgebung):
    for nummer in range(205):
        await _posten(
            umgebung,
            umgebung.ids["a"],
            "2025-01-01",
            durchgefuehrt_von=f"Firma {nummer:03d}",
        )
    werte = (await umgebung.ok("kostenposten_vorschlaege", feld="durchgefuehrt_von"))[
        "werte"
    ]
    assert len(werte) == 200


@pytest.mark.parametrize("profil", list(PROFILE))
async def test_p5_rechte(umgebung, profil):
    eingabe = await umgebung.eingabe("kostenposten_vorschlaege", profil)
    if darf(profil, "kostenposten_vorschlaege"):
        await umgebung.ok("kostenposten_vorschlaege", profil, **eingabe)
    else:
        await umgebung.erwarte(
            "unauthorized", "kostenposten_vorschlaege", profil, **eingabe
        )


# ------------------------------------------------------ P6: Schreibweise (A5)
async def test_p6_auswahlwerte_behalten_die_schreibweise(umgebung):
    await umgebung.ok(
        "auswahlliste_speichern",
        liste="unterarten",
        werte={"wartung": ["Reifen und Räder", "AdBlue"]},
    )
    antwort = await umgebung.ok("auswahllisten", "erfassen")
    assert antwort["unterarten"]["wartung"] == ["Reifen und Räder", "AdBlue"]


async def test_p6_umbenennen_behaelt_die_schreibweise(umgebung):
    await umgebung.ok("auswahlliste_speichern", liste="tags", werte=["Urlaub"])
    await umgebung.ok(
        "auswahlwert_umbenennen", liste="tags", alt="Urlaub", neu="Reisen Und Mehr"
    )
    assert (await umgebung.ok("auswahllisten", "erfassen"))["tags"] == [
        "Reisen Und Mehr"
    ]


def test_p6_frontend_ohne_kleinschreibung_erzwingen():
    treffer = []
    for pfad in (WURZEL / "frontend").rglob("*"):
        if pfad.suffix not in (".js", ".css", ".html", ".mjs"):
            continue
        if "node_modules" in pfad.parts or "dist" in pfad.parts:
            continue
        text = pfad.read_text(encoding="utf-8", errors="ignore")
        for muster in (r"toLowerCase", r"text-transform\s*:\s*lowercase"):
            if re.search(muster, text):
                treffer.append((pfad.name, muster))
    assert not treffer, treffer
