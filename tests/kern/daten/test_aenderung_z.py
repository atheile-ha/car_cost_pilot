"""AP2 Teil B: Schema-Nachtrag Änderung Z in der Datenbankschicht.

Grundlage: Datenmodell v0.3, Schema 1 mit Änderung Z und AP02 Teil B. Neue Spalten der
Ladung (`wh_soc`, `akku_netto_wh`, `energie_quelle`), Wegfall von `fahrzeug.eco_coach`,
`wh_soc` nur bei Ladungen der Lade-Integration. Alle Werte sind erfunden.
"""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.daten import zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten

from .hilfen import ELEKTRO, eintrag, fahrzeug, grundwerte, kontext, rufe

INTEGRATION = {
    "herkunft": "integration",
    "quelle_domain": "lade_beispiel",
    "session_id": "sitzung-z-0001",
    "revision": 1,
}


def _integrationsladung(db, fz=None, **abweichungen):
    werte = {**INTEGRATION, **abweichungen}
    if fz is None:
        return eintrag(db, "ladung", _fahrzeug=ELEKTRO, **werte)
    return eintrag(db, "ladung", fz, **werte)


# ------------------------------------------------------------- Neue Spalten
def test_neue_ladungsspalten_anlegen_und_lesen(db):
    ladung = _integrationsladung(
        db, wh_soc=27_456, akku_netto_wh=58_000, energie_quelle="gemessen"
    )
    gelesen = rufe(db, zugriff.lesen, "ladung", ladung)
    assert gelesen["wh_soc"] == 27_456
    assert gelesen["akku_netto_wh"] == 58_000
    assert gelesen["energie_quelle"] == "gemessen"


def test_neue_ladungsspalten_standardmaessig_leer(db):
    ladung = eintrag(db, "ladung")
    gelesen = rufe(db, zugriff.lesen, "ladung", ladung)
    assert gelesen["wh_soc"] is None
    assert gelesen["akku_netto_wh"] is None
    assert gelesen["energie_quelle"] is None


def test_neue_ladungsspalten_aendern(db):
    ladung = _integrationsladung(
        db, wh_soc=10_000, akku_netto_wh=58_000, energie_quelle="gemessen"
    )
    rufe(
        db,
        zugriff.aendern,
        "ladung",
        ladung,
        {"wh_soc": 0, "akku_netto_wh": 57_500, "energie_quelle": "berechnet"},
        kontext(),
    )
    gelesen = rufe(db, zugriff.lesen, "ladung", ladung)
    assert gelesen["wh_soc"] == 0
    assert gelesen["akku_netto_wh"] == 57_500
    assert gelesen["energie_quelle"] == "berechnet"


@pytest.mark.parametrize("quelle", ["gemessen", "manuell", "berechnet"])
def test_energie_quelle_bei_manueller_ladung(db, quelle):
    ladung = eintrag(db, "ladung", energie_quelle=quelle, akku_netto_wh=12_000)
    gelesen = rufe(db, zugriff.lesen, "ladung", ladung)
    assert gelesen["energie_quelle"] == quelle
    assert gelesen["akku_netto_wh"] == 12_000


@pytest.mark.parametrize(
    ("spalte", "wert"),
    [
        ("wh_soc", -1),
        ("akku_netto_wh", 0),
        ("energie_quelle", "geschaetzt"),
    ],
)
def test_neue_ladungsspalten_wertebereich_als_ungueltige_daten(db, spalte, wert):
    fz = fahrzeug(db, **ELEKTRO)
    with pytest.raises(UngueltigeDaten):
        _integrationsladung(db, fz, **{spalte: wert})
    assert rufe(db, zugriff.auflisten, "ladung", fahrzeug_id=fz) == []


# -------------------------------------------------- wh_soc nur bei Integration
def test_wh_soc_bei_manueller_ladung_abgelehnt(db):
    fz = fahrzeug(db, **ELEKTRO)
    with pytest.raises(UngueltigeDaten) as fehler:
        eintrag(db, "ladung", fz, wh_soc=27_456)
    assert "wh_soc" in str(fehler.value)
    assert "27456" not in str(fehler.value)
    assert rufe(db, zugriff.auflisten, "ladung", fahrzeug_id=fz) == []


