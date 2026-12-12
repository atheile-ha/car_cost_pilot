"""AP1: Papierkorb – Löschen, Wiederherstellen, endgültiges Löschen, Bereinigen."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb, protokoll, zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import (
    DatenbankFehler,
    NichtGefunden,
    UngueltigeDaten,
)

from .hilfen import ZEIT, als_utc, eintrag, fahrzeug, kontext, rufe

MEZ = timezone(timedelta(hours=1))
KINDTABELLEN = [
    "besitz",
    "regel",
    "tankung",
    "kostenposten",
    "restwert",
    "bordcomputer",
]


def _im_papierkorb(db) -> set[tuple[str, str]]:
    return {(e["tabelle"], e["id"]) for e in rufe(db, papierkorb.auflisten)}


def _vorhanden(db, tabelle, eintrag_id) -> bool:
    ids = [e["id"] for e in rufe(db, zugriff.auflisten, tabelle, mit_geloeschten=True)]
    return eintrag_id in ids


def _protokoll(db, tabelle=None, eintrag_id=None):
    return rufe(db, protokoll.lesen, tabelle=tabelle, eintrag_id=eintrag_id)


# ------------------------------------------------------------------- Löschen
def test_loeschen_setzt_zeitpunkt(db):
    fz = fahrzeug(db)
    zeitpunkt = datetime(2030, 6, 1, 8, 0, tzinfo=MEZ)
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext(zeitpunkt=zeitpunkt))
    gelesen = rufe(db, zugriff.lesen, "fahrzeug", fz, mit_geloeschten=True)
    assert als_utc(gelesen["geloescht_am"]) == zeitpunkt
    with pytest.raises(NichtGefunden):
        rufe(db, zugriff.lesen, "fahrzeug", fz)


def test_loeschen_laesst_abhaengige_unveraendert(db):
    fz = fahrzeug(db)
    kinder = {tabelle: eintrag(db, tabelle, fz) for tabelle in KINDTABELLEN}
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext())
    for tabelle, kind in kinder.items():
        gelesen = rufe(db, zugriff.lesen, tabelle, kind)
        assert gelesen["geloescht_am"] is None
    assert _im_papierkorb(db) == {("fahrzeug", fz)}


def test_loeschen_unbekannter_eintrag(db):
    with pytest.raises(NichtGefunden):
        rufe(
            db,
            papierkorb.loeschen,
            "fahrzeug",
            "00000000-0000-4000-8000-0000000000ff",
            kontext(),
        )


@pytest.mark.parametrize("tabelle", ["protokoll", "einstellung", "x; DROP TABLE x"])
def test_papierkorb_nur_fuer_bekannte_tabellen(db, tabelle):
    fz = fahrzeug(db)
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.loeschen, tabelle, fz, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.wiederherstellen, tabelle, fz, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.endgueltig_loeschen, tabelle, fz, kontext())


def test_auflisten_mit_tabelle_id_und_zeitpunkt(db):
    fz = fahrzeug(db)
    tankung = eintrag(db, "tankung", fz)
    staffel = eintrag(db, "staffel")
    rufe(db, papierkorb.loeschen, "tankung", tankung, kontext())
    rufe(db, papierkorb.loeschen, "staffel", staffel, kontext())
    eintraege = rufe(db, papierkorb.auflisten)
    assert {(e["tabelle"], e["id"]) for e in eintraege} == {
        ("tankung", tankung),
        ("staffel", staffel),
    }
    for e in eintraege:
        assert als_utc(e["geloescht_am"]) == ZEIT


# ----------------------------------------------------------- Wiederherstellen
def test_wiederherstellen(db):
    fz = fahrzeug(db)
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext())
    rufe(db, papierkorb.wiederherstellen, "fahrzeug", fz, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["geloescht_am"] is None
    assert _im_papierkorb(db) == set()


def test_wiederherstellen_bei_ueberlappendem_besitz(db):
    fz = fahrzeug(db)
    alt = eintrag(db, "besitz", fz, beginn="2030-01-01")
    rufe(db, papierkorb.loeschen, "besitz", alt, kontext())
    eintrag(db, "besitz", fz, beginn="2030-06-01")
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.wiederherstellen, "besitz", alt, kontext())
    assert ("besitz", alt) in _im_papierkorb(db)


def test_wiederherstellen_eintrag_eines_fahrzeugs_im_papierkorb(db):
    fz = fahrzeug(db)
    tankung = eintrag(db, "tankung", fz)
    rufe(db, papierkorb.loeschen, "tankung", tankung, kontext())
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.wiederherstellen, "tankung", tankung, kontext())
    rufe(db, papierkorb.wiederherstellen, "fahrzeug", fz, kontext())
    rufe(db, papierkorb.wiederherstellen, "tankung", tankung, kontext())
    assert rufe(db, zugriff.lesen, "tankung", tankung)["geloescht_am"] is None


def test_wiederherstellen_besitz_mit_staffel_im_papierkorb(db):
    staffel = eintrag(db, "staffel")
    besitz = eintrag(
        db,
        "besitz",
        art="leasing_miete",
        rate_cent=29_900,
        kaufpreis_cent=None,
        km_modell="staffel",
        staffel_id=staffel,
    )
    rufe(db, papierkorb.loeschen, "besitz", besitz, kontext())
    rufe(db, papierkorb.loeschen, "staffel", staffel, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.wiederherstellen, "besitz", besitz, kontext())


def test_wiederherstellen_posten_mit_regel_im_papierkorb(db):
    fz = fahrzeug(db)
    regel = eintrag(db, "regel", fz)
    posten = eintrag(
        db, "kostenposten", fz, regel_id=regel, regel_faellig_am="2030-01-01"
    )
    rufe(db, papierkorb.loeschen, "kostenposten", posten, kontext())
    rufe(db, papierkorb.loeschen, "regel", regel, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.wiederherstellen, "kostenposten", posten, kontext())


def test_wiederherstellen_zweiter_eco_coach_wert_im_monat(db):
    fz = fahrzeug(db)
    werte = {
        "art": "eco_coach",
        "datum": "2030-03-01",
        "km": None,
        "verbrauch": None,
        "einheit": None,
        "drive_score": "70",
    }
    erster = eintrag(db, "bordcomputer", fz, **werte)
    rufe(db, papierkorb.loeschen, "bordcomputer", erster, kontext())
    eintrag(db, "bordcomputer", fz, **werte)
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.wiederherstellen, "bordcomputer", erster, kontext())


# -------------------------------------------------------- Endgültig löschen
def test_endgueltig_nur_aus_dem_papierkorb(db):
    fz = fahrzeug(db)
    with pytest.raises(DatenbankFehler):
        rufe(db, papierkorb.endgueltig_loeschen, "fahrzeug", fz, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["id"] == fz


def test_endgueltig_loeschen_eines_eintrags(db):
    fz = fahrzeug(db)
    tankung = eintrag(db, "tankung", fz)
    rufe(db, zugriff.aendern, "tankung", tankung, {"km": 1550}, kontext())
    rufe(db, papierkorb.loeschen, "tankung", tankung, kontext())
    rufe(db, papierkorb.endgueltig_loeschen, "tankung", tankung, kontext())
    assert not _vorhanden(db, "tankung", tankung)
    assert _im_papierkorb(db) == set()
    eintraege = _protokoll(db, "tankung", tankung)
    assert [e["aktion"] for e in eintraege] == [
        "anlegen",
        "aendern",
        "loeschen",
        "loeschen",
    ]
    assert all(e["vorher"] is None and e["nachher"] is None for e in eintraege)
    assert _vorhanden(db, "fahrzeug", fz)


def test_endgueltig_loeschen_fahrzeug_mit_abhaengigen(db):
    fz = fahrzeug(db, kennzeichen="QQ-SCHWARZ 1")
    anderes = fahrzeug(db)
    kinder = {tabelle: eintrag(db, tabelle, fz) for tabelle in KINDTABELLEN}
    fremd = eintrag(db, "tankung", anderes)
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext())
    rufe(db, papierkorb.endgueltig_loeschen, "fahrzeug", fz, kontext())
    assert not _vorhanden(db, "fahrzeug", fz)
    for tabelle, kind in kinder.items():
        assert not _vorhanden(db, tabelle, kind)
        for e in _protokoll(db, tabelle, kind):
            assert e["vorher"] is None
            assert e["nachher"] is None
    for e in _protokoll(db, "fahrzeug", fz):
        assert e["vorher"] is None
        assert e["nachher"] is None
    assert _protokoll(db, "fahrzeug", fz)[-1]["aktion"] == "loeschen"
    assert _vorhanden(db, "tankung", fremd)
    assert _protokoll(db, "tankung", fremd)[0]["nachher"] is not None
    assert _protokoll(db, "fahrzeug", anderes)[0]["nachher"] is not None


@pytest.mark.parametrize("geloescht", [False, True])
def test_verwendete_staffel_nicht_endgueltig(db, geloescht):
    staffel = eintrag(db, "staffel")
    besitz = eintrag(
        db,
        "besitz",
        art="leasing_miete",
        rate_cent=29_900,
        kaufpreis_cent=None,
        km_modell="staffel",
        staffel_id=staffel,
    )
    rufe(db, papierkorb.loeschen, "staffel", staffel, kontext())
    if geloescht:
        rufe(db, papierkorb.loeschen, "besitz", besitz, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.endgueltig_loeschen, "staffel", staffel, kontext())
    assert _vorhanden(db, "staffel", staffel)


def test_verwendete_regel_nicht_endgueltig(db):
    fz = fahrzeug(db)
    regel = eintrag(db, "regel", fz)
    eintrag(db, "kostenposten", fz, regel_id=regel, regel_faellig_am="2030-01-01")
    rufe(db, papierkorb.loeschen, "regel", regel, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(db, papierkorb.endgueltig_loeschen, "regel", regel, kontext())
    assert _vorhanden(db, "regel", regel)


def test_unbenutzte_staffel_und_regel_endgueltig(db):
    staffel = eintrag(db, "staffel")
    regel = eintrag(db, "regel")
    for tabelle, eintrag_id in (("staffel", staffel), ("regel", regel)):
        rufe(db, papierkorb.loeschen, tabelle, eintrag_id, kontext())
        rufe(db, papierkorb.endgueltig_loeschen, tabelle, eintrag_id, kontext())
        assert not _vorhanden(db, tabelle, eintrag_id)


# ------------------------------------------------------------------ Bereinigen
def _geloescht_am(db, tabelle, zeitpunkt):
    neue_id = eintrag(db, tabelle)
    rufe(db, papierkorb.loeschen, tabelle, neue_id, kontext(zeitpunkt=zeitpunkt))
    return neue_id


def test_bereinigen_nach_standardfrist_30_tage(db):
    jetzt = datetime(2030, 7, 1, 12, 0, tzinfo=UTC)
    alt = _geloescht_am(db, "tankung", jetzt - timedelta(days=30))
    juenger = _geloescht_am(db, "tankung", jetzt - timedelta(days=29, hours=23))
    anzahl = rufe(db, papierkorb.bereinigen, kontext(zeitpunkt=jetzt))
    assert anzahl == 1
    assert not _vorhanden(db, "tankung", alt)
    assert _vorhanden(db, "tankung", juenger)


def test_bereinigen_mit_eingestellter_frist(db):
    rufe(db, zugriff.einstellung_setzen, "papierkorb_tage", 2, kontext())
    jetzt = datetime(2030, 7, 1, 12, 0, tzinfo=UTC)
    alt = _geloescht_am(db, "restwert", jetzt - timedelta(days=3))
    grenze = _geloescht_am(db, "restwert", jetzt - timedelta(days=2))
    neu = _geloescht_am(db, "restwert", jetzt - timedelta(days=1))
    assert rufe(db, papierkorb.bereinigen, kontext(zeitpunkt=jetzt)) == 2
    assert not _vorhanden(db, "restwert", alt)
    assert not _vorhanden(db, "restwert", grenze)
    assert _vorhanden(db, "restwert", neu)


def test_bereinigen_laesst_verwendete_staffel_liegen(db):
    jetzt = datetime(2030, 9, 1, 12, 0, tzinfo=UTC)
    frueher = jetzt - timedelta(days=60)
    staffel = eintrag(db, "staffel")
    eintrag(
        db,
        "besitz",
        art="leasing_miete",
        rate_cent=29_900,
        kaufpreis_cent=None,
        km_modell="staffel",
        staffel_id=staffel,
    )
    rufe(db, papierkorb.loeschen, "staffel", staffel, kontext(zeitpunkt=frueher))
    weg = _geloescht_am(db, "kostenposten", frueher)
    assert rufe(db, papierkorb.bereinigen, kontext(zeitpunkt=jetzt)) == 1
    assert _vorhanden(db, "staffel", staffel)
    assert not _vorhanden(db, "kostenposten", weg)


def test_bereinigen_leerer_papierkorb(db):
    fahrzeug(db)
    assert rufe(db, papierkorb.bereinigen, kontext()) == 0


# --------------------------------------------------------------- Protokoll
def test_loeschen_und_wiederherstellen_im_protokoll(db):
    fz = fahrzeug(db)
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext(benutzer="benutzer-l"))
    rufe(
        db, papierkorb.wiederherstellen, "fahrzeug", fz, kontext(benutzer="benutzer-w")
    )
    eintraege = _protokoll(db, "fahrzeug", fz)
    assert [e["aktion"] for e in eintraege] == [
        "anlegen",
        "loeschen",
        "wiederherstellen",
    ]
    loeschen, wiederherstellen = eintraege[1], eintraege[2]
    assert loeschen["benutzer"] == "benutzer-l"
    assert loeschen["vorher"]["geloescht_am"] is None
    assert loeschen["nachher"]["geloescht_am"] is not None
    assert wiederherstellen["benutzer"] == "benutzer-w"
    assert wiederherstellen["nachher"]["geloescht_am"] is None
