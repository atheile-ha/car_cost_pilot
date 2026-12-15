"""AP5 Teil D: eingeplante Befunde in der Datenschicht (D1–D6)."""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb, zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten

from .hilfen import ELEKTRO, PHEV, eintrag, fahrzeug, grundwerte, kontext, rufe


def _anlegen(db, tabelle: str, fz: str | None = None, **werte) -> str:
    return rufe(
        db, zugriff.anlegen, tabelle, grundwerte(tabelle, fz, **werte), kontext()
    )


def _aendern(db, tabelle: str, kennung: str, werte: dict) -> None:
    rufe(db, zugriff.aendern, tabelle, kennung, werte, kontext())


def _loeschen(db, tabelle: str, kennung: str) -> None:
    rufe(db, papierkorb.loeschen, tabelle, kennung, kontext())


def _wiederherstellen(db, tabelle: str, kennung: str) -> None:
    rufe(db, papierkorb.wiederherstellen, tabelle, kennung, kontext())


def _lesen(db, tabelle: str, kennung: str) -> dict:
    return rufe(db, zugriff.lesen, tabelle, kennung, True)


def _abgelehnt(spalte: str, aufruf, *args, **kwargs) -> None:
    with pytest.raises(UngueltigeDaten) as fehler:
        aufruf(*args, **kwargs)
    assert spalte in str(fehler.value)


# ------------------------------------------------- D1: nicht serialisierbare Werte
def _ringschluss() -> dict:
    ring: dict = {}
    ring["selbst"] = ring
    return ring


@pytest.mark.parametrize(
    "wert",
    [{"km": {1, 2}}, {"km": object()}, _ringschluss(), {(1, 2): True}],
    ids=["menge", "objekt", "ringschluss", "schluessel"],
)
def test_d1_nicht_serialisierbar(db, wert):
    fz = fahrzeug(db)
    _abgelehnt("pflichtfelder", fahrzeug, db, pflichtfelder=wert)
    _abgelehnt("pflichtfelder", _aendern, db, "fahrzeug", fz, {"pflichtfelder": wert})
    assert _lesen(db, "fahrzeug", fz)["pflichtfelder"] == {}


def test_d1_einstellung(db):
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.einstellung_setzen, "auswahl_tags", _ringschluss(), kontext())
    assert rufe(db, zugriff.einstellung_lesen, "auswahl_tags") is None


def test_d1_serialisierbar_wird_angenommen(db):
    profil = {"tankung": ["kommentar"], "wartung": ["km"]}
    fz = fahrzeug(db, pflichtfelder=profil)
    assert _lesen(db, "fahrzeug", fz)["pflichtfelder"] == profil


# --------------------------------------- D2: Antrieb und Kraftstoffart ändern
@pytest.mark.parametrize(
    ("start", "beleg", "aenderung"),
    [
        ({}, "tankung", ELEKTRO),
        (PHEV, "tankung", ELEKTRO),
        (PHEV, "ladung", {"antrieb": "verbrenner"}),
        (PHEV, "ladung", {"antrieb": "hev"}),
        (ELEKTRO, "ladung", {"antrieb": "hev", "kraftstoffart": "benzin"}),
    ],
)
def test_d2_unpassende_aenderung(db, start, beleg, aenderung):
    fz = fahrzeug(db, **start)
    _anlegen(db, beleg, fz)
    vorher = _lesen(db, "fahrzeug", fz)
    with pytest.raises(UngueltigeDaten) as fehler:
        _aendern(db, "fahrzeug", fz, aenderung)
    # Die Meldung nennt eine der geänderten Spalten.
    geaendert = {"antrieb", "kraftstoffart"} & set(aenderung)
    assert any(spalte in str(fehler.value) for spalte in geaendert)
    assert _lesen(db, "fahrzeug", fz) == vorher


@pytest.mark.parametrize(
    ("start", "beleg", "aenderung"),
    [
        ({}, "tankung", {"kraftstoffart": "diesel"}),
        ({}, "tankung", {"antrieb": "hev"}),
        ({}, "tankung", {"antrieb": "verbrenner", "kraftstoffart": "benzin"}),
        (ELEKTRO, "ladung", PHEV),
        (PHEV, "ladung", ELEKTRO),
        ({}, None, ELEKTRO),
    ],
)
def test_d2_passende_aenderung(db, start, beleg, aenderung):
    fz = fahrzeug(db, **start)
    if beleg:
        _anlegen(db, beleg, fz)
    _aendern(db, "fahrzeug", fz, aenderung)
    gespeichert = _lesen(db, "fahrzeug", fz)
    assert {name: gespeichert[name] for name in aenderung} == aenderung


