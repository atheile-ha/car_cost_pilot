"""AP4 `kern/daten/diagnose.py`: technischer Zustand ohne Pfade und Inhalte (G6).

Der genaue Aufbau der Diagnose wird mit dem Adapter geprüft (`tests/ha/test_diagnose.py`).
"""

from __future__ import annotations

import json
import logging

from custom_components.car_cost_pilot.kern.daten import diagnose, papierkorb

from .hilfen import eintrag, fahrzeug, kontext, rufe

AUFFAELLIG = [
    "NAME-KERN-AUFF-1",
    "NOTIZ-KERN-AUFF-2",
    "BEMERKUNG-KERN-AUFF-3",
    "KOMMENTAR-KERN-AUFF-4",
    "ef" * 16,
    "8765432",
]


def _zustand(db, pfad):
    return rufe(db, diagnose.zustand, pfad)


def test_zustand_ohne_pfad_und_inhalte(db, db_pfad, caplog):
    caplog.set_level(logging.DEBUG)
    k = kontext(benutzer="ef" * 16)
    fz = fahrzeug(db, k, name="NAME-KERN-AUFF-1", notiz="NOTIZ-KERN-AUFF-2")
    eintrag(
        db,
        "kostenposten",
        fz,
        k,
        bemerkung="BEMERKUNG-KERN-AUFF-3",
        betrag_cent=8_765_432,
    )
    eintrag(db, "tankung", fz, k, kommentar="KOMMENTAR-KERN-AUFF-4")
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, k)
    ergebnis = _zustand(db, db_pfad)
    text = json.dumps(ergebnis, ensure_ascii=False, default=str)
    for wert in AUFFAELLIG:
        assert wert not in text, wert
    assert fz not in text
    assert str(db_pfad.parent) not in text
    assert db_pfad.name not in text
    for wert in AUFFAELLIG:
        assert wert not in caplog.text
    assert str(db_pfad) not in caplog.text


def test_zustand_aendert_nichts(db, db_pfad):
    fahrzeug(db)
    dateien = sorted(p.name for p in db_pfad.parent.iterdir())
    vorher = rufe(db, _protokoll_anzahl)
    _zustand(db, db_pfad)
    assert sorted(p.name for p in db_pfad.parent.iterdir()) == dateien
    assert rufe(db, _protokoll_anzahl) == vorher


def _protokoll_anzahl(v) -> int:
    return v.execute("SELECT count(*) FROM protokoll").fetchone()[0]


def test_zustand_mit_leerer_datenbank(db, db_pfad):
    ergebnis = _zustand(db, db_pfad)
    assert isinstance(ergebnis, dict)
    json.dumps(ergebnis, default=str)
