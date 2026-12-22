"""AP7b-K (Pflichtprüfungen 2 und 3): Betrieb auf migriertem Bestand, Fehlerprotokoll.

Alle Werte sind erfunden.
"""

from __future__ import annotations

import logging
import sqlite3
from functools import partial

import pytest

from custom_components.car_cost_pilot.kern.daten import zugriff
from custom_components.car_cost_pilot.kern.daten.migrationen import SCHRITTE
from custom_components.car_cost_pilot.websocket import BEFEHLE as REGISTRIERUNG

from ..kern.daten.test_migration_ap07c import EINSTELLUNGEN_K1, SCHEMA_K1, SCHEMA_V3
from ..kern.daten.test_migration_ap07c_k2 import SCHEMA_V4
from ..kern.daten.test_migration_fuellstand import FAHRZEUG_A, altbestand_anlegen
from .hilfen_ha import db_pfad, gesamter_logtext, roh, zeilen_der_integration
from .hilfen_ws import Umgebung, umgebung_fixture  # noqa: F401

SCHREIBEND = (
    "_speichern",
    "_loeschen",
    "_umbenennen",
    "_bestaetigen",
    "_wiederherstellen",
    "_ausfuehren",
)
LESEND = sorted(n for n in REGISTRIERUNG if not n.endswith(SCHREIBEND))
EINGABE_GEHEIM = "EINGABE-AUFF-71"
LOGGER_NAME = "custom_components.car_cost_pilot"


def test_auswahl_der_lesenden_befehle():
    assert {
        "tankungen",
        "kennzahlen",
        "kalenderjahre",
        "verlauf",
        "vergleich",
        "auswahllisten",
    } <= set(LESEND)


@pytest.fixture(params=["ap07a", "k1", "v3", "v4"])
async def altbestand(request, hass, hass_ws_client):
    """Datenbank im Stand AP7a, AP7b-K1 (Version 2) und AP7c-Schritt 3 (Version 3)."""
    if request.param == "ap07a":
        anlegen = partial(altbestand_anlegen, db_pfad(hass))
    else:
        schema = {"k1": SCHEMA_K1, "v4": SCHEMA_V4}.get(request.param, SCHEMA_V3)
        anlegen = partial(
            altbestand_anlegen, db_pfad(hass), EINSTELLUNGEN_K1, schema=schema
        )
    await hass.async_add_executor_job(anlegen)
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    umgebung.ids = {"a": FAHRZEUG_A}
    yield umgebung
    await umgebung.schliessen()


@pytest.mark.parametrize("befehl", LESEND)
async def test_lesender_befehl_auf_migriertem_bestand(altbestand, befehl):
    assert await roh(altbestand.hass, "PRAGMA user_version") == [
        (SCHRITTE[-1].version,)
    ]
    eingabe = await altbestand.eingabe(befehl, "admin")
    if befehl == "vergleich":
        eingabe = {"fahrzeug_ids": [FAHRZEUG_A]}
    await altbestand.ok(befehl, **eingabe)


@pytest.mark.parametrize(
    "befehl",
    [
        "eigene_einstellung_speichern",
        "fahrzeugbild_speichern",
        "fahrzeugbild_loeschen",
    ],
)
async def test_schreibbefehl_ap07c_auf_migriertem_bestand(altbestand, befehl):
    eingabe = await altbestand.eingabe(befehl, "admin")
    await altbestand.ok(befehl, **eingabe)

    # Die Wirkung ist über den zugehörigen lesenden Befehl sichtbar.
    a = altbestand.ids["a"]
    if befehl == "eigene_einstellung_speichern":
        assert await altbestand.ok("eigene_einstellungen") == {"darstellung": "dunkel"}
    elif befehl == "fahrzeugbild_speichern":
        bild = await altbestand.ok("fahrzeugbild", fahrzeug_id=a)
        assert bild["gross"].endswith(eingabe["gross"])
    else:
        await altbestand.erwarte("not_found", "fahrzeugbild", fahrzeug_id=a)


# ------------------------------------------------------------ Fehlerprotokoll
def _werfen(ausnahme: Exception):
    def funktion(*args, **kwargs):
        raise ausnahme

    return funktion


async def _ausloesen(umgebung, monkeypatch, caplog, ausnahme) -> list:
    await umgebung.client("admin")
    monkeypatch.setattr(zugriff, "auflisten", _werfen(ausnahme))
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    caplog.clear()
    await umgebung.erwarte("unknown_error", "fahrzeuge")
    return zeilen_der_integration(caplog)


