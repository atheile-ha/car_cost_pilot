"""AP4 Teil A: tägliche Aufgaben (G3, G4, R10): Zeitpunkte, Regelbuchung, Fehler."""

from __future__ import annotations

import asyncio
import logging
import threading
from datetime import UTC, date, datetime, timedelta

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.car_cost_pilot.kern.daten import (
    papierkorb,
    protokoll,
    regelbuchung,
    zugriff,
)
from custom_components.car_cost_pilot.kern.daten.fehler import (
    DatenbankFehler,
    NichtGefunden,
)

from .hilfen_ha import (
    einrichten,
    gesamter_logtext,
    hinweis,
    im_thread,
    kontext,
    offene_hinweise,
    roh,
    vorbereiten,
    zeilen_der_integration,
)

BERLIN = "Europe/Berlin"
URSACHE = "URSACHE-AUFFAELLIG-5512"
FAHRZEUG = {
    "name": "Testwagen Rot",
    "hersteller": "Beispielwerke",
    "modell": "Kompakt 1.4",
    "antrieb": "verbrenner",
    "kraftstoffart": "benzin",
}


def _ersetzen(monkeypatch, modul, name, neu) -> None:
    """Funktion im Kernmodul ersetzen (der Adapter ruft sie über das Modul auf)."""
    monkeypatch.setattr(modul, name, neu)


def _ortszeit(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=dt_util.get_time_zone(BERLIN))


async def _zeitzone_und_zeit(hass, freezer, ortszeit: str) -> datetime:
    await hass.config.async_set_time_zone(BERLIN)
    zeitpunkt = _ortszeit(ortszeit)
    freezer.move_to(zeitpunkt)
    return zeitpunkt


async def _zeit_setzen(hass, freezer, zeitpunkt: datetime, warten=True) -> None:
    freezer.move_to(zeitpunkt)
    async_fire_time_changed(hass, dt_util.as_utc(zeitpunkt))
    await hass.async_block_till_done(wait_background_tasks=warten)


def _regel(fz: str, **abweichungen) -> dict:
    werte = {
        "fahrzeug_id": fz,
        "kategorie": "versicherung",
        "unterart": "haftpflicht",
        "bezeichnung": "Kfz-Haftpflicht Beispiel",
        "betraege": [
            {"ab": "2030-01-01", "betrag_cent": 5000},
            {"ab": "2030-03-01", "betrag_cent": 5500},
        ],
        "intervall_monate": 1,
        "faelligkeitstag": 31,
        "start": "2030-01-31",
        "modus": "automatisch",
        "leistungszeitraum": 1,
    }
    werte.update(abweichungen)
    return werte


def _fahrzeug_und_regeln(*regeln: dict):
    """Vorbereitungsschritt: ein Fahrzeug und Regeln; liefert (Fahrzeug, Regel-IDs)."""

    def schritt(v):
        fz = zugriff.anlegen(v, "fahrzeug", dict(FAHRZEUG), kontext())
        ids = [
            zugriff.anlegen(v, "regel", _regel(fz, **abweichung), kontext())
            for abweichung in regeln
        ]
        return fz, ids

    return schritt


# ------------------------------------------------------------------- Zeitpunkte
async def test_lauf_sofort_nach_einrichten_wenn_ha_laeuft(hass, freezer):
    zeitpunkt = await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    eintrag = await einrichten(hass)
    stand = eintrag.runtime_data.aufgaben
    assert stand.letzter_lauf == dt_util.as_utc(zeitpunkt)
    assert stand.letzter_lauf.utcoffset() == timedelta(0)
    assert set(stand.ergebnisse) == {"regeln", "papierkorb", "protokoll"}
    assert all(e.status == "ok" for e in stand.ergebnisse.values())
    assert stand.laeuft is False


async def test_lauf_erst_nach_dem_start_von_home_assistant(hass, freezer):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    hass.set_state(CoreState.starting)
    eintrag = await einrichten(hass)
    stand = eintrag.runtime_data.aufgaben
    assert stand.letzter_lauf is None
    assert stand.ergebnisse == {}
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert stand.letzter_lauf is not None