@pytest.mark.parametrize("wert", [0, 27_456])
def test_wh_soc_bei_integrationsladung_angenommen(db, wert):
    ladung = _integrationsladung(db, wh_soc=wert)
    assert rufe(db, zugriff.lesen, "ladung", ladung)["wh_soc"] == wert


def test_manuelle_ladung_ohne_wh_soc_angenommen(db):
    ladung = eintrag(db, "ladung", wh_soc=None)
    assert rufe(db, zugriff.lesen, "ladung", ladung)["wh_soc"] is None


def test_wh_soc_nachtraeglich_bei_manueller_ladung_abgelehnt(db):
    ladung = eintrag(db, "ladung")
    vorher = rufe(db, zugriff.lesen, "ladung", ladung)
    with pytest.raises(UngueltigeDaten) as fehler:
        rufe(db, zugriff.aendern, "ladung", ladung, {"wh_soc": 1000}, kontext())
    assert "wh_soc" in str(fehler.value)
    assert rufe(db, zugriff.lesen, "ladung", ladung) == vorher


def test_herkunft_auf_manuell_mit_wh_soc_abgelehnt(db):
    """Die Regel gilt auch, wenn nur die Herkunft geändert wird (gespeichertes wh_soc)."""
    ladung = _integrationsladung(db, wh_soc=5000)
    vorher = rufe(db, zugriff.lesen, "ladung", ladung)
    with pytest.raises(UngueltigeDaten) as fehler:
        rufe(
            db,
            zugriff.aendern,
            "ladung",
            ladung,
            {"herkunft": "manuell"},
            kontext(),
        )
    assert "wh_soc" in str(fehler.value)
    assert rufe(db, zugriff.lesen, "ladung", ladung) == vorher


def test_herkunft_auf_manuell_mit_geleertem_wh_soc_erlaubt(db):
    ladung = _integrationsladung(db, wh_soc=5000)
    rufe(
        db,
        zugriff.aendern,
        "ladung",
        ladung,
        {"herkunft": "manuell", "wh_soc": None},
        kontext(),
    )
    gelesen = rufe(db, zugriff.lesen, "ladung", ladung)
    assert gelesen["herkunft"] == "manuell"
    assert gelesen["wh_soc"] is None


def test_wh_soc_bei_integrationsladung_aendern(db):
    ladung = _integrationsladung(db, wh_soc=5000)
    rufe(db, zugriff.aendern, "ladung", ladung, {"wh_soc": 6000}, kontext())
    assert rufe(db, zugriff.lesen, "ladung", ladung)["wh_soc"] == 6000


# ------------------------------------------------------- Kein eco_coach mehr
def test_eco_coach_beim_anlegen_abgelehnt(db):
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.anlegen,
            "fahrzeug",
            grundwerte("fahrzeug", eco_coach=1),
            kontext(),
        )
    assert rufe(db, zugriff.auflisten, "fahrzeug") == []


def test_eco_coach_beim_aendern_abgelehnt(db):
    fz = fahrzeug(db)
    vorher = rufe(db, zugriff.lesen, "fahrzeug", fz)
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.aendern, "fahrzeug", fz, {"eco_coach": 0}, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz) == vorher


def test_gelesenes_fahrzeug_ohne_eco_coach(db):
    fz = fahrzeug(db)
    assert "eco_coach" not in rufe(db, zugriff.lesen, "fahrzeug", fz)


def test_gelesene_ladung_mit_neuen_spalten(db):
    ladung = eintrag(db, "ladung")
    gelesen = rufe(db, zugriff.lesen, "ladung", ladung)
    assert {"wh_soc", "akku_netto_wh", "energie_quelle"} <= set(gelesen)


def test_eco_coach_historie_im_bordcomputer_bleibt(db):
    """Unverändert: Eco-Coach-Monatswerte bleiben als Historie erfassbar."""
    fz = fahrzeug(db)
    eintrag(
        db,
        "bordcomputer",
        fz,
        art="eco_coach",
        datum="2030-03-01",
        km=None,
        verbrauch="5.8",
        einheit="l_100km",
        drive_score="77",
    )
    with pytest.raises(UngueltigeDaten):
        eintrag(
            db,
            "bordcomputer",
            fz,
            art="eco_coach",
            datum="2030-03-01",
            km=None,
            verbrauch="5.9",
            einheit="l_100km",
        )