@pytest.mark.parametrize(
    ("start", "beleg", "aenderung"),
    [({}, "tankung", ELEKTRO), (PHEV, "ladung", {"antrieb": "verbrenner"})],
)
def test_d2_beleg_im_papierkorb(db, start, beleg, aenderung):
    fz = fahrzeug(db, **start)
    kennung = _anlegen(db, beleg, fz)
    _loeschen(db, beleg, kennung)
    _aendern(db, "fahrzeug", fz, aenderung)
    with pytest.raises(UngueltigeDaten):
        _wiederherstellen(db, beleg, kennung)
    assert _lesen(db, beleg, kennung)["geloescht_am"] is not None


@pytest.mark.parametrize(("start", "beleg"), [({}, "tankung"), (PHEV, "ladung")])
def test_d2_wiederherstellen_passend(db, start, beleg):
    fz = fahrzeug(db, **start)
    kennung = _anlegen(db, beleg, fz)
    _loeschen(db, beleg, kennung)
    _wiederherstellen(db, beleg, kennung)
    assert _lesen(db, beleg, kennung)["geloescht_am"] is None


# ------------------------------------------------------------- D3: Staffelstufen
def _stufen(**abweichungen) -> list[dict]:
    return [
        {
            "ab_km": 10000,
            "aufschlag_cent": 1000,
            "schritt_ueber_km": 19999,
            "schritt_cent": 500,
            "schritt_km": 1000,
        }
        | abweichungen
    ]


@pytest.mark.parametrize(
    "abweichung",
    [{"schritt_km": 1}, {"schritt_ueber_km": 0}, {"schritt_cent": 0}],
)
def test_d3_grenzwerte_angenommen(db, abweichung):
    kennung = _anlegen(db, "staffel", stufen=_stufen(**abweichung))
    assert _lesen(db, "staffel", kennung)["stufen"] == _stufen(**abweichung)


@pytest.mark.parametrize(
    "abweichung",
    [
        {"schritt_km": 0},
        {"schritt_km": -1},
        {"schritt_ueber_km": -1},
        {"schritt_cent": -1},
    ],
)
def test_d3_ungueltige_schritte(db, abweichung):
    _abgelehnt("stufen", _anlegen, db, "staffel", stufen=_stufen(**abweichung))
    kennung = _anlegen(db, "staffel")
    _abgelehnt(
        "stufen", _aendern, db, "staffel", kennung, {"stufen": _stufen(**abweichung)}
    )


# ------------------------------------------- D4: nur geänderte Verweise prüfen
def test_d4_aendern_bei_regel_im_papierkorb(db):
    fz = fahrzeug(db)
    regel = _anlegen(db, "regel", fz)
    posten = _anlegen(
        db, "kostenposten", fz, regel_id=regel, regel_faellig_am="2030-01-01"
    )
    _loeschen(db, "regel", regel)
    _aendern(db, "kostenposten", posten, {"betrag_cent": 1234, "status": "gebucht"})
    assert _lesen(db, "kostenposten", posten)["betrag_cent"] == 1234


def test_d4_neuer_verweis_bleibt_geprueft(db):
    fz = fahrzeug(db)
    regel = _anlegen(db, "regel", fz)
    _loeschen(db, "regel", regel)
    posten = _anlegen(db, "kostenposten", fz)
    _abgelehnt("regel_id", _aendern, db, "kostenposten", posten, {"regel_id": regel})
    _abgelehnt("regel_id", _anlegen, db, "kostenposten", fz, regel_id=regel)


# --------------------------------------------------------- D5: Restwert nur Kauf
LEASING = {"art": "leasing_miete", "rate_cent": 30_000, "kaufpreis_cent": None}
DIENSTWAGEN = {"art": "dienstwagen", "kaufpreis_cent": None}


def _mit_besitz(db, **besitz) -> tuple[str, str]:
    fz = fahrzeug(db)
    return fz, _anlegen(db, "besitz", fz, **besitz)