def _fehlerzeilen(saetze) -> list[str]:
    for satz in saetze:
        if satz.levelno >= logging.INFO:
            assert satz.exc_info is None
    return [s.getMessage() for s in saetze if s.levelno >= logging.ERROR]


def _einzelheiten_auf_debug(saetze, ausnahme) -> None:
    passend = [
        s
        for s in saetze
        if s.levelno == logging.DEBUG
        and s.getMessage() == "Befehl fahrzeuge: Einzelheiten"
    ]
    assert len(passend) == 1
    assert passend[0].exc_info[1] is ausnahme


@pytest.mark.parametrize(
    "ausnahme",
    [
        sqlite3.OperationalError("no such column: x"),
        sqlite3.DatabaseError("database disk image is malformed"),
    ],
    ids=lambda a: type(a).__name__,
)
async def test_fehler_von_sqlite_mit_meldung(umgebung, monkeypatch, caplog, ausnahme):
    saetze = await _ausloesen(umgebung, monkeypatch, caplog, ausnahme)
    erwartet = (
        f"Befehl fahrzeuge fehlgeschlagen ({type(ausnahme).__name__}: {ausnahme})"
    )
    assert _fehlerzeilen(saetze) == [erwartet]
    _einzelheiten_auf_debug(saetze, ausnahme)


async def test_verletzte_regel_ohne_fehlerzeile(umgebung, monkeypatch, caplog):
    ausnahme = sqlite3.IntegrityError("CHECK constraint failed: probe")
    await umgebung.client("admin")
    monkeypatch.setattr(zugriff, "auflisten", _werfen(ausnahme))
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    caplog.clear()
    fehler = await umgebung.erwarte("ungueltige_daten", "fahrzeuge")
    assert "probe" not in str(fehler)
    saetze = zeilen_der_integration(caplog)
    assert _fehlerzeilen(saetze) == []
    assert not [
        s for s in saetze if s.levelno >= logging.INFO and "probe" in s.getMessage()
    ]
    einzelheiten = [
        s for s in saetze if s.getMessage() == "Befehl fahrzeuge: Einzelheiten"
    ]
    assert [s.levelno for s in einzelheiten] == [logging.DEBUG]
    assert einzelheiten[0].exc_info is not None


async def test_meldung_von_sqlite_auf_200_zeichen_gekuerzt(
    umgebung, monkeypatch, caplog
):
    ausnahme = sqlite3.OperationalError("a" * 200 + "b" * 100)
    saetze = await _ausloesen(umgebung, monkeypatch, caplog, ausnahme)
    assert _fehlerzeilen(saetze) == [
        f"Befehl fahrzeuge fehlgeschlagen (OperationalError: {'a' * 200})"
    ]


async def test_andere_ausnahme_nur_mit_typ(umgebung, monkeypatch, caplog):
    ausnahme = RuntimeError(EINGABE_GEHEIM)
    saetze = await _ausloesen(umgebung, monkeypatch, caplog, ausnahme)
    assert _fehlerzeilen(saetze) == ["Befehl fahrzeuge fehlgeschlagen (RuntimeError)"]
    _einzelheiten_auf_debug(saetze, ausnahme)


async def test_fehlende_tabelle_ohne_pfad_und_eingaben(umgebung, caplog):
    """Echter Fehler von SQLite: Ursache im Log, Antwort ohne Ursache."""
    await umgebung.client("admin")
    await roh(umgebung.hass, "DROP TABLE tankung")
    werte = {
        "fahrzeug_id": umgebung.ids["a"],
        "zeitpunkt": "2025-07-01T12:00:00+02:00",
        "km": 12_500,
        "menge_ml": 40_000,
        "betrag_cent": 7_000,
        "kommentar": EINGABE_GEHEIM,
    }
    caplog.clear()
    fehler = await umgebung.erwarte("unknown_error", "tankung_speichern", werte=werte)
    assert "tankung" not in fehler["message"]
    meldungen = [
        s.getMessage()
        for s in zeilen_der_integration(caplog)
        if s.levelno >= logging.INFO
    ]
    assert any("tankung_speichern" in m and "no such table" in m for m in meldungen)
    text = "\n".join(meldungen)
    for verboten in (
        EINGABE_GEHEIM,
        umgebung.ids["a"],
        umgebung.benutzer["admin"].id,
        "SELECT ",
    ):
        assert verboten not in text
    assert umgebung.hass.config.config_dir not in gesamter_logtext(caplog)
