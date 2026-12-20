"""AP1: Änderungsprotokoll – Eintragen, Lesen, Aufbewahrung, Schwärzung, Transaktion."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta, timezone

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb, protokoll, zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen import (
    WARTEZEIT,
    als_utc,
    eintrag,
    fahrzeug,
    grundwerte,
    kontext,
    rufe,
)

MEZ = timezone(timedelta(hours=1))


def _alle(db, tabelle=None, eintrag_id=None) -> list[dict]:
    return rufe(db, protokoll.lesen, tabelle=tabelle, eintrag_id=eintrag_id)


def _fachlich(db) -> list[dict]:
    return [e for e in _alle(db) if e["aktion"] != "migration"]


# --------------------------------------------------- je Änderung ein Eintrag
def test_anlegen_genau_ein_eintrag_mit_ganzem_datensatz(db):
    zeitpunkt = datetime(2030, 3, 1, 10, 15, tzinfo=MEZ)
    fz = fahrzeug(db, kontext(benutzer="benutzer-p", zeitpunkt=zeitpunkt))
    eintraege = _fachlich(db)
    assert len(eintraege) == 1
    e = eintraege[0]
    assert e["aktion"] == "anlegen"
    assert e["tabelle"] == "fahrzeug"
    assert e["eintrag_id"] == fz
    assert e["benutzer"] == "benutzer-p"
    assert als_utc(e["zeitpunkt"]) == zeitpunkt
    assert e["vorher"] is None
    gelesen = rufe(db, zugriff.lesen, "fahrzeug", fz)
    for spalte in ("id", "name", "hersteller", "modell", "antrieb", "erstellt_am"):
        assert e["nachher"][spalte] == gelesen[spalte]
    assert set(e["nachher"]) == set(gelesen)


def test_aendern_genau_ein_eintrag_vorher_nachher(db):
    fz = fahrzeug(db, notiz="alt")
    rufe(db, zugriff.aendern, "fahrzeug", fz, {"notiz": "neu"}, kontext())
    eintraege = _alle(db, "fahrzeug", fz)
    assert [e["aktion"] for e in eintraege] == ["anlegen", "aendern"]
    aenderung = eintraege[1]
    assert aenderung["vorher"]["notiz"] == "alt"
    assert aenderung["nachher"]["notiz"] == "neu"
    assert aenderung["vorher"]["name"] == aenderung["nachher"]["name"]


AENDERUNGEN = {
    "fahrzeug": {"notiz": "geändert"},
    "staffel": {"name": "Staffel neu"},
    "besitz": {"km_beginn": 1200},
    "regel": {"bezeichnung": "Haftpflicht neu"},
    "tankung": {"km": 1700},
    "ladung": {"km": 1700},
    "kostenposten": {"bezeichnung": "Inspektion groß"},
    "restwert": {"wert_cent": 1_100_000},
    "bordcomputer": {"km": 1700},
}


@pytest.mark.parametrize("tabelle", sorted(AENDERUNGEN))
def test_jede_tabelle_ein_eintrag_je_aenderung(db, tabelle):
    eintrag_id = eintrag(db, tabelle)
    vorher = len(_fachlich(db))
    rufe(db, zugriff.aendern, tabelle, eintrag_id, AENDERUNGEN[tabelle], kontext())
    rufe(db, papierkorb.loeschen, tabelle, eintrag_id, kontext())
    rufe(db, papierkorb.wiederherstellen, tabelle, eintrag_id, kontext())
    eintraege = _alle(db, tabelle, eintrag_id)
    assert [e["aktion"] for e in eintraege] == [
        "anlegen",
        "aendern",
        "loeschen",
        "wiederherstellen",
    ]
    assert len(_fachlich(db)) == vorher + 3


@pytest.mark.parametrize("quelle", ["import", "sync"])
def test_import_und_sync_ersetzen_anlegen_und_aendern(db, quelle):
    k = kontext(quelle=quelle)
    fz = fahrzeug(db, k)
    rufe(db, zugriff.aendern, "fahrzeug", fz, {"notiz": "x"}, k)
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, k)
    assert [e["aktion"] for e in _alle(db, "fahrzeug", fz)] == [
        quelle,
        quelle,
        "loeschen",
    ]


@pytest.mark.parametrize("quelle", ["manuell", "regel"])
def test_andere_quellen_mit_fachlicher_aktion(db, quelle):
    k = kontext(quelle=quelle)
    fz = fahrzeug(db, k)
    rufe(db, zugriff.aendern, "fahrzeug", fz, {"notiz": "x"}, k)
    assert [e["aktion"] for e in _alle(db, "fahrzeug", fz)] == ["anlegen", "aendern"]


def test_abgelehnte_aenderung_ohne_eintrag(db):
    fz = fahrzeug(db)
    anzahl = len(_fachlich(db))
    with pytest.raises(UngueltigeDaten):
        eintrag(db, "tankung", fz, km=-5)
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.aendern, "fahrzeug", fz, {"antrieb": "dampf"}, kontext())
    assert len(_fachlich(db)) == anzahl


def test_zurueckgerollter_auftrag_ohne_eintrag_und_datensatz(db):
    def anlegen_und_abbrechen(v):
        zugriff.anlegen(v, "fahrzeug", grundwerte("fahrzeug"), kontext())
        zugriff.anlegen(v, "fahrzeug", grundwerte("fahrzeug"), kontext())
        raise RuntimeError("Abbruch nach dem Anlegen")

    with pytest.raises(RuntimeError):
        db.ausfuehren(anlegen_und_abbrechen).result(timeout=WARTEZEIT)
    assert rufe(db, zugriff.auflisten, "fahrzeug") == []
    assert _fachlich(db) == []


def test_einstellung_im_protokoll(db):
    rufe(db, zugriff.einstellung_setzen, "papierkorb_tage", 14, kontext())
    rufe(db, zugriff.einstellung_setzen, "papierkorb_tage", 21, kontext())
    eintraege = _alle(db, "einstellung", "papierkorb_tage")
    assert len(eintraege) == 2
    assert eintraege[1]["aktion"] == "aendern"
    assert eintraege[0]["aktion"] in ("anlegen", "aendern")


def test_berechtigung_im_protokoll(db):
    # Benutzer-ID im Format der HA-Benutzer-ID (AP3, F11); Wert erfunden.
    benutzer_q = "9b" * 16
    k = kontext(benutzer="admin-1")
    rufe(db, zugriff.berechtigung_setzen, benutzer_q, True, False, k)
    rufe(db, zugriff.berechtigung_setzen, benutzer_q, True, True, k)
    rufe(db, zugriff.berechtigung_entfernen, benutzer_q, k)
    eintraege = _alle(db, "berechtigung", benutzer_q)
    assert len(eintraege) == 3
    assert eintraege[1]["aktion"] == "aendern"
    assert eintraege[2]["aktion"] == "loeschen"
    assert all(e["benutzer"] == "admin-1" for e in eintraege)
    # Rechtewerte im Protokoll als true/false (AP3, AP1 N4).
    assert eintraege[0]["nachher"]["erfassen"] is True
    assert eintraege[0]["nachher"]["finanzdetails"] is False
    assert eintraege[1]["nachher"]["finanzdetails"] is True
    assert eintraege[2]["vorher"]["erfassen"] is True


# ------------------------------------------------------- Eintragen und Lesen
def test_eintragen_und_lesen(db):
    zeitpunkt = datetime(2030, 3, 1, 10, 0, tzinfo=MEZ)
    k = kontext(benutzer="benutzer-e", zeitpunkt=zeitpunkt)
    rufe(db, protokoll.eintragen, "import", "fahrzeug", "id-1", None, {"a": 1}, k)
    rufe(db, protokoll.eintragen, "aendern", "tankung", "id-2", {"km": 1}, {"km": 2}, k)
    rufe(db, protokoll.eintragen, "aendern", "fahrzeug", "id-3", {"b": 1}, {"b": 2}, k)
    alle = _fachlich(db)
    assert [e["eintrag_id"] for e in alle] == ["id-1", "id-2", "id-3"]
    assert [e["id"] for e in alle] == sorted(e["id"] for e in alle)
    assert alle[0]["nachher"] == {"a": 1}
    assert alle[1]["vorher"] == {"km": 1}
    assert als_utc(alle[2]["zeitpunkt"]) == zeitpunkt
    assert [e["eintrag_id"] for e in _alle(db, "fahrzeug")] == ["id-1", "id-3"]
    assert [e["eintrag_id"] for e in _alle(db, eintrag_id="id-2")] == ["id-2"]
    assert _alle(db, "fahrzeug", "id-2") == []


def test_eintragen_unbekannte_aktion(db):
    with pytest.raises(UngueltigeDaten):
        rufe(
            db, protokoll.eintragen, "lesen", "fahrzeug", "id-1", None, None, kontext()
        )


# ------------------------------------------------------------------ Schwärzen
def test_schwaerzen_leert_nur_diesen_datensatz(db):
    fz = fahrzeug(db, kennzeichen="QQ-GEHEIM 1")
    anderes = fahrzeug(db)
    rufe(db, zugriff.aendern, "fahrzeug", fz, {"notiz": "x"}, kontext())
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext())
    assert rufe(db, protokoll.schwaerzen, "fahrzeug", fz) == 3
    eintraege = _alle(db, "fahrzeug", fz)
    assert [e["aktion"] for e in eintraege] == ["anlegen", "aendern", "loeschen"]
    assert all(e["vorher"] is None and e["nachher"] is None for e in eintraege)
    assert _alle(db, "fahrzeug", anderes)[0]["nachher"]["id"] == anderes


def test_schwaerzen_ohne_eintraege(db):
    assert rufe(db, protokoll.schwaerzen, "fahrzeug", "gibt-es-nicht") == 0


# ---------------------------------------------------------------- Aufbewahrung
def _eintrag_am(db, zeitpunkt: datetime, eintrag_id: str) -> None:
    rufe(
        db,
        protokoll.eintragen,
        "aendern",
        "fahrzeug",
        eintrag_id,
        None,
        None,
        kontext(zeitpunkt=zeitpunkt),
    )


def _ids(db) -> list[str]:
    return [e["eintrag_id"] for e in _fachlich(db)]


def test_aufbewahrung_standard_24_monate(db):
    _eintrag_am(db, datetime(2030, 5, 14, 12, 0, tzinfo=UTC), "zu_alt")
    _eintrag_am(db, datetime(2030, 5, 16, 12, 0, tzinfo=UTC), "bleibt")
    jetzt = datetime(2032, 5, 15, 12, 0, tzinfo=UTC)
    # Die Migrationseinträge aller Schemaschritte vom 2030-03-01 sind ebenfalls zu alt.
    migrationen = len(_alle(db)) - len(_fachlich(db))
    assert migrationen >= 1
    assert rufe(db, protokoll.bereinigen, jetzt) == 1 + migrationen
    assert _ids(db) == ["bleibt"]
    assert _alle(db) == _fachlich(db)


def test_aufbewahrung_monatsletzter_wenn_tag_fehlt(db):
    _eintrag_am(db, datetime(2030, 2, 27, 12, 0, tzinfo=UTC), "zu_alt")
    _eintrag_am(db, datetime(2030, 2, 28, 13, 0, tzinfo=UTC), "bleibt")
    jetzt = datetime(2032, 2, 29, 12, 0, tzinfo=UTC)
    assert rufe(db, protokoll.bereinigen, jetzt) == 1
    assert _ids(db) == ["bleibt"]


def test_aufbewahrung_eingestellt(db):
    rufe(db, zugriff.einstellung_setzen, "protokoll_monate", 1, kontext())
    _eintrag_am(db, datetime(2030, 2, 27, 12, 0, tzinfo=UTC), "zu_alt")
    _eintrag_am(db, datetime(2030, 2, 28, 13, 0, tzinfo=UTC), "bleibt")
    _eintrag_am(db, datetime(2030, 3, 30, 12, 0, tzinfo=UTC), "neu")
    jetzt = datetime(2030, 3, 31, 12, 0, tzinfo=UTC)
    assert rufe(db, protokoll.bereinigen, jetzt) == 1
    assert "zu_alt" not in _ids(db)
    assert {"bleibt", "neu"} <= set(_ids(db))


def test_aufbewahrung_mit_anderer_zeitzone(db):
    _eintrag_am(db, datetime(2030, 5, 15, 12, 30, tzinfo=MEZ), "zu_alt")
    _eintrag_am(db, datetime(2030, 5, 15, 12, 30, tzinfo=UTC), "bleibt")
    jetzt = datetime(2032, 5, 15, 13, 0, tzinfo=MEZ)
    # Die Migrationseinträge aller Schemaschritte vom 2030-03-01 sind ebenfalls zu alt.
    migrationen = len(_alle(db)) - len(_fachlich(db))
    assert migrationen >= 1
    assert rufe(db, protokoll.bereinigen, jetzt) == 1 + migrationen
    assert _ids(db) == ["bleibt"]
    assert _alle(db) == _fachlich(db)


# ------------------------------------------------------ Log ohne Werte und Pfade
def test_log_ohne_werte_und_pfade(tmp_path, uhr, caplog):
    pfad = tmp_path / "ordner_auffaellig_7311" / "car_cost_pilot.db"
    caplog.set_level(logging.DEBUG)
    datenbank = Datenbank(pfad, uhr=uhr)
    datenbank.oeffnen()
    try:
        fz = fahrzeug(
            datenbank,
            kennzeichen="QQ-LOG 7311",
            fin="FINLOG7311",
            name="Wagen-Log-7311",
        )
        with pytest.raises(UngueltigeDaten):
            fahrzeug(datenbank, antrieb="log_antrieb_7311", name="Wagen-Log-7311")
        with pytest.raises(UngueltigeDaten):
            eintrag(datenbank, "tankung", fz, tags=["tag-log-7311", "tag-log-7311"])
        rufe(datenbank, papierkorb.loeschen, "fahrzeug", fz, kontext())
        rufe(datenbank, papierkorb.endgueltig_loeschen, "fahrzeug", fz, kontext())
    finally:
        datenbank.schliessen()
    text = caplog.text
    for verboten in ("7311", "QQ-LOG", "FINLOG", "Wagen-Log", str(tmp_path)):
        assert verboten not in text
