"""AP7a Teil B1: Aufbau des Pflichtfeld-Profils (`fahrzeug.pflichtfelder`).

Sollwerte: `docs/arbeitspakete/AP07a.md` B1. Das Profil steuert nur das Formular; der
Server prüft nur den Aufbau und nimmt Belege ohne die Felder weiter an (J1).
"""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.daten import zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten

from .hilfen import eintrag, fahrzeug, grundwerte, kontext, rufe

TANKUNG = ["anzeige_verbrauch", "kraftstoffsorte", "tags", "kommentar"]
KOSTEN = ["unterart", "km", "durchgefuehrt_von", "material", "bemerkung"]
ERLAUBT = {"tankung": TANKUNG, "kostenposten": KOSTEN, "wartung": KOSTEN}

GUELTIG = [
    {},
    {"tankung": []},
    {"kostenposten": []},
    {"wartung": []},
    {"tankung": ["anzeige_verbrauch"]},
    {"tankung": TANKUNG},
    {"kostenposten": KOSTEN},
    {"wartung": ["km"]},
    {"wartung": KOSTEN},
    {"tankung": ["tags"], "kostenposten": ["unterart"], "wartung": []},
]

UNGUELTIG = [
    # unbekanntes Feld, je Schlüssel
    {"tankung": ["km"]},
    {"tankung": ["gibt_es_nicht"]},
    {"kostenposten": ["kommentar"]},
    {"wartung": ["anzeige_verbrauch"]},
    # doppelt
    {"tankung": ["tags", "tags"]},
    {"kostenposten": ["km", "km"]},
    {"wartung": ["km", "material", "km"]},
    # falscher Typ des Werts
    {"tankung": "tags"},
    {"tankung": None},
    {"tankung": True},
    {"kostenposten": {"km": True}},
    {"wartung": 1},
    # falscher Typ der Einträge
    {"tankung": [1]},
    {"tankung": [None]},
    {"kostenposten": [["km"]]},
    {"wartung": [True]},
    # unbekannter Schlüssel
    {"km": True},
    {"ladung": []},
    {"tankung": [], "unbekannt": []},
    # falscher Typ des Profils
    [],
    ["tankung"],
    "tankung",
    None,
    1,
]


@pytest.mark.parametrize("profil", GUELTIG)
def test_b1_gueltiges_profil_wird_gespeichert(db, profil):
    fz = fahrzeug(db, pflichtfelder=profil)
    assert rufe(db, zugriff.lesen, "fahrzeug", fz, True)["pflichtfelder"] == profil


@pytest.mark.parametrize("profil", GUELTIG)
def test_b1_gueltiges_profil_beim_aendern(db, profil):
    fz = fahrzeug(db)
    rufe(db, zugriff.aendern, "fahrzeug", fz, {"pflichtfelder": profil}, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz, True)["pflichtfelder"] == profil


@pytest.mark.parametrize("profil", UNGUELTIG)
def test_b1_ungueltiges_profil_beim_anlegen(db, profil):
    with pytest.raises(UngueltigeDaten) as fehler:
        fahrzeug(db, pflichtfelder=profil)
    assert fehler.value.spalte == "pflichtfelder"
    assert rufe(db, zugriff.auflisten, "fahrzeug") == []


@pytest.mark.parametrize("profil", UNGUELTIG)
def test_b1_ungueltiges_profil_beim_aendern(db, profil):
    fz = fahrzeug(db, pflichtfelder={"tankung": ["kommentar"]})
    with pytest.raises(UngueltigeDaten) as fehler:
        rufe(db, zugriff.aendern, "fahrzeug", fz, {"pflichtfelder": profil}, kontext())
    assert fehler.value.spalte == "pflichtfelder"
    gespeichert = rufe(db, zugriff.lesen, "fahrzeug", fz, True)["pflichtfelder"]
    assert gespeichert == {"tankung": ["kommentar"]}


@pytest.mark.parametrize("schluessel", sorted(ERLAUBT))
def test_b1_jedes_erlaubte_feld_einzeln(db, schluessel):
    for feld in ERLAUBT[schluessel]:
        fz = fahrzeug(db, pflichtfelder={schluessel: [feld]})
        gespeichert = rufe(db, zugriff.lesen, "fahrzeug", fz, True)["pflichtfelder"]
        assert gespeichert == {schluessel: [feld]}


def test_b1_beleg_ohne_pflichtfeld_wird_angenommen(db):
    """J1: Der Server nimmt Belege mit Lücken an, auch wenn das Profil sie verlangt."""
    profil = {
        "tankung": TANKUNG,
        "kostenposten": KOSTEN,
        "wartung": KOSTEN,
    }
    fz = fahrzeug(db, pflichtfelder=profil)
    rufe(db, zugriff.anlegen, "besitz", grundwerte("besitz", fz), kontext())
    tankung = eintrag(db, "tankung", fz)
    posten = eintrag(db, "kostenposten", fz, kategorie="wartung")
    for tabelle, kennung in (("tankung", tankung), ("kostenposten", posten)):
        assert rufe(db, zugriff.lesen, tabelle, kennung, True)["id"] == kennung
    assert rufe(db, zugriff.lesen, "fahrzeug", fz, True)["pflichtfelder"] == profil