@pytest.mark.parametrize(
    "tag",
    [
        "2030-06-12",  # gewöhnlicher Tag
        "2030-03-31",  # Beginn der Sommerzeit
        "2030-10-27",  # Ende der Sommerzeit
    ],
)
async def test_taeglich_genau_einmal_um_0323_ortszeit(hass, freezer, tag):
    beginn = await _zeitzone_und_zeit(hass, freezer, f"{tag}T00:00:00")
    beginn -= timedelta(hours=12)
    freezer.move_to(beginn)
    eintrag = await einrichten(hass)
    stand = eintrag.runtime_data.aufgaben
    nach_dem_start = stand.letzter_lauf
    laeufe = []
    zeit = dt_util.as_utc(_ortszeit(f"{tag}T00:00:00"))
    ende = dt_util.as_utc(_ortszeit(f"{tag}T06:00:00"))
    while zeit <= ende:
        await _zeit_setzen(hass, freezer, zeit)
        if stand.letzter_lauf != nach_dem_start and (
            not laeufe or laeufe[-1] != stand.letzter_lauf
        ):
            laeufe.append(stand.letzter_lauf)
        zeit += timedelta(minutes=1)
    assert laeufe == [dt_util.as_utc(_ortszeit(f"{tag}T03:23:00"))]


async def test_kein_zweiter_lauf_solange_einer_laeuft(hass, freezer):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    eintrag = await einrichten(hass)
    stand = eintrag.runtime_data.aufgaben
    freigabe = threading.Event()
    sperre = eintrag.runtime_data.datenbank.ausfuehren(lambda v: freigabe.wait(10))
    erster = _ortszeit("2030-04-16T03:23:00")
    await _zeit_setzen(hass, freezer, erster, warten=False)
    assert stand.laeuft is True
    await _zeit_setzen(hass, freezer, _ortszeit("2030-04-17T03:23:00"), warten=False)
    freigabe.set()
    await asyncio.wrap_future(sperre)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert stand.laeuft is False
    assert stand.letzter_lauf == dt_util.as_utc(erster)


# --------------------------------------------------------------- Regelbuchung
async def test_regelbuchung_sollwerte(hass, freezer):
    """R10/AP02: Start 31.01.2030, Tag 31, monatlich, heute 15.04.2030."""
    jetzt = await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    ((fz, (regel_id,)),) = await vorbereiten(hass, _fahrzeug_und_regeln({}))
    eintrag = await einrichten(hass)

    posten = await im_thread(eintrag, zugriff.auflisten, "kostenposten")
    assert [
        (
            p["datum"],
            p["betrag_cent"],
            p["leistung_von"],
            p["leistung_bis"],
            p["status"],
            p["regel_faellig_am"],
        )
        for p in posten
    ] == [
        ("2030-01-31", 5000, "2030-01-31", "2030-02-27", "gebucht", "2030-01-31"),
        ("2030-02-28", 5000, "2030-02-28", "2030-03-30", "gebucht", "2030-02-28"),
        ("2030-03-31", 5500, "2030-03-31", "2030-04-29", "gebucht", "2030-03-31"),
    ]
    for p in posten:
        assert p["fahrzeug_id"] == fz
        assert p["regel_id"] == regel_id
        assert p["kategorie"] == "versicherung"
        assert p["unterart"] == "haftpflicht"
        assert p["bezeichnung"] == "Kfz-Haftpflicht Beispiel"
        assert p["quelle"] == "regel"
        assert p["erstellt_von"] is None
        assert datetime.fromisoformat(p["erstellt_am"]) == dt_util.as_utc(jetzt)
    regel = await im_thread(eintrag, zugriff.lesen, "regel", regel_id)
    assert regel["erzeugt_bis"] == "2030-03-31"
    ergebnis = eintrag.runtime_data.aufgaben.ergebnisse["regeln"]
    assert (ergebnis.status, ergebnis.anzahl, ergebnis.ungueltig) == ("ok", 3, 0)
    assert ergebnis.fehlerart is None


async def test_regelbuchung_zur_bestaetigung_offen(hass, freezer):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(hass, _fahrzeug_und_regeln({"modus": "bestaetigung"}))
    eintrag = await einrichten(hass)
    posten = await im_thread(eintrag, zugriff.auflisten, "kostenposten")
    assert [p["status"] for p in posten] == ["offen", "offen", "offen"]


