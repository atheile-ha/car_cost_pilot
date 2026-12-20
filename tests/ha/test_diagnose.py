"""AP4 Teil A: Diagnose nur mit technischen Kennzahlen, ohne Inhalte (G6, S11)."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.translation import async_get_translations
from homeassistant.loader import async_get_integration
from homeassistant.setup import async_setup_component

from custom_components.car_cost_pilot import const, diagnostics
from custom_components.car_cost_pilot.kern.daten import (
    diagnose,
    migrationen,
    papierkorb,
    zugriff,
)
from custom_components.car_cost_pilot.kern.daten.fehler import StartpruefungFehler
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen_ha import (
    DOMAIN,
    als_json,
    db_pfad,
    einrichten,
    eintrag_anlegen,
    gesamter_logtext,
    kontext,
    roh,
    vorbereiten,
    zeilen_der_integration,
)

PFADTEIL = "PFAD-AUFF-21"
JETZT = datetime(2030, 4, 15, 8, 0, tzinfo=UTC)
GESTERN = datetime(2030, 4, 14, 8, 0, tzinfo=UTC)
ERSTELLER = "cd" * 16
BERECHTIGTER = "ab" * 16

AUFFAELLIG = [
    "NAME-AUFF-01",
    "HERSTELLER-AUFF-02",
    "MODELL-AUFF-03",
    "KZ-AUFF 0404",
    "FINAUFF0000000005",
    "NOTIZ-AUFF-06",
    "KOMMENTAR-AUFF-07",
    "TAG-AUFF-08",
    "SORTE-AUFF-09",
    "BEMERKUNG-AUFF-10",
    "BEZEICHNUNG-AUFF-11",
    "WERKSTATT-AUFF-12",
    "MATERIAL-AUFF-13",
    "TAG-AUFF-14",
    "ORT-AUFF-15",
    "KOMMENTAR-AUFF-16",
    "REGEL-AUFF-17",
    "UNTERART-AUFF-18",
    "STAFFEL-AUFF-19",
    "AUSWAHL-AUFF-20",
    PFADTEIL,
    ERSTELLER,
    BERECHTIGTER,
    "987654",
    "1234567",
    "2345678",
    "456789",
    "2029-11-17",
    "Musterstraße",
]

SCHLUESSEL = {
    "geladen",
    "integration_version",
    "sqlite_version",
    "datenbank",
    "tabellen",
    "weitere",
    "kostenposten_offen",
    "regeln",
    "einstellungen",
    "tagesaufgaben",
    "sicherung",
    "reparaturhinweise",
}
TABELLEN = [
    "fahrzeug",
    "besitz",
    "staffel",
    "regel",
    "tankung",
    "ladung",
    "kostenposten",
    "restwert",
    "bordcomputer",
]


def _k(zeitpunkt=GESTERN):
    return kontext(benutzer=ERSTELLER, zeitpunkt=zeitpunkt)


def _fahrzeug(**abweichung) -> dict:
    werte = {
        "name": "NAME-AUFF-01",
        "hersteller": "HERSTELLER-AUFF-02",
        "modell": "MODELL-AUFF-03",
        "antrieb": "verbrenner",
        "kraftstoffart": "benzin",
        "kennzeichen": "KZ-AUFF 0404",
        "fin": "FINAUFF0000000005",
        "notiz": "NOTIZ-AUFF-06",
    }
    werte.update(abweichung)
    return werte


def _regel(fz, modus) -> dict:
    return {
        "fahrzeug_id": fz,
        "kategorie": "versicherung",
        "unterart": "UNTERART-AUFF-18",
        "bezeichnung": "REGEL-AUFF-17",
        "betraege": [{"ab": "2031-01-01", "betrag_cent": 987_654}],
        "intervall_monate": 12,
        "faelligkeitstag": 1,
        "start": "2031-01-01",
        "modus": modus,
    }


def _posten(fz, **abweichung) -> dict:
    werte = {
        "fahrzeug_id": fz,
        "datum": "2029-11-17",
        "kategorie": "wartung",
        "bezeichnung": "BEZEICHNUNG-AUFF-11",
        "betrag_cent": 987_654,
        "bemerkung": "BEMERKUNG-AUFF-10",
        "durchgefuehrt_von": "WERKSTATT-AUFF-12",
        "material": "MATERIAL-AUFF-13",
        "tags": ["TAG-AUFF-14"],
    }
    werte.update(abweichung)
    return werte


def _auffaellige_daten(v) -> dict:
    """Alle Tabellen mit auffälligen Werten; liefert die IDs."""
    k = _k()
    ids = {}
    fz = zugriff.anlegen(v, "fahrzeug", _fahrzeug(), k)
    phev = zugriff.anlegen(
        v,
        "fahrzeug",
        _fahrzeug(antrieb="phev", akku_netto_wh=12_000),
        k,
    )
    weg = zugriff.anlegen(v, "fahrzeug", _fahrzeug(), k)
    papierkorb.loeschen(v, "fahrzeug", weg, k)
    ids["fahrzeug"] = [fz, phev, weg]
    staffel = zugriff.anlegen(
        v,
        "staffel",
        {
            "name": "STAFFEL-AUFF-19",
            "gueltig_ab": "2029-11-17",
            "stufen": [{"ab_km": 456_789, "aufschlag_cent": 987_654}],
        },
        k,
    )
    staffel_weg = zugriff.anlegen(
        v,
        "staffel",
        {
            "name": "STAFFEL-AUFF-19",
            "gueltig_ab": "2029-11-17",
            "stufen": [{"ab_km": 456_789, "aufschlag_cent": 987_654}],
        },
        k,
    )
    papierkorb.loeschen(v, "staffel", staffel_weg, k)
    ids["staffel"] = [staffel, staffel_weg]
    ids["besitz"] = [
        zugriff.anlegen(
            v,
            "besitz",
            {
                "fahrzeug_id": fz,
                "art": "kauf",
                "bezugsweg": "freier_markt",
                "beginn": "2029-11-17",
                "km_beginn": 456_789,
                "kaufpreis_cent": 1_234_567,
            },
            k,
        )
    ]
    regeln = [
        zugriff.anlegen(v, "regel", _regel(fz, "automatisch"), k),
        zugriff.anlegen(v, "regel", _regel(fz, "bestaetigung"), k),
        zugriff.anlegen(v, "regel", _regel(fz, "automatisch"), k),
    ]
    papierkorb.loeschen(v, "regel", regeln[2], k)
    ids["regel"] = regeln
    ids["tankung"] = [
        zugriff.anlegen(
            v,
            "tankung",
            {
                "fahrzeug_id": fz,
                "zeitpunkt": "2029-11-17T10:15:00+01:00",
                "km": 456_789,
                "menge_ml": 45_123,
                "betrag_cent": 987_654,
                "kraftstoffsorte": "SORTE-AUFF-09",
                "kommentar": "KOMMENTAR-AUFF-07",
                "tags": ["TAG-AUFF-08"],
            },
            k,
        )
    ]
    ids["ladung"] = [
        zugriff.anlegen(
            v,
            "ladung",
            {
                "fahrzeug_id": phev,
                "herkunft": "manuell",
                "start": "2029-11-17T18:00:00+01:00",
                "km": 456_789,
                "wh_gemessen": 30_125,
                "betrag_cent": 987_654,
                "ort_typ": "extern",
                "ort_name": "ORT-AUFF-15 Musterstraße 1",
                "kommentar": "KOMMENTAR-AUFF-16",
            },
            k,
        )
    ]
    posten = [
        zugriff.anlegen(v, "kostenposten", _posten(fz), k),
        zugriff.anlegen(v, "kostenposten", _posten(fz, status="offen"), k),
        zugriff.anlegen(v, "kostenposten", _posten(fz), k),
    ]
    papierkorb.loeschen(v, "kostenposten", posten[2], k)
    ids["kostenposten"] = posten
    ids["restwert"] = [
        zugriff.anlegen(
            v,
            "restwert",
            {
                "fahrzeug_id": fz,
                "datum": "2029-11-17",
                "wert_cent": 2_345_678,
                "quelle_art": "schaetzung",
            },
            k,
        )
    ]
    ids["bordcomputer"] = [
        zugriff.anlegen(
            v,
            "bordcomputer",
            {
                "fahrzeug_id": fz,
                "art": "ablesung",
                "datum": "2029-11-17",
                "km": 456_789,
                "verbrauch": "6.5",
                "einheit": "l_100km",
            },
            k,
        )
    ]
    zugriff.einstellung_setzen(v, "auswahl_tags", ["AUSWAHL-AUFF-20"], k)
    zugriff.einstellung_setzen(v, "papierkorb_tage", 45, k)
    zugriff.einstellung_setzen(v, "protokoll_monate", 36, k)
    zugriff.berechtigung_setzen(v, BERECHTIGTER, True, False, k)
    return ids


@pytest.fixture
def auffaelliger_ordner(hass, tmp_path) -> Path:
    ordner = tmp_path / PFADTEIL / "konfiguration"
    ordner.mkdir(parents=True)
    hass.config.config_dir = str(ordner)
    return ordner


def _kopien_anlegen(pfad: Path) -> None:
    for name in (
        "car_cost_pilot.vor_v2.db",
        "car_cost_pilot.vor_v3.db",
        "andere_datei.db",
        "car_cost_pilot.db.alt",
    ):
        (pfad.parent / name).write_bytes(b"erfundene kopie")


def _groessen(pfad: Path) -> tuple[int, int]:
    wal = pfad.with_name(pfad.name + "-wal")
    return (
        round(pfad.stat().st_size / 1024),
        round(wal.stat().st_size / 1024) if wal.exists() else 0,
    )


async def _geladen(hass, freezer):
    freezer.move_to(JETZT)
    (ids,) = await vorbereiten(hass, _auffaellige_daten)
    await hass.async_add_executor_job(_kopien_anlegen, db_pfad(hass))
    eintrag = await einrichten(hass)
    return eintrag, ids


async def test_diagnose_schluessel_und_zaehlwerte(hass, auffaelliger_ordner, freezer):
    eintrag, _ = await _geladen(hass, freezer)
    ergebnis = als_json(
        await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    )
    groesse, wal = await hass.async_add_executor_job(_groessen, db_pfad(hass))

    assert set(ergebnis) == SCHLUESSEL
    assert ergebnis["geladen"] is True
    # AP05 D11: Version der geladenen Integration
    integration = await async_get_integration(hass, DOMAIN)
    assert ergebnis["integration_version"] == str(integration.version)
    assert ergebnis["sqlite_version"] == sqlite3.sqlite_version

    datenbank = ergebnis["datenbank"]
    assert set(datenbank) == {
        "schema_version",
        "journal_mode",
        "groesse_kib",
        "wal_kib",
        "sicherungskopien",
        "migration_angehalten",
    }
    assert datenbank["schema_version"] == migrationen.SCHRITTE[-1].version
    assert datenbank["journal_mode"] == "wal"
    assert isinstance(datenbank["groesse_kib"], int)
    assert abs(datenbank["groesse_kib"] - groesse) <= 1
    assert isinstance(datenbank["wal_kib"], int)
    assert abs(datenbank["wal_kib"] - wal) <= 64
    assert datenbank["sicherungskopien"] == 2
    assert datenbank["migration_angehalten"] is False

    assert ergebnis["tabellen"] == {
        "fahrzeug": {"gesamt": 3, "papierkorb": 1},
        "besitz": {"gesamt": 1, "papierkorb": 0},
        "staffel": {"gesamt": 2, "papierkorb": 1},
        "regel": {"gesamt": 3, "papierkorb": 1},
        "tankung": {"gesamt": 1, "papierkorb": 0},
        "ladung": {"gesamt": 1, "papierkorb": 0},
        "kostenposten": {"gesamt": 3, "papierkorb": 1},
        "restwert": {"gesamt": 1, "papierkorb": 0},
        "bordcomputer": {"gesamt": 1, "papierkorb": 0},
    }
    (protokoll_anzahl,) = (await roh(hass, "SELECT count(*) FROM protokoll"))[0]
    (einstellungen,) = (await roh(hass, "SELECT count(*) FROM einstellung"))[0]
    assert ergebnis["weitere"] == {
        "einstellung": einstellungen,
        "berechtigung": 1,
        "protokoll": protokoll_anzahl,
    }
    assert ergebnis["kostenposten_offen"] == 1
    assert ergebnis["regeln"] == {"aktiv": 2, "automatisch": 1, "bestaetigung": 1}
    assert ergebnis["einstellungen"] == {"papierkorb_tage": 45, "protokoll_monate": 36}

    aufgaben = ergebnis["tagesaufgaben"]
    assert set(aufgaben) == {"letzter_lauf", "regeln", "papierkorb", "protokoll"}
    assert aufgaben["letzter_lauf"] == JETZT.isoformat()
    assert aufgaben["regeln"] == {
        "status": "ok",
        "anzahl": 0,
        "ungueltig": 0,
        "fehlerart": None,
    }
    assert aufgaben["papierkorb"] == {"status": "ok", "anzahl": 0, "fehlerart": None}
    assert aufgaben["protokoll"] == {"status": "ok", "anzahl": 0, "fehlerart": None}
    assert ergebnis["sicherung"] == {"beginn": None, "ende": None, "status": None}
    assert ergebnis["reparaturhinweise"] == []


async def test_diagnose_ohne_auffaellige_werte(hass, auffaelliger_ordner, freezer):
    eintrag, ids = await _geladen(hass, freezer)
    ergebnis = await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    text = json.dumps(als_json(ergebnis), ensure_ascii=False)
    for wert in AUFFAELLIG:
        assert wert not in text, wert
    assert str(auffaelliger_ordner) not in text
    assert "car_cost_pilot.db" not in text
    for liste in ids.values():
        for kennung in liste:
            assert kennung not in text
    assert eintrag.entry_id not in text


async def test_kern_diagnose_ohne_pfad_und_inhalte(hass, auffaelliger_ordner, freezer):
    eintrag, _ = await _geladen(hass, freezer)
    pfad = db_pfad(hass)
    zustand = await hass.async_add_executor_job(
        lambda: eintrag.runtime_data.datenbank.ausfuehren(
            lambda v: diagnose.zustand(v, pfad)
        ).result(timeout=10)
    )
    text = json.dumps(zustand, ensure_ascii=False, default=str)
    for wert in AUFFAELLIG:
        assert wert not in text, wert
    assert str(pfad.parent) not in text


async def test_diagnose_vor_dem_ersten_lauf(hass):
    hass.set_state(CoreState.starting)
    eintrag = await einrichten(hass)
    ergebnis = als_json(
        await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    )
    assert ergebnis["tagesaufgaben"] == {"letzter_lauf": None}
    assert ergebnis["einstellungen"] == {"papierkorb_tage": 30, "protokoll_monate": 24}
    assert ergebnis["datenbank"]["sicherungskopien"] == 0


async def test_diagnose_nennt_offene_hinweise_der_integration(hass):
    eintrag = await einrichten(hass)
    ir.async_create_issue(
        hass,
        DOMAIN,
        "regel_ungueltig",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="regel_ungueltig",
        translation_placeholders={"anzahl": "1"},
    )
    ir.async_create_issue(
        hass,
        "andere_integration",
        "fremder_hinweis",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="fremder_hinweis",
    )
    ergebnis = als_json(
        await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    )
    assert ergebnis["reparaturhinweise"] == ["regel_ungueltig"]


def _kein_zugriff(*args, **kwargs):
    raise AssertionError("Zugriff auf die Datenbank")


async def test_hilfe_kein_zugriff_schlaegt_an():
    """Selbsttest: die Ersatzfunktion meldet jeden Aufruf als Fehler."""
    with pytest.raises(AssertionError):
        _kein_zugriff(None)


async def test_nicht_geladener_eintrag_kurzform_ohne_dateizugriff(hass, monkeypatch):
    eintrag = eintrag_anlegen(hass)
    monkeypatch.setattr(diagnose, "zustand", _kein_zugriff)
    monkeypatch.setattr(Datenbank, "oeffnen", _kein_zugriff)
    monkeypatch.setattr(Datenbank, "ausfuehren", _kein_zugriff)
    ergebnis = als_json(
        await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    )
    assert ergebnis == {
        "geladen": False,
        "zustand": "not_loaded",
        "reparaturhinweise": [],
    }
    assert not await hass.async_add_executor_job(db_pfad(hass).exists)


async def test_fehlerhafter_eintrag_kurzform(hass, monkeypatch):
    def oeffnen(selbst):
        raise StartpruefungFehler("Startprüfung fehlgeschlagen.")

    monkeypatch.setattr(Datenbank, "oeffnen", oeffnen)
    eintrag = eintrag_anlegen(hass)
    await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done()
    monkeypatch.setattr(diagnose, "zustand", _kein_zugriff)
    monkeypatch.setattr(Datenbank, "ausfuehren", _kein_zugriff)
    ergebnis = als_json(
        await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    )
    assert ergebnis == {
        "geladen": False,
        "zustand": "setup_error",
        "reparaturhinweise": ["startpruefung_fehlgeschlagen"],
    }


async def test_schwaerzen_schluessel():
    assert set(const.SCHWAERZEN) == {
        "fin",
        "kennzeichen",
        "name",
        "hersteller",
        "modell",
        "notiz",
        "kommentar",
        "bemerkung",
        "bezeichnung",
        "ort_name",
        "adresse",
        "durchgefuehrt_von",
        "material",
        "benutzer_id",
        "erstellt_von",
        "geaendert_von",
        "pfad",
    }


async def test_diagnose_nutzt_die_schwaerzung(hass, monkeypatch):
    """Zweite Sicherung: Was der Kern liefert, läuft durch `async_redact_data`."""
    eintrag = await einrichten(hass)
    echt = diagnose.zustand

    def mit_inhalt(v, pfad):
        ergebnis = echt(v, pfad)
        ergebnis["pfad"] = str(pfad)
        ergebnis["name"] = "NAME-AUFF-01"
        return ergebnis

    monkeypatch.setattr(diagnose, "zustand", mit_inhalt)
    text = json.dumps(
        als_json(await diagnostics.async_get_config_entry_diagnostics(hass, eintrag))
    )
    assert "NAME-AUFF-01" not in text
    assert str(db_pfad(hass)) not in text


# ------------------------------------------- AP4 N2: Fehler bei der Diagnose
URSACHE_N2 = "URSACHE-AUFF-22"


def _kopien_verweigert(monkeypatch, pfad: Path) -> None:
    """Auflisten der Sicherungskopien scheitert (z. B. fehlende Rechte)."""

    def verweigert(*args, **kwargs):
        raise PermissionError(13, URSACHE_N2, str(pfad.parent))

    monkeypatch.setattr(migrationen, "sicherungskopien", verweigert)


def _wal_verschwunden(monkeypatch, pfad: Path) -> None:
    """Die WAL-Datei verschwindet zwischen Existenzprüfung und Größenabfrage."""
    wal = f"{pfad.name}-wal"
    echt_exists = Path.exists
    echt_stat = Path.stat

    def exists(selbst, *args, **kwargs):
        return True if selbst.name == wal else echt_exists(selbst, *args, **kwargs)

    def stat(selbst, *args, **kwargs):
        if selbst.name == wal:
            raise FileNotFoundError(2, URSACHE_N2, str(selbst))
        return echt_stat(selbst, *args, **kwargs)

    monkeypatch.setattr(Path, "exists", exists)
    monkeypatch.setattr(Path, "stat", stat)


def _sqlite_fehler(monkeypatch, pfad: Path) -> None:
    """Eine Abfrage im Datenbank-Thread scheitert mit einem SQLite-Fehler."""

    def fehler(*args, **kwargs):
        raise sqlite3.OperationalError(f"{URSACHE_N2} {pfad}")

    monkeypatch.setattr(zugriff, "auflisten", fehler)


STOERUNGEN = {
    "kopien_verweigert": _kopien_verweigert,
    "wal_verschwunden": _wal_verschwunden,
    "sqlite_fehler": _sqlite_fehler,
}


def _kette(fehler: BaseException) -> list[BaseException]:
    """Ausnahme mit allem, was ein Traceback davon zeigen würde."""
    kette = []
    while fehler is not None and fehler not in kette:
        kette.append(fehler)
        if fehler.__cause__ is not None:
            fehler = fehler.__cause__
        elif not fehler.__suppress_context__:
            fehler = fehler.__context__
        else:
            fehler = None
    return kette


def _ohne_interna(text: str, pfad: Path) -> None:
    for verboten in (PFADTEIL, URSACHE_N2, str(pfad.parent)):
        assert verboten not in text, verboten


@pytest.mark.parametrize("stoerung", list(STOERUNGEN))
async def test_ap4_n2_diagnosefehler_ohne_pfad_und_ursache(
    hass, auffaelliger_ordner, monkeypatch, caplog, stoerung
):
    """AP4 N2 (G8, Regel 3): nach außen nur ein fester Text, im Log kein Pfad."""
    caplog.set_level(logging.DEBUG)
    eintrag = await einrichten(hass)
    pfad = db_pfad(hass)
    assert PFADTEIL in str(pfad)
    caplog.clear()
    STOERUNGEN[stoerung](monkeypatch, pfad)

    with pytest.raises(HomeAssistantError) as fehler:
        await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    monkeypatch.undo()

    assert fehler.value.translation_domain == DOMAIN
    assert fehler.value.translation_key
    for glied in _kette(fehler.value):
        _ohne_interna(str(glied), pfad)
        _ohne_interna(repr(glied.args), pfad)
    _ohne_interna(gesamter_logtext(caplog), pfad)
    for satz in zeilen_der_integration(caplog):
        assert satz.exc_info is None
    for sprache in ("de", "en"):
        texte = await async_get_translations(hass, sprache, "exceptions", [DOMAIN])
        schluessel = f"component.{DOMAIN}.exceptions.{fehler.value.translation_key}"
        assert f"{schluessel}.message" in texte
    # Die Datenbank bleibt nutzbar.
    assert eintrag.state is ConfigEntryState.LOADED
    ergebnis = await diagnostics.async_get_config_entry_diagnostics(hass, eintrag)
    assert ergebnis["geladen"] is True


async def test_ap4_n2_diagnosefehler_ueber_home_assistant_ohne_pfad(
    hass, hass_client, auffaelliger_ordner, monkeypatch, caplog
):
    """AP4 N2: Abruf über die Diagnose von Home Assistant, Log ohne Pfad."""
    caplog.set_level(logging.DEBUG)
    eintrag = await einrichten(hass)
    assert await async_setup_component(hass, "diagnostics", {})
    await hass.async_block_till_done()
    pfad = db_pfad(hass)
    client = await hass_client()
    caplog.clear()
    _kopien_verweigert(monkeypatch, pfad)

    antwort = await client.get(f"/api/diagnostics/config_entry/{eintrag.entry_id}")
    text = await antwort.text()
    await hass.async_block_till_done()
    monkeypatch.undo()

    assert antwort.status != 200
    _ohne_interna(text, pfad)
    _ohne_interna(gesamter_logtext(caplog), pfad)


def test_hilfe_kette_folgt_ursache_und_kontext():
    """Selbsttest: `_kette` folgt `__cause__` und nicht unterdrücktem Kontext."""
    try:
        try:
            raise KeyError("innen")
        except KeyError as innen:
            raise ValueError("mitte") from innen
    except ValueError as mitte:
        try:
            raise RuntimeError("aussen")
        except RuntimeError as aussen:
            assert [type(g) for g in _kette(aussen)] == [
                RuntimeError,
                ValueError,
                KeyError,
            ]
            assert _kette(mitte)[-1].args == ("innen",)
    unterdrueckt = HomeAssistantError("fest")
    unterdrueckt.__context__ = KeyError("versteckt")
    unterdrueckt.__suppress_context__ = True
    assert _kette(unterdrueckt) == [unterdrueckt]
