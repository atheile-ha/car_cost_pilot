"""AP5 Teil C: Import mit Vorschau (Pflicht 7, H3, H5) und Demodatensatz."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

import pytest
from aiohttp.web_request import BaseRequest

from custom_components.car_cost_pilot.kern.daten import protokoll, zugriff

from .hilfen_ap05 import (
    DEMODATEN,
    IMPORT_URL,
    TABELLEN,
    aktion,
    datei,
    fahrzeugzeile,
    fehlertext,
    hochladen,
    kennung,
    neu_je_tabelle,
    vorschau,
    zaehler,
)
from .hilfen_ha import db_pfad, gesamter_logtext, kontext
from .hilfen_ws import (
    BESITZ,
    KATEGORIEN_VOLL,
    PROFILE,
    TEXTE,
    Umgebung,
    anlegen,
    benutzer_anlegen,
    posten,
    regel,
    restwert,
    tankung,
    token_fuer,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

MIB = 1024 * 1024
GRENZE = 20 * MIB
UNGUELTIG = "Vorschau ungültig oder abgelaufen."
WERT = "WERT-AUFF-6262"


@pytest.fixture
async def leer(hass, hass_ws_client, hass_client):
    """Eingerichtete Integration ohne Daten und der Client des Admins."""
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    await umgebung.client("admin")
    yield umgebung, await hass_client(umgebung.token["admin"])
    await umgebung.schliessen()


def _beispiel() -> dict:
    fz = fahrzeugzeile(1)
    return datei(
        {
            "fahrzeug": [fz],
            "besitz": [{"id": kennung(2), "fahrzeug_id": fz["id"]} | BESITZ],
            "tankung": [{"id": kennung(3)} | tankung(fz["id"], "2025-02-10", 10500)],
        }
    )


async def _abgelehnt(umgebung, client, inhalt) -> dict | None:
    """Die Datei kann nicht eingespielt werden und ändert nichts."""
    vorher = await umgebung.dump()
    status, koerper = await hochladen(client, inhalt)
    if status == 200:
        assert koerper["pruefbericht"]["gueltig"] is False, koerper
        fehler = await umgebung.erwarte(
            "ungueltige_daten", "import_ausfuehren", import_id=koerper["import_id"]
        )
        assert fehler["message"] == UNGUELTIG
    else:
        assert status in (400, 422), (status, koerper)
    assert await umgebung.dump() == vorher
    return koerper


# ------------------------------------------------------------------------ Zugang
@pytest.mark.parametrize("profil", [p for p in PROFILE if p != "admin"])
async def test_nur_admins(umgebung, hass_client, profil):
    client = await hass_client(umgebung.token[profil])
    vorher = await umgebung.dump()
    status, _ = await hochladen(client, _beispiel())
    assert status == 403
    assert await umgebung.dump() == vorher


async def test_ohne_anmeldung(umgebung, hass_client_no_auth):
    client = await hass_client_no_auth()
    status, _ = await hochladen(client, _beispiel())
    assert status == 401


async def test_nicht_geladener_eintrag(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    await umgebung.hass.config_entries.async_unload(umgebung.eintrag.entry_id)
    antwort = await client.post(IMPORT_URL, data=b"{}")
    text = await antwort.text()
    assert antwort.status >= 400
    assert "nicht_bereit" in text or "nicht geladen" in text


# ----------------------------------------------------------------------- Vorschau
async def test_vorschau_aendert_nichts_und_schreibt_keine_datei(leer):
    umgebung, client = leer
    ordner = Path(umgebung.hass.config.config_dir)

    def dateien() -> set[str]:
        return {
            str(p.relative_to(ordner))
            for p in ordner.rglob("*")
            if p.is_file() and p.parent != db_pfad(umgebung.hass).parent
        }

    vorher = await umgebung.dump()
    andere = await umgebung.hass.async_add_executor_job(dateien)
    datenbankordner = await umgebung.hass.async_add_executor_job(
        lambda: sorted(p.name for p in db_pfad(umgebung.hass).parent.iterdir())
    )
    ergebnis = await vorschau(client, _beispiel())
    bericht = ergebnis["pruefbericht"]
    assert set(bericht) == {"gueltig", "synthetisch", "tabellen", "meldungen"}
    assert bericht["gueltig"] is True
    assert bericht["synthetisch"] is True
    assert bericht["meldungen"] == []
    for name in ("fahrzeug", "besitz", "tankung"):
        assert zaehler(bericht, name) == {
            "neu": 1,
            "unveraendert": 0,
            "konflikt": 0,
            "fehler": 0,
        }
    gueltig_bis = datetime.fromisoformat(ergebnis["gueltig_bis"])
    assert timedelta(minutes=14) < gueltig_bis - datetime.now(UTC)
    assert gueltig_bis - datetime.now(UTC) <= timedelta(minutes=15)
    assert await umgebung.dump() == vorher
    assert await umgebung.hass.async_add_executor_job(dateien) == andere
    assert datenbankordner == await umgebung.hass.async_add_executor_job(
        lambda: sorted(p.name for p in db_pfad(umgebung.hass).parent.iterdir())
    )


async def test_synthetisch_aus_der_datei(leer):
    _, client = leer
    inhalt = _beispiel() | {"synthetisch": False}
    ergebnis = await vorschau(client, inhalt)
    assert ergebnis["pruefbericht"]["synthetisch"] is False


# --------------------------------------------------------------------- Ausführen
async def test_ausfuehren_setzt_metaspalten_und_protokoll(leer):
    umgebung, client = leer
    admin = umgebung.benutzer["admin"].id
    anzahl = len(await umgebung.db(protokoll.lesen))
    ergebnis = await vorschau(client, _beispiel())
    zahlen = await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    assert neu_je_tabelle(zahlen) == dict.fromkeys(TABELLEN, 0) | {
        "fahrzeug": 1,
        "besitz": 1,
        "tankung": 1,
    }
    for tabelle, nummer in (("fahrzeug", 1), ("besitz", 2), ("tankung", 3)):
        datensatz = await umgebung.lesen(tabelle, kennung(nummer))
        assert datensatz["erstellt_von"] == admin
        assert datensatz["quelle"] == "import"
    neue = (await umgebung.db(protokoll.lesen))[anzahl:]
    assert [(e["aktion"], e["benutzer"]) for e in neue] == [("import", admin)] * 3


async def test_wiederholung_ist_unveraendert(leer):
    umgebung, client = leer
    erste = await vorschau(client, _beispiel())
    await umgebung.ok("import_ausfuehren", import_id=erste["import_id"])
    vorher = await umgebung.dump()
    zweite = await vorschau(client, _beispiel())
    bericht = zweite["pruefbericht"]
    assert bericht["gueltig"] is True
    for name in ("fahrzeug", "besitz", "tankung"):
        assert zaehler(bericht, name) == {
            "neu": 0,
            "unveraendert": 1,
            "konflikt": 0,
            "fehler": 0,
        }
    zahlen = await umgebung.ok("import_ausfuehren", import_id=zweite["import_id"])
    assert set(neu_je_tabelle(zahlen).values()) == {0}
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("im_papierkorb", [False, True], ids=["anders", "papierkorb"])
async def test_konflikt_blockiert_und_ueberschreibt_nie(leer, im_papierkorb):
    umgebung, client = leer
    erste = await vorschau(client, _beispiel())
    await umgebung.ok("import_ausfuehren", import_id=erste["import_id"])
    inhalt = _beispiel()
    if im_papierkorb:
        await umgebung.ok("tankung_loeschen", eintrag_id=kennung(3))
    else:
        inhalt["tabellen"]["tankung"][0]["km"] = 99999
    inhalt["tabellen"]["fahrzeug"].append(fahrzeugzeile(9, name="Neu"))
    koerper = await _abgelehnt(umgebung, client, inhalt)
    bericht = koerper["pruefbericht"]
    assert zaehler(bericht, "tankung")["konflikt"] == 1
    assert zaehler(bericht, "fahrzeug")["neu"] == 1
    assert any(m["tabelle"] == "tankung" for m in bericht["meldungen"])


async def test_neue_kennung_in_der_datei_wird_uebernommen(leer):
    umgebung, client = leer
    inhalt = datei({"fahrzeug": [fahrzeugzeile(77)]})
    ergebnis = await vorschau(client, inhalt)
    await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    assert (await umgebung.lesen("fahrzeug", kennung(77)))["name"] == "Testwagen Gamma"


async def test_ausfuehren_ist_atomar_bei_spaetem_konflikt(leer):
    """Zwischen Vorschau und Ausführen entsteht ein Konflikt in der letzten Zeile."""
    umgebung, client = leer
    inhalt = _beispiel()
    ergebnis = await vorschau(client, inhalt)
    assert ergebnis["pruefbericht"]["gueltig"] is True
    await umgebung.db(
        anlegen,
        "fahrzeug",
        fahrzeugzeile(1, id=kennung(50), name="Anderer"),
        None,
    )
    await umgebung.db(
        anlegen,
        "tankung",
        {"id": kennung(3)} | tankung(kennung(50), "2025-02-10", 1),
        None,
    )
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("import_ausfuehren", import_id=ergebnis["import_id"])
    assert fehler["code"] == "ungueltige_daten"
    assert await umgebung.dump() == vorher


async def test_ausfuehren_ist_atomar_bei_internem_fehler(leer, monkeypatch):
    umgebung, client = leer
    ergebnis = await vorschau(client, _beispiel())
    vorher = await umgebung.dump()
    original = protokoll.eintragen
    aufrufe = []

    def bei_der_letzten_zeile(*args, **kwargs):
        aufrufe.append(1)
        if len(aufrufe) == 3:
            raise RuntimeError("Abbruch")
        return original(*args, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(protokoll, "eintragen", bei_der_letzten_zeile)
        await umgebung.erwarte(
            "unknown_error", "import_ausfuehren", import_id=ergebnis["import_id"]
        )
    assert len(aufrufe) == 3
    assert await umgebung.dump() == vorher


# ------------------------------------------------------- Bindung und Gültigkeit
async def test_vorschau_an_den_hochladenden_benutzer_gebunden(leer, hass_ws_client):
    umgebung, client = leer
    hass = umgebung.hass
    zweiter = await benutzer_anlegen(hass, "Test zweiter Admin", admin=True)
    ws = await hass_ws_client(hass, await token_fuer(hass, zweiter))
    ergebnis = await vorschau(client, _beispiel())
    vorher = await umgebung.dump()
    await ws.send_json_auto_id(
        {
            "type": "car_cost_pilot/import_ausfuehren",
            "import_id": ergebnis["import_id"],
        }
    )
    antwort = await ws.receive_json()
    assert antwort["error"] == {"code": "ungueltige_daten", "message": UNGUELTIG}
    assert await umgebung.dump() == vorher


async def test_neue_vorschau_ersetzt_die_alte(leer):
    umgebung, client = leer
    erste = await vorschau(client, _beispiel())
    zweite = await vorschau(client, datei({"fahrzeug": [fahrzeugzeile(8)]}))
    assert erste["import_id"] != zweite["import_id"]
    fehler = await umgebung.erwarte(
        "ungueltige_daten", "import_ausfuehren", import_id=erste["import_id"]
    )
    assert fehler["message"] == UNGUELTIG
    await umgebung.ok("import_ausfuehren", import_id=zweite["import_id"])


@pytest.mark.parametrize("weg", ["aktion", "befehl"])
@pytest.mark.parametrize(
    ("minuten", "sekunden", "gueltig"), [(14, 50, True), (15, 5, False)]
)
async def test_vorschau_15_minuten_gueltig(
    leer, freezer, hass_ws_client, weg, minuten, sekunden, gueltig
):
    umgebung, client = leer
    ergebnis = await vorschau(client, _beispiel())
    freezer.tick(timedelta(minutes=minuten, seconds=sekunden))
    daten = {"import_id": ergebnis["import_id"]}
    # Neue Verbindung nach dem Zeitsprung: die vorher geöffnete überstünde ihn nicht.
    ws = await hass_ws_client(umgebung.hass, umgebung.token["admin"])
    if weg == "aktion":
        antwort = None
        try:
            await aktion(umgebung, "import_ausfuehren", daten)
        except Exception as fehler:
            antwort = fehlertext(fehler)
    else:
        await ws.send_json_auto_id({"type": "car_cost_pilot/import_ausfuehren"} | daten)
        antwort = await ws.receive_json()
        antwort = None if antwort["success"] else antwort["error"]["message"]
    if gueltig:
        assert antwort is None
        assert (await umgebung.lesen("fahrzeug", kennung(1)))["quelle"] == "import"
    else:
        assert antwort == UNGUELTIG
        assert await umgebung.db(zugriff.auflisten, "fahrzeug") == []


# ------------------------------------------------------------------------- Aktion
@pytest.mark.parametrize("mit_antwort", [True, False])
async def test_aktion_import_ausfuehren(leer, mit_antwort):
    umgebung, client = leer
    ergebnis = await vorschau(client, _beispiel())
    antwort = await aktion(
        umgebung,
        "import_ausfuehren",
        {"import_id": ergebnis["import_id"]},
        return_response=mit_antwort,
    )
    if mit_antwort:
        assert neu_je_tabelle(antwort)["fahrzeug"] == 1
    else:
        assert antwort is None
    assert (await umgebung.lesen("fahrzeug", kennung(1)))["quelle"] == "import"


# ----------------------------------------------------------------------- Prüfungen
@pytest.mark.parametrize(
    "inhalt",
    [
        b"",
        b"kein json",
        b"[1, 2]",
        b'{"format": "car_cost_pilot"',
        b"\xff\xfe\x00",
        b"[" * 100_000,
    ],
    ids=["leer", "text", "liste", "abgeschnitten", "kein_utf8", "tief_verschachtelt"],
)
async def test_keine_lesbare_datei(leer, inhalt):
    umgebung, client = leer
    await _abgelehnt(umgebung, client, inhalt)


KOPF_FALSCH = {
    "format": {"format": "anderes"},
    "version": {"version": 2},
    "version_als_text": {"version": "1"},
    "schema_version_aelter": {"schema_version": 1},
    "schema_version_neuer": {"schema_version": 6},
    "schema_version_drei": {"schema_version": 3},
    "tabellen_als_liste": {"tabellen": []},
}


@pytest.mark.parametrize("fall", KOPF_FALSCH)
async def test_kopf_der_datei(leer, fall):
    umgebung, client = leer
    await _abgelehnt(umgebung, client, _beispiel() | KOPF_FALSCH[fall])


@pytest.mark.parametrize("stand", [4, 5])
async def test_p3_import_nimmt_schema_4_und_5(leer, stand):
    """Fehlende neue Spalten älterer Dateien bleiben leer."""
    umgebung, client = leer
    ergebnis = await vorschau(client, _beispiel() | {"schema_version": stand})
    zahlen = await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    assert neu_je_tabelle(zahlen)["fahrzeug"] == 1
    assert (await umgebung.lesen("fahrzeug", kennung(1)))["id"] == kennung(1)


@pytest.mark.parametrize("schluessel", ["format", "version", "schema_version"])
async def test_fehlende_angabe_im_kopf(leer, schluessel):
    umgebung, client = leer
    inhalt = _beispiel()
    del inhalt[schluessel]
    await _abgelehnt(umgebung, client, inhalt)


@pytest.mark.parametrize("tabelle", ["protokoll", "fremd", "sqlite_master"])
async def test_unbekannte_tabelle(leer, tabelle):
    umgebung, client = leer
    inhalt = _beispiel()
    inhalt["tabellen"][tabelle] = [{"id": kennung(4)}]
    await _abgelehnt(umgebung, client, inhalt)


def _zeilen_falsch() -> dict[str, tuple[str, list[dict], str | None]]:
    """Fall -> (Tabelle, zusätzliche Zeilen zum Beispiel, erwartete Spalte)."""
    fz, neu = kennung(1), kennung(40)
    return {
        "unbekannte_spalte": ("fahrzeug", [fahrzeugzeile(40, farbe="x")], None),
        "metaspalte": (
            "fahrzeug",
            [fahrzeugzeile(40, erstellt_von="ab" * 16)],
            None,
        ),
        "papierkorbspalte": (
            "fahrzeug",
            [fahrzeugzeile(40, geloescht_am="2025-01-01T00:00:00+00:00")],
            None,
        ),
        "ohne_id": ("tankung", [tankung(fz, "2025-03-10", 11000)], None),
        "id_format": (
            "tankung",
            [{"id": "1"} | tankung(fz, "2025-03-10", 11000)],
            None,
        ),
        "fahrzeug_fehlt": (
            "tankung",
            [{"id": neu} | tankung(kennung(99), "2025-03-10", 11000)],
            None,
        ),
        "staffel_fehlt": (
            "besitz",
            [
                {"id": neu, "fahrzeug_id": kennung(41), "km_modell": "staffel"}
                | BESITZ
                | {"staffel_id": kennung(99)}
            ],
            None,
        ),
        "positionen": (
            "kostenposten",
            [
                {"id": neu}
                | posten(
                    fz,
                    "2025-03-01",
                    positionen=[{"bezeichnung": WERT, "betrag_cent": 1}],
                )
            ],
            "positionen",
        ),
        "zweiter_besitz": (
            "besitz",
            [{"id": neu, "fahrzeug_id": fz} | BESITZ | {"beginn": "2026-01-01"}],
            "fahrzeug_id",
        ),
        "menge_null": (
            "tankung",
            [{"id": neu} | tankung(fz, "2025-03-10", 11000, menge_ml=0)],
            None,
        ),
        "datentyp": (
            "tankung",
            [{"id": neu} | tankung(fz, "2025-03-10", WERT)],
            None,
        ),
        "zeile_keine_abbildung": ("tankung", [WERT], None),
    }


@pytest.mark.parametrize("fall", _zeilen_falsch())
async def test_pruefungen_wie_beim_anlegen(leer, fall):
    umgebung, client = leer
    tabelle, zeilen, spalte = _zeilen_falsch()[fall]
    inhalt = _beispiel()
    if fall == "staffel_fehlt":
        inhalt["tabellen"]["fahrzeug"].append(fahrzeugzeile(41))
    inhalt["tabellen"][tabelle] += zeilen
    koerper = await _abgelehnt(umgebung, client, inhalt)
    bericht = koerper["pruefbericht"]
    assert bericht["meldungen"]
    assert WERT not in json.dumps(bericht)
    for meldung in bericht["meldungen"]:
        assert {"tabelle", "text"} <= set(meldung)
        assert set(meldung) <= {"tabelle", "zeile", "id", "spalte", "text"}
    if spalte:
        assert any(m.get("spalte") == spalte for m in bericht["meldungen"])


async def test_restwert_nur_mit_kauf(leer):
    umgebung, client = leer
    inhalt = datei(
        {
            "fahrzeug": [fahrzeugzeile(1)],
            "restwert": [{"id": kennung(4)} | restwert(kennung(1))],
        }
    )
    await _abgelehnt(umgebung, client, inhalt)


async def test_hoechstens_100_meldungen(leer):
    umgebung, client = leer
    inhalt = datei(
        {
            "tankung": [
                {"id": kennung(n)} | tankung(kennung(9999), "2025-03-10", n)
                for n in range(150)
            ]
        }
    )
    koerper = await _abgelehnt(umgebung, client, inhalt)
    bericht = koerper["pruefbericht"]
    assert len(bericht["meldungen"]) == 100
    assert zaehler(bericht, "tankung")["fehler"] == 150


async def test_hoechstens_200000_zeilen(leer):
    """Gleiche Zeilen wären für sich „unverändert“; nur die Grenze weist sie ab."""
    umgebung, client = leer
    inhalt = datei(
        {
            "einstellung": [{"schluessel": "papierkorb_tage", "wert": 30}] * 100_001,
            "berechtigung": [
                {"benutzer_id": "ab" * 16, "erfassen": True, "finanzdetails": False}
            ]
            * 100_000,
        }
    )
    assert len(json.dumps(inhalt).encode()) < GRENZE
    await _abgelehnt(umgebung, client, inhalt)


async def test_genau_200000_zeilen_werden_angenommen(leer):
    _, client = leer
    inhalt = datei(
        {
            "einstellung": [{"schluessel": "papierkorb_tage", "wert": 30}] * 100_000,
            "berechtigung": [
                {"benutzer_id": "ab" * 16, "erfassen": True, "finanzdetails": False}
            ]
            * 100_000,
        }
    )
    bericht = (await vorschau(client, inhalt))["pruefbericht"]
    assert bericht["gueltig"] is True, bericht["meldungen"]


async def test_keine_werte_im_log(leer, caplog):
    umgebung, client = leer
    caplog.set_level(logging.DEBUG, logger="custom_components.car_cost_pilot")
    inhalt = datei({"fahrzeug": [fahrzeugzeile(1, name=WERT, antrieb=WERT)]})
    await _abgelehnt(umgebung, client, inhalt)
    assert WERT not in gesamter_logtext(caplog)


# ------------------------------------------------------------------------- Grenzen
def _genau(bytes_: int) -> bytes:
    """Gültige Datei mit Leerzeichen auf die verlangte Größe aufgefüllt."""
    inhalt = json.dumps(_beispiel()).encode()
    return inhalt + b" " * (bytes_ - len(inhalt))


async def test_genau_20_mib_werden_angenommen(leer):
    _, client = leer
    ergebnis = await vorschau(client, _genau(GRENZE))
    assert ergebnis["pruefbericht"]["gueltig"] is True


async def test_ueber_20_mib(leer):
    umgebung, client = leer
    vorher = await umgebung.dump()
    status, _ = await hochladen(client, _genau(GRENZE + 1))
    assert status == 413
    assert await umgebung.dump() == vorher


async def test_grenze_beim_lesen_ohne_laengenangabe(leer, monkeypatch):
    """Der Körper wird stückweise gelesen, nie vollständig."""
    _, client = leer

    verboten = mock.AsyncMock(side_effect=AssertionError("vollständig gelesen"))
    for name in ("read", "text", "json", "post"):
        monkeypatch.setattr(BaseRequest, name, verboten)

    async def stuecke():
        for _ in range(21):
            yield b" " * MIB

    antwort = await client.post(IMPORT_URL, data=stuecke())
    assert antwort.status == 413


# ---------------------------------------------------------------- Demodatensatz
async def test_demodatensatz_fehlerfrei_und_wiederholbar(leer):
    umgebung, client = leer
    roh_inhalt = await umgebung.hass.async_add_executor_job(DEMODATEN.read_bytes)
    erwartet = {
        name: len(zeilen) for name, zeilen in json.loads(roh_inhalt)["tabellen"].items()
    }
    erste = await vorschau(client, roh_inhalt)
    bericht = erste["pruefbericht"]
    assert bericht["gueltig"] is True, bericht["meldungen"]
    assert bericht["synthetisch"] is True
    zahlen = await umgebung.ok("import_ausfuehren", import_id=erste["import_id"])
    assert neu_je_tabelle(zahlen) == erwartet

    fahrzeuge = (await umgebung.ok("fahrzeuge"))["eintraege"]
    assert len(fahrzeuge) == 6
    for fahrzeug in fahrzeuge:
        kennzahlen = await umgebung.ok("kennzahlen", fahrzeug_id=fahrzeug["id"])
        codes = {h["code"] for h in kennzahlen["hinweise"]}
        assert not codes & {"km_nicht_monoton", "segment_km_ungueltig"}
        await umgebung.ok("tankungsliste", fahrzeug_id=fahrzeug["id"])
    for fahrzeug in (
        f for f in fahrzeuge if f["name"] in ("Musterkombi", "Stadtflitzer")
    ):
        kennzahlen = await umgebung.ok("kennzahlen", fahrzeug_id=fahrzeug["id"])
        assert kennzahlen["kosten"]["gesamt_cent"] > 0
        assert kennzahlen["verbrauch"]["real_l_100km"]
    await umgebung.ok("vergleich")

    zweite = await vorschau(client, roh_inhalt)
    bericht = zweite["pruefbericht"]
    assert bericht["gueltig"] is True
    for name in TABELLEN:
        werte = zaehler(bericht, name)
        assert (werte["neu"], werte["unveraendert"]) == (0, erwartet[name])


# -------------------------------------------------------------------------- Rundlauf
def _alle_tabellen(v, ids: dict) -> None:
    """Jede Tabelle des Formats mit Daten, auch Staffel, Ladung und Ablesung."""
    admin = ids["admin"]
    stufen = [
        {"ab_km": 10000, "aufschlag_cent": 1000},
        {
            "ab_km": 20000,
            "aufschlag_cent": 3000,
            "schritt_ueber_km": 19999,
            "schritt_cent": 500,
            "schritt_km": 1000,
        },
    ]
    staffel = anlegen(
        v,
        "staffel",
        {"name": "Staffel ü", "gueltig_ab": "2025-01-01", "stufen": stufen},
        admin,
    )
    elektro = anlegen(
        v,
        "fahrzeug",
        {
            "name": "Testwagen Strom",
            "hersteller": "Beispielwerke",
            "modell": "E 1",
            "antrieb": "elektro",
            "kraftstoffart": "strom",
            "akku_netto_wh": 50_000,
        },
        admin,
    )
    anlegen(
        v,
        "besitz",
        {
            "fahrzeug_id": elektro,
            "art": "leasing_miete",
            "bezugsweg": "freier_markt",
            "beginn": "2025-01-01",
            "km_beginn": 0,
            "rate_cent": 30_000,
            "km_modell": "staffel",
            "staffel_id": staffel,
        },
        admin,
    )
    anlegen(
        v,
        "ladung",
        {
            "fahrzeug_id": elektro,
            "herkunft": "manuell",
            "start": "2025-03-01T18:00:00+01:00",
            "km": 500,
            "wh_gemessen": 30_125,
            "betrag_cent": 900,
            "soc_vor": 20.5,
            "tags": ["x"],
        },
        admin,
    )
    anlegen(
        v,
        "bordcomputer",
        {
            "fahrzeug_id": elektro,
            "art": "ablesung",
            "datum": "2025-03-02",
            "km": 510,
            "verbrauch": "17.3",
            "einheit": "kwh_100km",
        },
        admin,
    )
    zugriff.einstellung_setzen(v, "auswahl_tags", ["urlaub"], kontext(benutzer=admin))
    zugriff.einstellung_setzen(v, "papierkorb_tage", 45, kontext(benutzer=admin))


async def _export(umgebung, client) -> dict:
    url = (await umgebung.ok("export_vorbereiten"))["url"]
    antwort = await client.get(url)
    assert antwort.status == 200
    return json.loads(await antwort.read())


async def _neue_datenbank(umgebung) -> None:
    hass = umgebung.hass
    await hass.config_entries.async_unload(umgebung.eintrag.entry_id)

    def loeschen() -> None:
        for datei_ in db_pfad(hass).parent.glob("car_cost_pilot.db*"):
            datei_.unlink()

    await hass.async_add_executor_job(loeschen)
    await hass.config_entries.async_setup(umgebung.eintrag.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_rundlauf_in_leere_datenbank(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    await umgebung.db(_alle_tabellen, {"admin": umgebung.benutzer["admin"].id})
    await umgebung.papierkorb_posten()
    original = await _export(umgebung, client)
    assert all(original["tabellen"][name] for name in TABELLEN)

    await _neue_datenbank(umgebung)
    assert (await umgebung.ok("fahrzeuge")) == {"eintraege": []}
    ergebnis = await vorschau(client, original)
    bericht = ergebnis["pruefbericht"]
    assert bericht["gueltig"] is True, bericht["meldungen"]
    await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    assert (await _export(umgebung, client))["tabellen"] == original["tabellen"]


async def test_export_mit_regel_im_papierkorb_bleibt_einspielbar(umgebung, hass_client):
    """D4 lässt Posten zurück, deren Regel im Papierkorb liegt (H4: ohne Papierkorb)."""
    client = await hass_client(umgebung.token["admin"])
    await umgebung.db(
        anlegen,
        "kostenposten",
        posten(
            umgebung.ids["a"],
            "2025-03-28",
            regel_id=umgebung.ids["regel_a"],
            regel_faellig_am="2025-03-28",
        ),
        None,
        "regel",
    )
    await umgebung.ok("regel_loeschen", eintrag_id=umgebung.ids["regel_a"])
    original = await _export(umgebung, client)
    await _neue_datenbank(umgebung)
    ergebnis = await vorschau(client, original)
    bericht = ergebnis["pruefbericht"]
    assert bericht["gueltig"] is True, bericht["meldungen"]
    await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    posten_neu = (await _export(umgebung, client))["tabellen"]["kostenposten"]
    assert len(posten_neu) == len(original["tabellen"]["kostenposten"])


async def test_neue_regel_im_import_bucht_nicht_beim_einspielen(leer):
    """Der Import schreibt genau die Datei; Regeln bucht erst die tägliche Aufgabe."""
    umgebung, client = leer
    inhalt = datei(
        {
            "fahrzeug": [fahrzeugzeile(1)],
            "regel": [
                {"id": kennung(5)} | regel(kennung(1), ende=None, erzeugt_bis=None)
            ],
        }
    )
    ergebnis = await vorschau(client, inhalt)
    await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    assert await umgebung.db(zugriff.auflisten, "kostenposten") == []


async def test_import_verwirft_den_zwischenspeicher(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    a = umgebung.ids["a"]
    vorher = await umgebung.ok("kennzahlen", fahrzeug_id=a)
    inhalt = datei({"kostenposten": [{"id": kennung(6)} | posten(a, "2025-03-03")]})
    ergebnis = await vorschau(client, inhalt)
    await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    nachher = await umgebung.ok("kennzahlen", fahrzeug_id=a)
    assert nachher["kosten"]["gesamt_cent"] - vorher["kosten"]["gesamt_cent"] == 25_000


# ------------------------------------------------- Sicherheitsprüfung AP5, Befund N1
# AP05 Teil C: „nur bekannte Tabellen und Spalten“, je Zeile dieselben Prüfungen wie
# beim Anlegen; Datenmodell §3: Inhalte von `einstellung`. Zum Sync-Stand
# (`last_sequence`, `api_generation`) regelt die Spezifikation den Import nicht;
# er wird hier bewusst weder verlangt noch ausgeschlossen.
EINSTELLUNG_ABGELEHNT = {
    "unbekannter_schluessel": {"schluessel": WERT, "wert": 1},
    "unbekannter_kleinschluessel": {"schluessel": "fremd", "wert": 1},
    "ueberlanger_schluessel": {"schluessel": "x" * 10_000, "wert": 1},
    "grossschreibung": {"schluessel": "Papierkorb_Tage", "wert": 30},
    "sperre": {"schluessel": "migration_angehalten", "wert": True},
    "ohne_schluessel": {"wert": 30},
    "schluessel_kein_text": {"schluessel": 7, "wert": 30},
    "zusaetzliche_spalte": {"schluessel": "papierkorb_tage", "wert": 30, "farbe": "x"},
    "papierkorb_tage_text": {"schluessel": "papierkorb_tage", "wert": "dreißig"},
    "protokoll_monate_negativ": {"schluessel": "protokoll_monate", "wert": -1},
    "tags_doppelt": {"schluessel": "auswahl_tags", "wert": ["a", "a"]},
    "tags_leerer_text": {"schluessel": "auswahl_tags", "wert": [""]},
    "kraftstoffsorten_text": {"schluessel": "auswahl_kraftstoffsorten", "wert": "E10"},
    "kraftstoffsorten_altes_format": {
        "schluessel": "auswahl_kraftstoffsorten",
        "wert": ["Diesel"],
    },
    "kraftstoffsorten_unbekannter_typ": {
        "schluessel": "auswahl_kraftstoffsorten",
        "wert": {"wasserstoff": ["H2"]},
    },
    "unterarten_liste": {"schluessel": "auswahl_unterarten", "wert": ["a"]},
    "kategorien_dict": {"schluessel": "auswahl_kategorien", "wert": {"a": 1}},
    "kategorien_unvollstaendig": {
        "schluessel": "auswahl_kategorien",
        "wert": [{"schluessel": "wartung", "name": None, "aktiv": True}],
    },
}


@pytest.mark.parametrize("fall", EINSTELLUNG_ABGELEHNT)
async def test_n1_einstellung_unbekannt_oder_ungueltig(leer, fall):
    umgebung, client = leer
    inhalt = _beispiel()
    inhalt["tabellen"]["einstellung"] = [EINSTELLUNG_ABGELEHNT[fall]]
    koerper = await _abgelehnt(umgebung, client, inhalt)
    bericht = koerper["pruefbericht"]
    assert zaehler(bericht, "einstellung")["fehler"] == 1
    assert any(m["tabelle"] == "einstellung" for m in bericht["meldungen"])
    assert WERT not in json.dumps(bericht)


async def test_n1_unbekannter_schluessel_wird_nicht_geschrieben(leer):
    """Auch die übrigen, gültigen Zeilen der Datei bleiben ungeschrieben."""
    umgebung, client = leer
    inhalt = _beispiel()
    inhalt["tabellen"]["einstellung"] = [
        {"schluessel": "papierkorb_tage", "wert": 45},
        {"schluessel": "fremd", "wert": 1},
    ]
    await _abgelehnt(umgebung, client, inhalt)
    assert (await umgebung.ok("fahrzeuge")) == {"eintraege": []}
    assert (await umgebung.ok("einstellungen"))["papierkorb_tage"] != 45


@pytest.mark.parametrize(
    ("schluessel", "wert"),
    [
        ("auswahl_tags", ["urlaub", "arbeit"]),
        ("auswahl_kraftstoffsorten", {"diesel": ["Diesel"]}),
        ("auswahl_kategorien", KATEGORIEN_VOLL),
        ("auswahl_unterarten", {"wartung": ["inspektion"]}),
        ("papierkorb_tage", 45),
        ("protokoll_monate", 12),
    ],
)
async def test_n1_bekannte_schluessel_werden_angenommen(leer, schluessel, wert):
    umgebung, client = leer
    inhalt = datei({"einstellung": [{"schluessel": schluessel, "wert": wert}]})
    ergebnis = await vorschau(client, inhalt)
    assert ergebnis["pruefbericht"]["gueltig"] is True, ergebnis["pruefbericht"]
    zahlen = await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])
    assert neu_je_tabelle(zahlen)["einstellung"] == 1
    einstellungen = await umgebung.ok("einstellungen")
    if schluessel in einstellungen:
        assert einstellungen[schluessel] == wert


# ------------------------------------- Zusammenführen: Berechtigung und Einstellung
def _recht(umgebung, profil: str, **abweichung) -> dict:
    return {
        "benutzer_id": umgebung.benutzer[profil].id,
        "erfassen": True,
        "finanzdetails": False,
    } | abweichung


async def test_berechtigung_unveraendert_und_konflikt(leer):
    umgebung, client = leer
    gleich = datei({"berechtigung": [_recht(umgebung, "erfassen")]})
    bericht = (await vorschau(client, gleich))["pruefbericht"]
    assert bericht["gueltig"] is True
    assert zaehler(bericht, "berechtigung") == {
        "neu": 0,
        "unveraendert": 1,
        "konflikt": 0,
        "fehler": 0,
    }
    anders = datei({"berechtigung": [_recht(umgebung, "erfassen", finanzdetails=True)]})
    koerper = await _abgelehnt(umgebung, client, anders)
    assert zaehler(koerper["pruefbericht"], "berechtigung")["konflikt"] == 1


@pytest.mark.parametrize(
    "zeile",
    [
        {"benutzer_id": "ab" * 16, "erfassen": True},
        {"benutzer_id": "ab" * 16, "erfassen": True, "finanzdetails": True, "x": 1},
        {"benutzer_id": "AB" * 16, "erfassen": True, "finanzdetails": True},
        {"benutzer_id": "kurz", "erfassen": True, "finanzdetails": True},
    ],
    ids=["fehlende_spalte", "zusaetzliche_spalte", "grossbuchstaben", "zu_kurz"],
)
async def test_berechtigung_ungueltige_zeile(leer, zeile):
    umgebung, client = leer
    koerper = await _abgelehnt(umgebung, client, datei({"berechtigung": [zeile]}))
    bericht = koerper["pruefbericht"]
    assert zaehler(bericht, "berechtigung")["fehler"] == 1


async def test_einstellung_unveraendert_und_konflikt(leer):
    umgebung, client = leer
    await umgebung.ok("einstellungen_speichern", papierkorb_tage=45)
    gleich = datei({"einstellung": [{"schluessel": "papierkorb_tage", "wert": 45}]})
    bericht = (await vorschau(client, gleich))["pruefbericht"]
    assert bericht["gueltig"] is True
    assert zaehler(bericht, "einstellung")["unveraendert"] == 1
    anders = datei({"einstellung": [{"schluessel": "papierkorb_tage", "wert": 60}]})
    koerper = await _abgelehnt(umgebung, client, anders)
    assert zaehler(koerper["pruefbericht"], "einstellung")["konflikt"] == 1
    assert (await umgebung.ok("einstellungen"))["papierkorb_tage"] == 45


@pytest.mark.parametrize("konstante", [b"NaN", b"Infinity", b"-Infinity"])
async def test_keine_nicht_endlichen_zahlen(leer, konstante):
    """JSON kennt diese Werte nicht; die Datei wird als nicht lesbar abgewiesen."""
    umgebung, client = leer
    inhalt = json.dumps(_beispiel()).encode().replace(b"10500", konstante)
    assert konstante in inhalt
    await _abgelehnt(umgebung, client, inhalt)


# ------------------------------------------------- Aktion: Fehlerfälle (Pflicht 4, 9)
@pytest.mark.parametrize(
    "daten",
    [{}, {"import_id": 5}, {"import_id": "x", "weiter": WERT}],
    ids=["ohne_import_id", "kein_text", "unbekannter_schluessel"],
)
async def test_aktion_ungueltige_eingabe(leer, daten):
    umgebung, _ = leer
    vorher = await umgebung.dump()
    with pytest.raises(Exception) as fehler:
        await aktion(umgebung, "import_ausfuehren", daten)
    assert WERT not in fehlertext(fehler.value)
    assert await umgebung.dump() == vorher


async def test_aktion_konflikt_nach_der_vorschau(leer):
    umgebung, client = leer
    ergebnis = await vorschau(client, _beispiel())
    await umgebung.db(
        anlegen, "fahrzeug", fahrzeugzeile(1, id=kennung(50), name="Anderer"), None
    )
    await umgebung.db(
        anlegen,
        "tankung",
        {"id": kennung(3)} | tankung(kennung(50), "2025-02-10", 1),
        None,
    )
    vorher = await umgebung.dump()
    with pytest.raises(Exception) as fehler:
        await aktion(
            umgebung, "import_ausfuehren", {"import_id": ergebnis["import_id"]}
        )
    assert fehlertext(fehler.value)
    assert await umgebung.dump() == vorher


async def test_aktion_interner_fehler_ohne_interna(leer, monkeypatch, caplog):
    umgebung, client = leer
    ergebnis = await vorschau(client, _beispiel())
    vorher = await umgebung.dump()

    def abbruch(*args, **kwargs):
        raise RuntimeError(WERT)

    caplog.set_level(logging.DEBUG, logger="custom_components.car_cost_pilot")
    with monkeypatch.context() as m:
        m.setattr(protokoll, "eintragen", abbruch)
        with pytest.raises(Exception) as fehler:
            await aktion(
                umgebung, "import_ausfuehren", {"import_id": ergebnis["import_id"]}
            )
    assert fehlertext(fehler.value) == TEXTE["unknown_error"]
    assert WERT not in fehlertext(fehler.value)
    assert WERT not in gesamter_logtext(caplog)
    assert "RuntimeError" in gesamter_logtext(caplog)
    assert await umgebung.dump() == vorher