async def test_regelbuchung_im_protokoll(hass, freezer):
    jetzt = await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    ((_, (regel_id,)),) = await vorbereiten(hass, _fahrzeug_und_regeln({}))
    eintrag = await einrichten(hass)
    posten = await im_thread(eintrag, zugriff.auflisten, "kostenposten")
    eintraege = await im_thread(eintrag, protokoll.lesen, "kostenposten")
    assert sorted(e["eintrag_id"] for e in eintraege) == sorted(p["id"] for p in posten)
    for e in eintraege:
        assert e["aktion"] == "anlegen"
        assert e["benutzer"] is None
        assert e["nachher"]["quelle"] == "regel"
        assert datetime.fromisoformat(e["zeitpunkt"]) == dt_util.as_utc(jetzt)
    regel_eintraege = [
        e
        for e in await im_thread(eintrag, protokoll.lesen, "regel", regel_id)
        if e["aktion"] == "aendern"
    ]
    assert len(regel_eintraege) == 1
    assert regel_eintraege[0]["benutzer"] is None
    assert regel_eintraege[0]["vorher"]["erzeugt_bis"] is None
    assert regel_eintraege[0]["nachher"]["erzeugt_bis"] == "2030-03-31"


async def test_zweiter_lauf_am_selben_tag_ohne_wirkung(hass, freezer):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(hass, _fahrzeug_und_regeln({}))
    eintrag = await einrichten(hass)
    vorher = await roh(hass, "SELECT count(*) FROM protokoll")
    posten_vorher = await im_thread(eintrag, zugriff.auflisten, "kostenposten")
    freezer.tick(timedelta(hours=3))
    assert await hass.config_entries.async_reload(eintrag.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await roh(hass, "SELECT count(*) FROM protokoll") == vorher
    assert await im_thread(eintrag, zugriff.auflisten, "kostenposten") == posten_vorher
    assert eintrag.runtime_data.aufgaben.ergebnisse["regeln"].anzahl == 0


async def test_naechster_tag_bucht_neuen_termin(hass, freezer):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    ((_, (regel_id,)),) = await vorbereiten(hass, _fahrzeug_und_regeln({}))
    eintrag = await einrichten(hass)
    await _zeit_setzen(hass, freezer, _ortszeit("2030-04-30T03:23:00"))
    posten = await im_thread(eintrag, zugriff.auflisten, "kostenposten")
    assert [p["datum"] for p in posten][-1] == "2030-04-30"
    assert len(posten) == 4
    regel = await im_thread(eintrag, zugriff.lesen, "regel", regel_id)
    assert regel["erzeugt_bis"] == "2030-04-30"


# ------------------------------------------------------------- ungültige Regeln
async def test_ungueltige_regel_haelt_die_uebrigen_nicht_auf(hass, freezer, caplog):
    caplog.set_level(logging.DEBUG)
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    ((_, (gut, leer, kaputt)),) = await vorbereiten(
        hass, _fahrzeug_und_regeln({}, {}, {})
    )
    await roh(hass, "UPDATE regel SET betraege = '[]' WHERE id = ?", (leer,))
    await roh(
        hass,
        "UPDATE regel SET betraege = ? WHERE id = ?",
        ('[{"ab": "WERT-AUFFAELLIG-31", "betrag_cent": 7777}]', kaputt),
    )
    eintrag = await einrichten(hass)

    posten = await im_thread(eintrag, zugriff.auflisten, "kostenposten")
    assert {p["regel_id"] for p in posten} == {gut}
    assert len(posten) == 3
    ergebnis = eintrag.runtime_data.aufgaben.ergebnisse["regeln"]
    assert (ergebnis.status, ergebnis.anzahl, ergebnis.ungueltig) == ("ok", 3, 2)
    eintrag_hinweis = hinweis(hass, "regel_ungueltig")
    assert eintrag_hinweis.severity is ir.IssueSeverity.WARNING
    assert eintrag_hinweis.is_fixable is False
    assert str(eintrag_hinweis.translation_placeholders["anzahl"]) == "2"
    assert hinweis(hass, "tagesaufgaben_fehlgeschlagen") is None

    warnungen = [
        s.getMessage()
        for s in zeilen_der_integration(caplog)
        if s.levelno == logging.WARNING
    ]
    assert len([w for w in warnungen if leer in w]) == 1
    assert len([w for w in warnungen if kaputt in w]) == 1
    assert all("UngueltigeEingabe" in w for w in warnungen if leer in w or kaputt in w)
    text = gesamter_logtext(caplog)
    assert "WERT-AUFFAELLIG-31" not in text
    assert "7777" not in text
    assert "Traceback" not in text

    # Nach dem Löschen der ungültigen Regeln verschwindet der Hinweis.
    for regel_id in (leer, kaputt):
        await im_thread(eintrag, papierkorb.loeschen, "regel", regel_id, kontext())
    await _zeit_setzen(hass, freezer, _ortszeit("2030-04-16T03:23:00"))
    assert hinweis(hass, "regel_ungueltig") is None
    assert eintrag.runtime_data.aufgaben.ergebnisse["regeln"].ungueltig == 0


async def test_geloeschte_regel_wird_uebergangen(hass, freezer, monkeypatch):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(hass, _fahrzeug_und_regeln({}))
    echt = regelbuchung.aktive_regeln

    def mit_geloeschter(v):
        return [*echt(v), "00000000-0000-4000-8000-00000000dead"]

    _ersetzen(monkeypatch, regelbuchung, "aktive_regeln", mit_geloeschter)
    eintrag = await einrichten(hass)
    ergebnis = eintrag.runtime_data.aufgaben.ergebnisse["regeln"]
    assert (ergebnis.status, ergebnis.anzahl, ergebnis.ungueltig) == ("ok", 3, 0)
    assert offene_hinweise(hass) == set()


# ------------------------------------------------------- Fehler in einer Aufgabe
def _alter_protokolleintrag(zeitpunkt: str):
    def schritt(v):
        v.execute(
            "INSERT INTO protokoll (zeitpunkt, aktion, tabelle, eintrag_id)"
            " VALUES (?, 'anlegen', 'einstellung', 'alt')",
            (zeitpunkt,),
        )

    return schritt


def _fehler(*args, **kwargs):
    raise DatenbankFehler(f"{URSACHE} /pfad/{URSACHE}/car_cost_pilot.db")


async def test_fehler_im_papierkorb_haelt_die_uebrigen_nicht_auf(
    hass, freezer, monkeypatch, caplog
):
    caplog.set_level(logging.DEBUG)
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(
        hass,
        _fahrzeug_und_regeln({}),
        _alter_protokolleintrag("2026-01-01T00:00:00+00:00"),
    )
    echt = papierkorb.bereinigen
    _ersetzen(monkeypatch, papierkorb, "bereinigen", _fehler)
    eintrag = await einrichten(hass)

    ergebnisse = eintrag.runtime_data.aufgaben.ergebnisse
    assert ergebnisse["papierkorb"].status == "fehler"
    assert ergebnisse["papierkorb"].fehlerart == "DatenbankFehler"
    assert ergebnisse["regeln"].status == "ok"
    assert ergebnisse["regeln"].anzahl == 3
    assert ergebnisse["protokoll"].status == "ok"
    assert ergebnisse["protokoll"].anzahl >= 1
    assert await roh(hass, "SELECT id FROM protokoll WHERE eintrag_id = 'alt'") == []
    eintrag_hinweis = hinweis(hass, "tagesaufgaben_fehlgeschlagen")
    assert eintrag_hinweis.severity is ir.IssueSeverity.WARNING
    assert eintrag_hinweis.is_fixable is False

    zeilen = [
        s for s in zeilen_der_integration(caplog) if "DatenbankFehler" in s.getMessage()
    ]
    assert len(zeilen) == 1
    assert "papierkorb" in zeilen[0].getMessage().lower()
    text = gesamter_logtext(caplog)
    assert URSACHE not in text
    assert "Traceback" not in text

    # Der nächste fehlerfreie Lauf entfernt den Hinweis.
    _ersetzen(monkeypatch, papierkorb, "bereinigen", echt)
    await _zeit_setzen(hass, freezer, _ortszeit("2030-04-16T03:23:00"))
    assert hinweis(hass, "tagesaufgaben_fehlgeschlagen") is None
    neu = eintrag.runtime_data.aufgaben.ergebnisse
    assert [neu[n].status for n in ("regeln", "papierkorb", "protokoll")] == [
        "ok",
        "ok",
        "ok",
    ]


async def test_fehler_im_protokoll(hass, freezer, monkeypatch):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    _ersetzen(monkeypatch, protokoll, "bereinigen", _fehler)
    eintrag = await einrichten(hass)
    ergebnisse = eintrag.runtime_data.aufgaben.ergebnisse
    assert ergebnisse["protokoll"].status == "fehler"
    assert ergebnisse["protokoll"].fehlerart == "DatenbankFehler"
    assert ergebnisse["papierkorb"].status == "ok"
    assert ergebnisse["regeln"].status == "ok"
    assert offene_hinweise(hass) == {"tagesaufgaben_fehlgeschlagen"}


async def test_fehler_beim_lesen_der_regeln(hass, freezer, monkeypatch):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(hass, _fahrzeug_und_regeln({}))
    _ersetzen(monkeypatch, regelbuchung, "aktive_regeln", _fehler)
    eintrag = await einrichten(hass)
    ergebnisse = eintrag.runtime_data.aufgaben.ergebnisse
    assert ergebnisse["regeln"].status == "fehler"
    assert ergebnisse["regeln"].fehlerart == "DatenbankFehler"
    assert ergebnisse["papierkorb"].status == "ok"
    assert ergebnisse["protokoll"].status == "ok"
    assert offene_hinweise(hass) == {"tagesaufgaben_fehlgeschlagen"}


async def test_datenbankfehler_beim_buchen_einer_regel(hass, freezer, monkeypatch):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(hass, _fahrzeug_und_regeln({}))
    _ersetzen(monkeypatch, regelbuchung, "regel_buchen", _fehler)
    eintrag = await einrichten(hass)
    ergebnisse = eintrag.runtime_data.aufgaben.ergebnisse
    assert ergebnisse["regeln"].status == "fehler"
    assert ergebnisse["regeln"].fehlerart == "DatenbankFehler"
    assert ergebnisse["papierkorb"].status == "ok"
    assert ergebnisse["protokoll"].status == "ok"
    assert offene_hinweise(hass) == {"tagesaufgaben_fehlgeschlagen"}


async def test_nicht_gefunden_beim_buchen_ist_kein_fehler(hass, freezer, monkeypatch):
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(hass, _fahrzeug_und_regeln({}))

    def nicht_gefunden(*args, **kwargs):
        raise NichtGefunden("nicht vorhanden")

    _ersetzen(monkeypatch, regelbuchung, "regel_buchen", nicht_gefunden)
    eintrag = await einrichten(hass)
    ergebnis = eintrag.runtime_data.aufgaben.ergebnisse["regeln"]
    assert (ergebnis.status, ergebnis.anzahl, ergebnis.ungueltig) == ("ok", 0, 0)
    assert offene_hinweise(hass) == set()


# ---------------------------------------------------- Papierkorb und Protokoll
async def test_papierkorb_und_protokoll_mit_fristen(hass, freezer):
    jetzt = datetime(2030, 7, 1, 12, 0, tzinfo=UTC)
    await hass.config.async_set_time_zone(BERLIN)
    freezer.move_to(jetzt)

    def posten_im_papierkorb(v):
        fz = zugriff.anlegen(v, "fahrzeug", dict(FAHRZEUG), kontext())
        ids = {}
        for name, alter in (
            ("31_tage", timedelta(days=31)),
            ("30_tage", timedelta(days=30)),
            ("knapp_30", timedelta(days=29, hours=23)),
        ):
            ids[name] = zugriff.anlegen(
                v,
                "kostenposten",
                {
                    "fahrzeug_id": fz,
                    "datum": "2030-03-01",
                    "kategorie": "wartung",
                    "bezeichnung": "Inspektion",
                    "betrag_cent": 25000,
                },
                kontext(),
            )
            papierkorb.loeschen(
                v, "kostenposten", ids[name], kontext(zeitpunkt=jetzt - alter)
            )
        return ids

    (ids, _, _) = await vorbereiten(
        hass,
        posten_im_papierkorb,
        _alter_protokolleintrag("2028-06-30T12:00:00+00:00"),
        _alter_protokolleintrag("2028-07-02T12:00:00+00:00"),
    )
    eintrag = await einrichten(hass)

    ergebnisse = eintrag.runtime_data.aufgaben.ergebnisse
    assert ergebnisse["papierkorb"].anzahl == 2
    assert ergebnisse["protokoll"].anzahl == 1
    for name in ("31_tage", "30_tage"):
        with pytest.raises(NichtGefunden):
            await im_thread(
                eintrag, zugriff.lesen, "kostenposten", ids[name], mit_geloeschten=True
            )
    await im_thread(
        eintrag, zugriff.lesen, "kostenposten", ids["knapp_30"], mit_geloeschten=True
    )
    alt = await roh(
        hass, "SELECT zeitpunkt FROM protokoll WHERE eintrag_id = 'alt' ORDER BY 1"
    )
    assert alt == [("2028-07-02T12:00:00+00:00",)]


# ------------------------------------------------------------ Entladen im Lauf
async def test_entladen_waehrend_eines_laufs(hass, freezer, caplog):
    caplog.set_level(logging.DEBUG)
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(hass, _fahrzeug_und_regeln({}, {}))
    eintrag = await einrichten(hass)
    caplog.clear()
    freigabe = threading.Event()
    eintrag.runtime_data.datenbank.ausfuehren(lambda v: freigabe.wait(10))
    await _zeit_setzen(hass, freezer, _ortszeit("2030-04-16T03:23:00"), warten=False)
    assert eintrag.runtime_data.aufgaben.laeuft is True
    entladen = hass.async_create_task(
        hass.config_entries.async_unload(eintrag.entry_id)
    )
    for _ in range(20):
        await asyncio.sleep(0)
    assert eintrag.runtime_data.aufgaben.beendet is True
    freigabe.set()
    assert await entladen
    await hass.async_block_till_done(wait_background_tasks=True)
    assert offene_hinweise(hass) == set()
    auffaellig = [
        s for s in zeilen_der_integration(caplog) if s.levelno >= logging.WARNING
    ]
    assert auffaellig == []
    assert [s for s in caplog.records if s.levelno >= logging.ERROR] == []


async def test_beendet_vor_dem_lauf(hass, freezer):
    """Ist `beendet` gesetzt, endet ein Lauf vor dem nächsten Auftrag."""
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(hass, _fahrzeug_und_regeln({}))
    eintrag = await einrichten(hass)
    eintrag.runtime_data.aufgaben.beendet = True
    vorher = await roh(hass, "SELECT count(*) FROM kostenposten")
    await _zeit_setzen(hass, freezer, _ortszeit("2030-04-30T03:23:00"))
    assert await roh(hass, "SELECT count(*) FROM kostenposten") == vorher
    assert offene_hinweise(hass) == set()


async def test_beendet_waehrend_einer_aufgabe(hass, freezer, monkeypatch, caplog):
    """Wird `beendet` während einer Aufgabe gesetzt, endet der Lauf ohne Ergebnis."""
    caplog.set_level(logging.DEBUG)
    await _zeitzone_und_zeit(hass, freezer, "2030-04-15T10:00:00")
    await vorbereiten(hass, _fahrzeug_und_regeln({}))
    eintrag = await einrichten(hass)
    stand = eintrag.runtime_data.aufgaben
    letzter = stand.letzter_lauf
    ergebnisse = dict(stand.ergebnisse)
    caplog.clear()

    def beenden_und_fehler(*args, **kwargs):
        stand.beendet = True
        raise DatenbankFehler(URSACHE)

    _ersetzen(monkeypatch, papierkorb, "bereinigen", beenden_und_fehler)
    protokoll_aufrufe = []
    _ersetzen(
        monkeypatch,
        protokoll,
        "bereinigen",
        lambda *args, **kwargs: protokoll_aufrufe.append(args) or 0,
    )
    await _zeit_setzen(hass, freezer, _ortszeit("2030-04-30T03:23:00"))

    assert stand.laeuft is False
    assert stand.letzter_lauf == letzter
    assert stand.ergebnisse == ergebnisse
    assert protokoll_aufrufe == []
    assert offene_hinweise(hass) == set()
    assert [s for s in caplog.records if s.levelno >= logging.ERROR] == []
    assert URSACHE not in gesamter_logtext(caplog)


async def test_hilfe_ortszeit_in_berlin():
    """Selbsttest der Hilfe: `_ortszeit` liefert die Zeitzone Europe/Berlin."""
    zeit = _ortszeit("2030-01-15T03:23:00")
    assert zeit.utcoffset() == timedelta(hours=1)
    assert date(2030, 1, 15) == zeit.date()
