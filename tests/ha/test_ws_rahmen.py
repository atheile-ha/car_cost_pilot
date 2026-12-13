"""AP5 Teil A: Registrierung, Reihenfolge, Rechte, Fehlercodes, Log (Pflicht 1, 2, 4)."""

from __future__ import annotations

import logging

import pytest
from homeassistant.setup import async_setup_component

from custom_components.car_cost_pilot.kern.daten import zugriff
from custom_components.car_cost_pilot.kern.daten.berechtigung import VORGAENGE
from custom_components.car_cost_pilot.kern.daten.fehler import DatenbankFehler

from .hilfen_ha import DOMAIN, gesamter_logtext, roh, zeilen_der_integration
from .hilfen_ws import (
    BEFEHLE,
    FEHLENDE_ID,
    PRAEFIX,
    PROFILE,
    TEXTE,
    Umgebung,
    Zaehler,
    darf,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

SENTINEL = "URSACHE-AUFF-7731 SELECT * FROM geheim /config/pfad-auff"


# ------------------------------------------------------------------ Registrierung
async def test_genau_die_befehle_des_mvp_sind_registriert(umgebung):
    registriert = {
        typ.removeprefix(PRAEFIX)
        for typ in umgebung.hass.data["websocket_api"]
        if typ.startswith(PRAEFIX)
    }
    assert registriert == set(BEFEHLE)


def test_jeder_befehl_hat_einen_bekannten_vorgang():
    assert set(BEFEHLE.values()) <= set(VORGAENGE)


async def test_befehle_ohne_eintrag_registriert_und_nicht_bereit(hass, hass_ws_client):
    """Registrierung in `async_setup`, nicht je Eintrag."""
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": PRAEFIX + "fahrzeuge"})
    antwort = await client.receive_json()
    assert antwort["error"] == {
        "code": "nicht_bereit",
        "message": TEXTE["nicht_bereit"],
    }


@pytest.mark.parametrize("befehl", list(BEFEHLE))
async def test_nicht_geladener_eintrag(umgebung, befehl):
    """Schritt 0 kommt vor der Rechteprüfung."""
    for profil in ("admin", "ohne"):
        await umgebung.client(profil)
    eingabe = await umgebung.eingabe(befehl, "admin") if befehl == "rechte" else {}
    await umgebung.hass.config_entries.async_unload(umgebung.eintrag.entry_id)
    for profil in ("admin", "ohne"):
        await umgebung.erwarte("nicht_bereit", befehl, profil, **eingabe)


# -------------------------------------------------------------------- Rechtematrix
@pytest.mark.parametrize("profil", list(PROFILE))
@pytest.mark.parametrize("befehl", list(BEFEHLE))
async def test_matrix(umgebung, befehl, profil):
    eingabe = await umgebung.eingabe(befehl, profil)
    if not darf(profil, befehl):
        await umgebung.erwarte("unauthorized", befehl, profil, **eingabe)
    elif befehl == "import_ausfuehren":
        await umgebung.erwarte("ungueltige_daten", befehl, profil, **eingabe)
    else:
        await umgebung.ok(befehl, profil, **eingabe)


FALSCHE_EINGABEN = (
    {"unbekannt_x": 1},
    {"werte": 5, "fahrzeug_id": 17, "eintrag_id": [], "tabelle": "protokoll"},
    {"werte": {"erstellt_von": "x"}, "import_id": None, "seite": -1},
)


@pytest.mark.parametrize("befehl", [b for b in BEFEHLE if b != "rechte"])
async def test_ohne_recht_immer_unauthorized(umgebung, befehl):
    """Die Eingabeprüfung läuft erst nach der Rechteprüfung."""
    for profil in PROFILE:
        if darf(profil, befehl):
            continue
        for eingabe in FALSCHE_EINGABEN:
            await umgebung.erwarte("unauthorized", befehl, profil, **eingabe)


@pytest.mark.parametrize("befehl", list(BEFEHLE))
async def test_ein_auftrag_im_datenbank_thread(umgebung, monkeypatch, befehl):
    eingabe = await umgebung.eingabe(befehl, "admin")
    await umgebung.client("admin")
    zaehler = Zaehler(monkeypatch)
    await umgebung.ws("admin", befehl, **eingabe)
    if befehl == "rechte":
        assert zaehler.anzahl <= 1
    else:
        assert zaehler.anzahl == 1


async def test_rechte_werden_je_anfrage_frisch_gelesen(umgebung):
    benutzer = umgebung.benutzer["ohne"].id
    await umgebung.erwarte("unauthorized", "fahrzeuge", "ohne")
    await umgebung.ok(
        "berechtigung_speichern",
        benutzer_id=benutzer,
        erfassen=True,
        finanzdetails=False,
    )
    await umgebung.ok("fahrzeuge", "ohne")
    await umgebung.ok("berechtigung_entfernen", benutzer_id=benutzer)
    await umgebung.erwarte("unauthorized", "fahrzeuge", "ohne")


@pytest.mark.parametrize(
    ("profil", "erwartet"),
    [
        ("admin", (True, True, True, True)),
        ("erfassen", (False, True, False, False)),
        ("finanz", (False, False, True, False)),
        ("beide", (False, True, True, False)),
        ("ohne", (False, False, False, False)),
    ],
)
async def test_eigene_rechte(umgebung, profil, erwartet):
    schluessel = ("verwalten", "erfassen", "finanzdetails", "admin")
    assert await umgebung.ok("rechte", profil) == dict(
        zip(schluessel, erwartet, strict=True)
    )


async def test_abgelehnter_zugriff_hoechstens_auf_debug(umgebung, caplog):
    caplog.set_level(logging.DEBUG, logger=f"custom_components.{DOMAIN}")
    await umgebung.client("ohne")
    caplog.clear()
    await umgebung.erwarte(
        "unauthorized", "tankung_loeschen", "ohne", eintrag_id=FEHLENDE_ID
    )
    for satz in zeilen_der_integration(caplog):
        assert satz.levelno <= logging.DEBUG
        assert umgebung.benutzer["ohne"].id not in satz.getMessage()
        assert FEHLENDE_ID not in satz.getMessage()


# -------------------------------------------------------------------- Fehlercodes
@pytest.mark.parametrize(
    ("befehl", "eingabe"),
    [
        ("fahrzeug_speichern", {"eintrag_id": FEHLENDE_ID, "werte": {"name": "x"}}),
        ("fahrzeug_loeschen", {"eintrag_id": FEHLENDE_ID}),
        ("besitz_loeschen", {"eintrag_id": FEHLENDE_ID}),
        ("restwert_loeschen", {"eintrag_id": FEHLENDE_ID}),
        ("regel_loeschen", {"eintrag_id": FEHLENDE_ID}),
        ("tankung_loeschen", {"eintrag_id": FEHLENDE_ID}),
        ("kostenposten_speichern", {"eintrag_id": FEHLENDE_ID, "werte": {"km": 1}}),
        ("kostenposten_loeschen", {"eintrag_id": FEHLENDE_ID}),
        ("posten_bestaetigen", {"eintrag_id": FEHLENDE_ID}),
        ("kennzahlen", {"fahrzeug_id": FEHLENDE_ID}),
        ("tankungsliste", {"fahrzeug_id": FEHLENDE_ID}),
        ("kalenderjahre", {"fahrzeug_id": FEHLENDE_ID}),
        ("vergleich", {"fahrzeug_ids": [FEHLENDE_ID]}),
        ("berechtigung_entfernen", {"benutzer_id": "ef" * 16}),
        (
            "papierkorb_wiederherstellen",
            {"tabelle": "tankung", "eintrag_id": FEHLENDE_ID},
        ),
        (
            "papierkorb_endgueltig_loeschen",
            {"tabelle": "tankung", "eintrag_id": FEHLENDE_ID, "bestaetigt": True},
        ),
    ],
)
async def test_nicht_gefunden(umgebung, befehl, eingabe):
    await umgebung.erwarte("not_found", befehl, **eingabe)


def _werfen(ausnahme: Exception):
    def funktion(*args, **kwargs):
        raise ausnahme

    return funktion


def _log_ohne_interna(umgebung: Umgebung, caplog, befehl: str, klasse: str) -> None:
    saetze = [s for s in caplog.records if s.levelno >= logging.INFO]
    texte = [s.getMessage() for s in saetze]
    assert any(klasse in t and befehl in t for t in texte), texte
    for satz in saetze:
        assert satz.exc_info is None
        assert "Traceback" not in satz.getMessage()
        assert SENTINEL not in satz.getMessage()
        assert "pfad-auff" not in satz.getMessage()
        for benutzer in umgebung.benutzer.values():
            assert benutzer.id not in satz.getMessage()
        for kennung in umgebung.ids.values():
            assert kennung not in satz.getMessage()
    assert "pfad-auff" not in gesamter_logtext(caplog)
    assert umgebung.hass.config.config_dir not in gesamter_logtext(caplog)


@pytest.mark.parametrize(
    "ausnahme",
    [
        RuntimeError(SENTINEL),
        DatenbankFehler(SENTINEL),
        ZeroDivisionError(SENTINEL),
        ValueError(SENTINEL),
    ],
    ids=lambda a: type(a).__name__,
)
async def test_interner_fehler_ohne_interna(umgebung, monkeypatch, caplog, ausnahme):
    await umgebung.client("admin")
    monkeypatch.setattr(zugriff, "auflisten", _werfen(ausnahme))
    caplog.clear()
    await umgebung.erwarte("unknown_error", "fahrzeuge")
    _log_ohne_interna(umgebung, caplog, "fahrzeuge", type(ausnahme).__name__)


async def test_fehler_der_datenbank_ohne_sql(umgebung, caplog):
    """Eine fehlende Tabelle erzeugt einen Fehler von SQLite mit ihrem Namen."""
    await umgebung.client("admin")
    await roh(umgebung.hass, "DROP TABLE tankung")
    caplog.clear()
    fehler = await umgebung.erwarte(
        "unknown_error", "tankungen", fahrzeug_id=umgebung.ids["a"]
    )
    assert "tankung" not in fehler["message"]
    text = gesamter_logtext(caplog)
    assert "no such table" not in text
    assert "SELECT " not in "\n".join(
        s.getMessage() for s in caplog.records if s.levelno >= logging.INFO
    )


async def test_dauerhaft_bedienbar_nach_internem_fehler(umgebung, monkeypatch):
    await umgebung.client("admin")
    with monkeypatch.context() as m:
        m.setattr(zugriff, "auflisten", _werfen(RuntimeError(SENTINEL)))
        await umgebung.erwarte("unknown_error", "fahrzeuge")
    await umgebung.ok("fahrzeuge")