def test_d5_restwert_bei_kauf(db):
    fz, besitz = _mit_besitz(db)
    kennung = _anlegen(db, "restwert", fz)
    _aendern(db, "restwert", kennung, {"wert_cent": 1})
    _aendern(db, "besitz", besitz, {"art": "kauf", "km_beginn": 5})
    _loeschen(db, "restwert", kennung)
    _wiederherstellen(db, "restwert", kennung)


@pytest.mark.parametrize("fall", ["ohne_besitz", "leasing", "dienstwagen", "geloescht"])
def test_d5_restwert_ohne_kauf(db, fall):
    if fall == "ohne_besitz":
        fz = fahrzeug(db)
    elif fall == "geloescht":
        fz, besitz = _mit_besitz(db)
        _loeschen(db, "besitz", besitz)
    else:
        fz, _ = _mit_besitz(db, **(LEASING if fall == "leasing" else DIENSTWAGEN))
    _abgelehnt("fahrzeug_id", _anlegen, db, "restwert", fz)
    assert rufe(db, zugriff.auflisten, "restwert") == []


def test_d5_restwert_verschieben(db):
    fz, _ = _mit_besitz(db)
    andere, _ = _mit_besitz(db, **LEASING)
    kennung = _anlegen(db, "restwert", fz)
    _abgelehnt(
        "fahrzeug_id", _aendern, db, "restwert", kennung, {"fahrzeug_id": andere}
    )
    assert _lesen(db, "restwert", kennung)["fahrzeug_id"] == fz


@pytest.mark.parametrize("art", [LEASING, DIENSTWAGEN], ids=["leasing", "dienstwagen"])
def test_d5_besitzart_mit_restwerten(db, art):
    fz, besitz = _mit_besitz(db)
    _anlegen(db, "restwert", fz)
    werte = {name: wert for name, wert in art.items() if wert is not None}
    _abgelehnt("art", _aendern, db, "besitz", besitz, werte)
    assert _lesen(db, "besitz", besitz)["art"] == "kauf"


def test_d5_restwert_im_papierkorb(db):
    fz, besitz = _mit_besitz(db)
    kennung = _anlegen(db, "restwert", fz)
    _loeschen(db, "restwert", kennung)
    _aendern(db, "besitz", besitz, {"art": "leasing_miete", "rate_cent": 1})
    _abgelehnt("fahrzeug_id", _wiederherstellen, db, "restwert", kennung)
    assert _lesen(db, "restwert", kennung)["geloescht_am"] is not None


# ------------------------------------------------------ D6: ein Besitz je Fahrzeug
SPAETER = {"beginn": "2031-01-01"}
ERSTER = {"beginn": "2030-01-01", "ende": "2030-06-30"}


def test_d6_zweiter_besitz(db):
    fz, _ = _mit_besitz(db, **ERSTER)
    _abgelehnt("fahrzeug_id", _anlegen, db, "besitz", fz, **SPAETER)
    assert len(rufe(db, zugriff.auflisten, "besitz", fz)) == 1


def test_d6_aendern_des_einzigen_besitzes(db):
    fz, besitz = _mit_besitz(db, **ERSTER)
    _aendern(db, "besitz", besitz, {"km_beginn": 7, "fahrzeug_id": fz})
    assert _lesen(db, "besitz", besitz)["km_beginn"] == 7


def test_d6_verschieben_auf_belegtes_fahrzeug(db):
    fz, _ = _mit_besitz(db, **ERSTER)
    _, anderer = _mit_besitz(db, **SPAETER)
    _abgelehnt("fahrzeug_id", _aendern, db, "besitz", anderer, {"fahrzeug_id": fz})


def test_d6_nach_loeschen_wieder_moeglich(db):
    fz, alt = _mit_besitz(db, **ERSTER)
    _loeschen(db, "besitz", alt)
    neu = _anlegen(db, "besitz", fz, **SPAETER)
    _abgelehnt("fahrzeug_id", _wiederherstellen, db, "besitz", alt)
    _loeschen(db, "besitz", neu)
    _wiederherstellen(db, "besitz", alt)
    assert [b["id"] for b in rufe(db, zugriff.auflisten, "besitz", fz)] == [alt]


def test_d6_verschiedene_fahrzeuge(db):
    eintrag(db, "besitz")
    eintrag(db, "besitz")
    assert len(rufe(db, zugriff.auflisten, "besitz")) == 2
