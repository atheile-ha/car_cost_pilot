"""AP4 `kern/daten/regelbuchung.py`: Kostenposten aus Regeln (R10, G4).

Sollwerte aus `02-rechenregeln.md` R10, `AP02.md` (Beispiel Tag 31) und `AP04.md`.
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, date, datetime

import pytest

from custom_components.car_cost_pilot.kern.daten import (
    papierkorb,
    protokoll,
    regelbuchung,
    zugriff,
)
from custom_components.car_cost_pilot.kern.daten.fehler import NichtGefunden
from custom_components.car_cost_pilot.kern.rechnen.typen import (
    RechenFehler,
    UngueltigeEingabe,
)

from .hilfen import fahrzeug, kontext, rufe

HEUTE = date(2030, 4, 15)
JETZT = datetime(2030, 4, 15, 1, 23, tzinfo=UTC)


def k_regel(zeitpunkt: datetime = JETZT) -> zugriff.Kontext:
    return zugriff.Kontext(benutzer=None, zeitpunkt=zeitpunkt, quelle="regel")


def regel(db, fz=None, **abweichungen) -> str:
    werte = {
        "fahrzeug_id": fz or fahrzeug(db),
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
    return rufe(db, zugriff.anlegen, "regel", werte, kontext())


def buchen(db, regel_id, heute=HEUTE, zeitpunkt=JETZT) -> int:
    return rufe(db, regelbuchung.regel_buchen, regel_id, heute, k_regel(zeitpunkt))


def posten(db, regel_id=None, mit_geloeschten=False) -> list[dict]:
    alle = rufe(db, zugriff.auflisten, "kostenposten", mit_geloeschten=mit_geloeschten)
    return [p for p in alle if regel_id is None or p["regel_id"] == regel_id]


def termine(db, regel_id=None, mit_geloeschten=False) -> list[str]:
    return [p["datum"] for p in posten(db, regel_id, mit_geloeschten)]


def erzeugt_bis(db, regel_id):
    return rufe(db, zugriff.lesen, "regel", regel_id)["erzeugt_bis"]


def protokoll_anzahl(db) -> int:
    return len(rufe(db, protokoll.lesen))


# ------------------------------------------------------------------- Sollwerte
def test_beispiel_tag_31_monatlich(db):
    """Start 31.01.2030, Tag 31, monatlich, heute 15.04.2030 → 31.01., 28.02., 31.03."""
    fz = fahrzeug(db)
    r = regel(db, fz)
    assert buchen(db, r) == 3
    ergebnis = posten(db)
    assert [
        (
            p["datum"],
            p["betrag_cent"],
            p["leistung_von"],
            p["leistung_bis"],
            p["status"],
            p["regel_id"],
            p["regel_faellig_am"],
        )
        for p in ergebnis
    ] == [
        ("2030-01-31", 5000, "2030-01-31", "2030-02-27", "gebucht", r, "2030-01-31"),
        ("2030-02-28", 5000, "2030-02-28", "2030-03-30", "gebucht", r, "2030-02-28"),
        ("2030-03-31", 5500, "2030-03-31", "2030-04-29", "gebucht", r, "2030-03-31"),
    ]
    assert erzeugt_bis(db, r) == "2030-03-31"


def test_spalten_der_posten_aus_der_regel(db):
    fz = fahrzeug(db)
    r = regel(db, fz)
    buchen(db, r)
    for p in posten(db):
        assert p["fahrzeug_id"] == fz
        assert p["kategorie"] == "versicherung"
        assert p["unterart"] == "haftpflicht"
        assert p["bezeichnung"] == "Kfz-Haftpflicht Beispiel"
        assert p["quelle"] == "regel"
        assert p["erstellt_von"] is None
        assert datetime.fromisoformat(p["erstellt_am"]) == JETZT
        # Übrige Spalten leer bzw. Standardwert.
        for spalte in (
            "positionen",
            "km",
            "durchgefuehrt_von",
            "material",
            "bemerkung",
            "geloescht_am",
        ):
            assert p[spalte] is None, spalte
        assert p["tags"] == []


def test_ohne_leistungszeitraum_leer(db):
    r = regel(db, leistungszeitraum=0)
    buchen(db, r)
    for p in posten(db):
        assert p["leistung_von"] is None
        assert p["leistung_bis"] is None


def test_zur_bestaetigung_offen(db):
    r = regel(db, modus="bestaetigung")
    assert buchen(db, r) == 3
    assert [p["status"] for p in posten(db)] == ["offen"] * 3


def test_ohne_unterart(db):
    r = regel(db, unterart=None)
    buchen(db, r)
    assert {p["unterart"] for p in posten(db)} == {None}


def test_termin_heute_wird_gebucht(db):
    r = regel(db)
    assert buchen(db, r, heute=date(2030, 3, 31)) == 3
    assert erzeugt_bis(db, r) == "2030-03-31"


def test_jaehrlich_mit_betragshistorie(db):
    r = regel(
        db,
        start="2030-01-01",
        faelligkeitstag=1,
        intervall_monate=12,
        betraege=[
            {"ab": "2030-01-01", "betrag_cent": 30000},
            {"ab": "2031-01-01", "betrag_cent": 32000},
        ],
    )
    assert buchen(db, r, heute=date(2032, 6, 30)) == 3
    assert [(p["datum"], p["betrag_cent"]) for p in posten(db)] == [
        ("2030-01-01", 30000),
        ("2031-01-01", 32000),
        ("2032-01-01", 32000),
    ]
    assert [(p["leistung_von"], p["leistung_bis"]) for p in posten(db)][0] == (
        "2030-01-01",
        "2030-12-31",
    )


# ------------------------------------------------------- wiederholte Buchung
def test_zweiter_lauf_am_selben_tag_ohne_wirkung(db):
    r = regel(db)
    buchen(db, r)
    vorher_posten = posten(db)
    vorher_regel = rufe(db, zugriff.lesen, "regel", r)
    vorher_protokoll = protokoll_anzahl(db)
    assert buchen(db, r, zeitpunkt=datetime(2030, 4, 15, 9, 0, tzinfo=UTC)) == 0
    assert posten(db) == vorher_posten
    assert rufe(db, zugriff.lesen, "regel", r) == vorher_regel
    assert protokoll_anzahl(db) == vorher_protokoll


def test_spaeterer_lauf_bucht_nur_neue_termine(db):
    r = regel(db)
    buchen(db, r)
    assert buchen(db, r, heute=date(2030, 5, 1)) == 1
    assert termine(db) == ["2030-01-31", "2030-02-28", "2030-03-31", "2030-04-30"]
    assert erzeugt_bis(db, r) == "2030-04-30"


def test_protokoll_der_buchung(db):
    r = regel(db)
    vorher = protokoll_anzahl(db)
    buchen(db, r)
    eintraege = rufe(db, protokoll.lesen)[vorher:]
    anlegen = [e for e in eintraege if e["aktion"] == "anlegen"]
    aendern = [e for e in eintraege if e["aktion"] == "aendern"]
    assert len(eintraege) == 4
    assert len(anlegen) == 3
    assert {e["tabelle"] for e in anlegen} == {"kostenposten"}
    assert sorted(e["eintrag_id"] for e in anlegen) == sorted(
        p["id"] for p in posten(db)
    )
    for e in anlegen:
        assert e["benutzer"] is None
        assert e["nachher"]["quelle"] == "regel"
    assert len(aendern) == 1
    assert aendern[0]["tabelle"] == "regel"
    assert aendern[0]["eintrag_id"] == r
    assert aendern[0]["benutzer"] is None
    assert aendern[0]["vorher"]["erzeugt_bis"] is None
    assert aendern[0]["nachher"]["erzeugt_bis"] == "2030-03-31"
    assert datetime.fromisoformat(aendern[0]["zeitpunkt"]) == JETZT


# ------------------------------------------------------- Papierkorb und Import
def test_posten_im_papierkorb_wird_nicht_erneut_angelegt(db):
    r = regel(db)
    buchen(db, r)
    februar = posten(db)[1]["id"]
    rufe(db, papierkorb.loeschen, "kostenposten", februar, kontext())
    rufe(db, zugriff.aendern, "regel", r, {"erzeugt_bis": None}, kontext())
    assert buchen(db, r) == 0
    assert termine(db) == ["2030-01-31", "2030-03-31"]
    assert termine(db, mit_geloeschten=True) == [
        "2030-01-31",
        "2030-02-28",
        "2030-03-31",
    ]


def test_endgueltig_geloeschter_posten_wird_nicht_erneut_angelegt(db):
    r = regel(db)
    buchen(db, r)
    februar = posten(db)[1]["id"]
    rufe(db, papierkorb.loeschen, "kostenposten", februar, kontext())
    rufe(db, papierkorb.endgueltig_loeschen, "kostenposten", februar, kontext())
    assert buchen(db, r, heute=date(2030, 4, 20)) == 0
    assert termine(db, mit_geloeschten=True) == ["2030-01-31", "2030-03-31"]


def test_vorhandener_posten_aus_import_wird_nicht_doppelt_angelegt(db):
    fz = fahrzeug(db)
    r = regel(db, fz)
    importiert = rufe(
        db,
        zugriff.anlegen,
        "kostenposten",
        {
            "fahrzeug_id": fz,
            "datum": "2030-02-27",
            "kategorie": "versicherung",
            "bezeichnung": "Haftpflicht Februar (Import)",
            "betrag_cent": 4999,
            "regel_id": r,
            "regel_faellig_am": "2030-02-28",
        },
        kontext(quelle="import"),
    )
    assert buchen(db, r) == 2
    ergebnis = posten(db)
    assert [p["regel_faellig_am"] for p in ergebnis] == [
        "2030-01-31",
        "2030-02-28",
        "2030-03-31",
    ]
    vorhanden = rufe(db, zugriff.lesen, "kostenposten", importiert)
    assert vorhanden["betrag_cent"] == 4999
    assert vorhanden["datum"] == "2030-02-27"


def test_alle_termine_vorhanden_setzt_trotzdem_erzeugt_bis(db):
    fz = fahrzeug(db)
    r = regel(db, fz, start="2030-03-31")
    rufe(
        db,
        zugriff.anlegen,
        "kostenposten",
        {
            "fahrzeug_id": fz,
            "datum": "2030-03-31",
            "kategorie": "versicherung",
            "bezeichnung": "Haftpflicht März (Import)",
            "betrag_cent": 5500,
            "regel_id": r,
            "regel_faellig_am": "2030-03-31",
        },
        kontext(quelle="import"),
    )
    vorher = protokoll_anzahl(db)
    assert buchen(db, r) == 0
    assert erzeugt_bis(db, r) == "2030-03-31"
    assert protokoll_anzahl(db) == vorher + 1


def test_erzeugt_bis_nach_allen_terminen_bleibt(db):
    r = regel(db)
    rufe(db, zugriff.aendern, "regel", r, {"erzeugt_bis": "2030-12-31"}, kontext())
    vorher = protokoll_anzahl(db)
    assert buchen(db, r) == 0
    assert posten(db) == []
    assert erzeugt_bis(db, r) == "2030-12-31"
    assert protokoll_anzahl(db) == vorher


# --------------------------------------------------------- Start und Ende
def test_start_in_der_zukunft(db):
    r = regel(db, start="2030-05-01", faelligkeitstag=1)
    vorher = protokoll_anzahl(db)
    assert buchen(db, r) == 0
    assert posten(db) == []
    assert erzeugt_bis(db, r) is None
    assert protokoll_anzahl(db) == vorher


def test_ende_in_der_vergangenheit(db):
    r = regel(db, ende="2030-02-15")
    assert buchen(db, r) == 1
    assert termine(db) == ["2030-01-31"]
    assert erzeugt_bis(db, r) == "2030-01-31"
    assert buchen(db, r, heute=date(2030, 12, 31)) == 0
    assert termine(db) == ["2030-01-31"]


def test_ende_vor_dem_ersten_termin(db):
    r = regel(db, ende="2030-01-30")
    assert buchen(db, r) == 0
    assert erzeugt_bis(db, r) is None


def test_vorverlegter_start_bucht_nicht_nach(db):
    r = regel(db, start="2030-03-01", faelligkeitstag=1)
    assert buchen(db, r) == 2
    assert erzeugt_bis(db, r) == "2030-04-01"
    rufe(db, zugriff.aendern, "regel", r, {"start": "2030-01-01"}, kontext())
    assert buchen(db, r) == 0
    assert termine(db) == ["2030-03-01", "2030-04-01"]


def test_erzeugt_bis_leeren_bucht_nach_ohne_doppelte(db):
    r = regel(db, start="2030-03-01", faelligkeitstag=1)
    buchen(db, r)
    rufe(db, zugriff.aendern, "regel", r, {"start": "2030-01-01"}, kontext())
    rufe(db, zugriff.aendern, "regel", r, {"erzeugt_bis": None}, kontext())
    assert buchen(db, r) == 2
    assert termine(db) == ["2030-01-01", "2030-02-01", "2030-03-01", "2030-04-01"]
    assert erzeugt_bis(db, r) == "2030-04-01"


def test_erzeugt_bis_leeren_nach_endgueltigem_loeschen_bucht_wieder(db):
    """Ohne Merker und ohne Posten gibt es nichts, was den Termin ausschließt."""
    r = regel(db)
    buchen(db, r)
    februar = posten(db)[1]["id"]
    rufe(db, papierkorb.loeschen, "kostenposten", februar, kontext())
    rufe(db, papierkorb.endgueltig_loeschen, "kostenposten", februar, kontext())
    rufe(db, zugriff.aendern, "regel", r, {"erzeugt_bis": None}, kontext())
    assert buchen(db, r) == 1
    assert termine(db) == ["2030-01-31", "2030-02-28", "2030-03-31"]


def test_zwei_regeln_mit_gleichem_termin(db):
    fz = fahrzeug(db)
    erste = regel(db, fz)
    zweite = regel(db, fz, bezeichnung="Kasko Beispiel")
    assert buchen(db, erste) == 3
    assert buchen(db, zweite) == 3
    assert termine(db, erste) == termine(db, zweite)


# ------------------------------------------------------------- Fehlerfälle
def test_unbekannte_regel(db):
    with pytest.raises(NichtGefunden):
        buchen(db, "00000000-0000-4000-8000-000000000000")


def test_regel_im_papierkorb(db):
    r = regel(db)
    rufe(db, papierkorb.loeschen, "regel", r, kontext())
    with pytest.raises(NichtGefunden):
        buchen(db, r)


def _roh_aendern(db, sql: str, parameter) -> None:
    def auftrag(v):
        v.execute(sql, parameter)

    db.ausfuehren(auftrag).result(timeout=10)


@pytest.mark.parametrize(
    "betraege",
    [
        "[]",
        '[{"ab": "WERT-AUFFAELLIG-99", "betrag_cent": 7777}]',
    ],
)
def test_ungueltige_regel_ohne_teilaenderung(db, betraege, caplog):
    caplog.set_level(logging.DEBUG)
    r = regel(db)
    _roh_aendern(db, "UPDATE regel SET betraege = ? WHERE id = ?", (betraege, r))
    vorher = protokoll_anzahl(db)
    with pytest.raises(RechenFehler) as fehler:
        buchen(db, r)
    assert isinstance(fehler.value, UngueltigeEingabe)
    assert posten(db) == []
    assert erzeugt_bis(db, r) is None
    assert protokoll_anzahl(db) == vorher
    assert "WERT-AUFFAELLIG-99" not in caplog.text
    assert "7777" not in caplog.text


# ------------------------------------------------------------- aktive Regeln
def test_aktive_regeln_ohne_papierkorb_in_reihenfolge(db):
    fz = fahrzeug(db)
    spaet = regel(db, fz, start="2030-06-30")
    frueh = regel(db, fz, start="2030-01-31")
    mitte = regel(db, fz, start="2030-03-31")
    weg = regel(db, fz, start="2030-02-28")
    rufe(db, papierkorb.loeschen, "regel", weg, kontext())
    anderes = fahrzeug(db)
    vom_geloeschten = regel(db, anderes, start="2030-01-01")
    rufe(db, papierkorb.loeschen, "fahrzeug", anderes, kontext())
    ergebnis = rufe(db, regelbuchung.aktive_regeln)
    assert ergebnis == [frueh, mitte, spaet]
    assert vom_geloeschten not in ergebnis


def test_aktive_regeln_gleicher_start_nach_id(db):
    fz = fahrzeug(db)
    ids = [regel(db, fz) for _ in range(4)]
    assert rufe(db, regelbuchung.aktive_regeln) == sorted(ids)


def test_aktive_regeln_wie_auflisten(db):
    fz = fahrzeug(db)
    for start in ("2030-05-31", "2030-01-31", "2030-01-31", "2030-02-28"):
        regel(db, fz, start=start)
    erwartet = [z["id"] for z in rufe(db, zugriff.auflisten, "regel")]
    assert rufe(db, regelbuchung.aktive_regeln) == erwartet


def test_aktive_regeln_leer(db):
    assert rufe(db, regelbuchung.aktive_regeln) == []


# ----------------------------------------------------------------------- Last
def _lastregeln(db) -> list[str]:
    fz = fahrzeug(db)
    return [
        regel(
            db,
            fz,
            start="2025-01-01",
            faelligkeitstag=1,
            betraege=[{"ab": "2025-01-01", "betrag_cent": 1000 + nummer}],
        )
        for nummer in range(20)
    ]


def _lauf(db, heute) -> int:
    summe = 0
    for regel_id in rufe(db, regelbuchung.aktive_regeln):
        summe += buchen(db, regel_id, heute=heute)
    return summe


def test_last_nachholen_und_lauf_ohne_neue_termine(db):
    _lastregeln(db)
    heute = date(2029, 12, 15)
    beginn = time.perf_counter()
    assert _lauf(db, heute) == 20 * 60
    assert time.perf_counter() - beginn < 2
    beginn = time.perf_counter()
    assert _lauf(db, heute) == 0
    assert time.perf_counter() - beginn < 0.2


# ------------------------------------------------------------------ Log
def test_regelbuchung_schreibt_keine_werte_ins_log(db, caplog):
    caplog.set_level(logging.DEBUG)
    r = regel(db, bezeichnung="BEZEICHNUNG-AUFFAELLIG-42")
    buchen(db, r)
    rufe(db, regelbuchung.aktive_regeln)
    assert "BEZEICHNUNG-AUFFAELLIG-42" not in caplog.text
    assert "5500" not in caplog.text
