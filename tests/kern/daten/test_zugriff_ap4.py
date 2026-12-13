"""AP4 Teil C: `regel.erzeugt_bis` über den Zugriff anlegen, ändern und lesen (G4)."""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.daten import protokoll, zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten

from .hilfen import eintrag, kontext, rufe


def test_erzeugt_bis_anlegen_und_lesen(db):
    rid = eintrag(db, "regel", erzeugt_bis="2030-03-31")
    assert rufe(db, zugriff.lesen, "regel", rid)["erzeugt_bis"] == "2030-03-31"


def test_erzeugt_bis_standardmaessig_leer(db):
    rid = eintrag(db, "regel")
    assert rufe(db, zugriff.lesen, "regel", rid)["erzeugt_bis"] is None


def test_erzeugt_bis_aendern_und_leeren(db):
    rid = eintrag(db, "regel")
    rufe(db, zugriff.aendern, "regel", rid, {"erzeugt_bis": "2030-04-30"}, kontext())
    assert rufe(db, zugriff.lesen, "regel", rid)["erzeugt_bis"] == "2030-04-30"
    rufe(db, zugriff.aendern, "regel", rid, {"erzeugt_bis": None}, kontext())
    assert rufe(db, zugriff.lesen, "regel", rid)["erzeugt_bis"] is None


def test_erzeugt_bis_in_der_liste(db):
    rid = eintrag(db, "regel", erzeugt_bis="2030-01-01")
    (zeile,) = rufe(db, zugriff.auflisten, "regel")
    assert zeile["id"] == rid
    assert zeile["erzeugt_bis"] == "2030-01-01"


@pytest.mark.parametrize("wert", ["2030-02-30", "", "2030-1-5"])
def test_erzeugt_bis_ungueltig_als_ungueltige_daten(db, wert):
    rid = eintrag(db, "regel")
    with pytest.raises(UngueltigeDaten) as fehler:
        rufe(db, zugriff.aendern, "regel", rid, {"erzeugt_bis": wert}, kontext())
    assert wert == "" or wert not in str(fehler.value)
    assert rufe(db, zugriff.lesen, "regel", rid)["erzeugt_bis"] is None


def test_erzeugt_bis_im_protokoll(db):
    rid = eintrag(db, "regel")
    rufe(db, zugriff.aendern, "regel", rid, {"erzeugt_bis": "2030-04-30"}, kontext())
    letzter = rufe(db, protokoll.lesen, "regel", rid)[-1]
    assert letzter["aktion"] == "aendern"
    assert letzter["vorher"]["erzeugt_bis"] is None
    assert letzter["nachher"]["erzeugt_bis"] == "2030-04-30"
