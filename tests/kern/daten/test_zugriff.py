"""AP1: Zugriffsfunktionen, Kontext, Einstellungen, Berechtigungen, parametrisiertes SQL."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb, protokoll, zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import (
    NichtGefunden,
    UngueltigeDaten,
)

from .hilfen import (
    PHEV,
    ZEIT,
    als_utc,
    eintrag,
    fahrzeug,
    grundwerte,
    kontext,
    rufe,
)

TABELLEN = [
    "fahrzeug",
    "staffel",
    "besitz",
    "regel",
    "tankung",
    "ladung",
    "kostenposten",
    "restwert",
    "bordcomputer",
]
METASPALTEN = [
    "erstellt_am",
    "erstellt_von",
    "geaendert_am",
    "geaendert_von",
    "quelle",
    "geloescht_am",
]
I1 = "00000000-0000-4000-8000-000000000001"
I2 = "00000000-0000-4000-8000-000000000002"
I3 = "00000000-0000-4000-8000-000000000003"
I4 = "00000000-0000-4000-8000-000000000004"
MEZ = timezone(timedelta(hours=1))


# -------------------------------------------------------------------- Kontext
def _anlegen_mit_kontext(v, **angaben):
    """Kontext erst im Datenbank-Thread bilden; abgelehnt beim Bilden oder Nutzen."""
    return zugriff.anlegen(
        v, "fahrzeug", grundwerte("fahrzeug"), zugriff.Kontext(**angaben)
    )


def test_kontext_ohne_zeitzone_abgelehnt(db):
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            _anlegen_mit_kontext,
            benutzer="benutzer-a",
            zeitpunkt=datetime(2030, 3, 1, 9, 15),
        )
    assert rufe(db, zugriff.auflisten, "fahrzeug") == []


def test_kontext_unbekannte_quelle_abgelehnt(db):
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            _anlegen_mit_kontext,
            benutzer="benutzer-a",
            zeitpunkt=ZEIT,
            quelle="excel",
        )
    assert rufe(db, zugriff.auflisten, "fahrzeug") == []


def test_kontext_quelle_standard_manuell(db):
    k = zugriff.Kontext(benutzer="benutzer-a", zeitpunkt=ZEIT)
    fz = rufe(db, zugriff.anlegen, "fahrzeug", grundwerte("fahrzeug"), k)
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["quelle"] == "manuell"


@pytest.mark.parametrize("quelle", ["manuell", "import", "sync", "regel"])
def test_kontext_bekannte_quellen(db, quelle):
    fz = fahrzeug(db, kontext(quelle=quelle))
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["quelle"] == quelle


def test_kontext_ohne_benutzer(db):
    fz = fahrzeug(db, kontext(benutzer=None))
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["erstellt_von"] is None


# -------------------------------------------------------------------- Anlegen
@pytest.mark.parametrize("tabelle", TABELLEN)
def test_anlegen_und_lesen_jeder_tabelle(db, tabelle):
    neue_id = eintrag(db, tabelle)
    assert uuid.UUID(neue_id).version == 4
    gelesen = rufe(db, zugriff.lesen, tabelle, neue_id)
    assert gelesen["id"] == neue_id
    for spalte, wert in grundwerte(tabelle, gelesen.get("fahrzeug_id")).items():
        assert gelesen[spalte] == wert


def test_anlegen_vergibt_neue_ids(db):
    ids = {fahrzeug(db) for _ in range(5)}
    assert len(ids) == 5


def test_mitgegebene_id_wird_uebernommen(db):
    werte = grundwerte("fahrzeug", id=I1)
    assert rufe(db, zugriff.anlegen, "fahrzeug", werte, kontext()) == I1
    assert rufe(db, zugriff.lesen, "fahrzeug", I1)["name"] == "Testwagen Blau"


@pytest.mark.parametrize("falsche_id", ["fahrzeug-1", "", "1234", 42])
def test_mitgegebene_id_muss_uuid_sein(db, falsche_id):
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.anlegen,
            "fahrzeug",
            grundwerte("fahrzeug", id=falsche_id),
            kontext(),
        )


def test_doppelte_id_abgelehnt(db):
    rufe(db, zugriff.anlegen, "fahrzeug", grundwerte("fahrzeug", id=I1), kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.anlegen,
            "fahrzeug",
            grundwerte("fahrzeug", id=I1, name="Zweiter"),
            kontext(),
        )
    assert rufe(db, zugriff.lesen, "fahrzeug", I1)["name"] == "Testwagen Blau"


def test_metaspalten_aus_kontext_in_utc(db):
    zeitpunkt = datetime(2030, 3, 1, 10, 15, tzinfo=MEZ)
    fz = fahrzeug(db, kontext(benutzer="benutzer-b", zeitpunkt=zeitpunkt))
    gelesen = rufe(db, zugriff.lesen, "fahrzeug", fz)
    assert als_utc(gelesen["erstellt_am"]) == zeitpunkt
    assert gelesen["erstellt_von"] == "benutzer-b"
    assert gelesen["quelle"] == "manuell"
    assert gelesen["geloescht_am"] is None


@pytest.mark.parametrize("spalte", METASPALTEN)
def test_metaspalten_in_werten_beim_anlegen_abgelehnt(db, spalte):
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.anlegen,
            "fahrzeug",
            grundwerte("fahrzeug", **{spalte: "2030-01-01T00:00:00+00:00"}),
            kontext(),
        )
    assert rufe(db, zugriff.auflisten, "fahrzeug") == []


def test_json_spalten_als_listen_und_objekte(db):
    fz = fahrzeug(
        db,
        quelle_kraftstoff={"typ": "manuell"},
        pflichtfelder={"tankung": ["anzeige_verbrauch"]},
    )
    gelesen = rufe(db, zugriff.lesen, "fahrzeug", fz)
    assert gelesen["quelle_kraftstoff"] == {"typ": "manuell"}
    assert gelesen["pflichtfelder"] == {"tankung": ["anzeige_verbrauch"]}
    assert gelesen["quelle_strom"] is None
    posten = eintrag(
        db,
        "kostenposten",
        fz,
        betrag_cent=7000,
        positionen=[
            {"bezeichnung": "Motoröl", "betrag_cent": 5000},
            {"bezeichnung": "Filter", "betrag_cent": 2000},
        ],
        tags=["urlaub"],
    )
    gelesen = rufe(db, zugriff.lesen, "kostenposten", posten)
    assert gelesen["positionen"][1] == {"bezeichnung": "Filter", "betrag_cent": 2000}
    assert gelesen["tags"] == ["urlaub"]
    tankung = eintrag(db, "tankung", fz)
    gelesen = rufe(db, zugriff.lesen, "tankung", tankung)
    assert gelesen["tags"] == []
    assert gelesen["merker"] == []


# --------------------------------------------------------------------- Ändern
def test_aendern_nur_uebergebene_spalten(db):
    fz = fahrzeug(db, kennzeichen="XX-TT 100", notiz="alt")
    vorher = rufe(db, zugriff.lesen, "fahrzeug", fz)
    spaeter = datetime(2030, 4, 2, 8, 0, tzinfo=MEZ)
    rufe(
        db,
        zugriff.aendern,
        "fahrzeug",
        fz,
        {"notiz": "neu"},
        kontext(benutzer="benutzer-c", zeitpunkt=spaeter),
    )
    nachher = rufe(db, zugriff.lesen, "fahrzeug", fz)
    assert nachher["notiz"] == "neu"
    assert als_utc(nachher["geaendert_am"]) == spaeter
    assert nachher["geaendert_von"] == "benutzer-c"
    for spalte in set(vorher) - {"notiz", "geaendert_am", "geaendert_von"}:
        assert nachher[spalte] == vorher[spalte], spalte


def test_aendern_id_nicht_erlaubt(db):
    fz = fahrzeug(db)
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.aendern, "fahrzeug", fz, {"id": I2}, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["id"] == fz


@pytest.mark.parametrize("spalte", METASPALTEN)
def test_metaspalten_in_werten_beim_aendern_abgelehnt(db, spalte):
    fz = fahrzeug(db)
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.aendern,
            "fahrzeug",
            fz,
            {spalte: "2030-01-01T00:00:00+00:00"},
            kontext(),
        )
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)[spalte] != (
        "2030-01-01T00:00:00+00:00"
    )


def test_aendern_unbekannte_id(db):
    with pytest.raises(NichtGefunden):
        rufe(db, zugriff.aendern, "fahrzeug", I4, {"notiz": "x"}, kontext())


def test_aendern_mit_regelverstoss_bleibt_unveraendert(db):
    fz = fahrzeug(db)
    eintrag(db, "besitz", fz, beginn="2030-01-01", ende="2030-12-31")
    zweiter = eintrag(db, "besitz", fz, beginn="2031-01-01")
    with pytest.raises(UngueltigeDaten) as fehler:
        rufe(
            db,
            zugriff.aendern,
            "besitz",
            zweiter,
            {"beginn": "2030-06-01"},
            kontext(),
        )
    assert isinstance(fehler.value.__cause__, sqlite3.IntegrityError)
    assert rufe(db, zugriff.lesen, "besitz", zweiter)["beginn"] == "2031-01-01"


# -------------------------------------------------- Datenbankregeln als Fehler
def test_regelverstoss_als_ungueltige_daten_mit_ursache(db):
    fz = fahrzeug(db)
    eintrag(db, "besitz", fz, beginn="2030-01-01")
    with pytest.raises(UngueltigeDaten) as fehler:
        eintrag(db, "besitz", fz, beginn="2030-06-01")
    assert isinstance(fehler.value.__cause__, sqlite3.IntegrityError)
    assert len(rufe(db, zugriff.auflisten, "besitz", fahrzeug_id=fz)) == 1


def test_fehlermeldung_ohne_sql_und_werte(db):
    with pytest.raises(UngueltigeDaten) as fehler:
        fahrzeug(
            db,
            antrieb="raketenantrieb_4711",
            kennzeichen="QQ-AUFFAELLIG 4711",
            name="Name-Auffaellig-4711",
        )
    meldung = str(fehler.value)
    for verboten in (
        "raketenantrieb_4711",
        "QQ-AUFFAELLIG",
        "Name-Auffaellig",
        "INSERT",
        "CHECK",
        "fahrzeug (",
    ):
        assert verboten not in meldung


# ---------------------------------------------------------------------- Lesen
def test_lesen_unbekannte_id(db):
    with pytest.raises(NichtGefunden):
        rufe(db, zugriff.lesen, "fahrzeug", I3)


def test_lesen_papierkorb_nur_mit_geloeschten(db):
    fz = fahrzeug(db)
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext())
    with pytest.raises(NichtGefunden):
        rufe(db, zugriff.lesen, "fahrzeug", fz)
    gelesen = rufe(db, zugriff.lesen, "fahrzeug", fz, mit_geloeschten=True)
    assert gelesen["geloescht_am"] is not None


# ----------------------------------------------------------------- Auflisten
REIHENFOLGEN = {
    "fahrzeug": [
        (I3, {"name": "Zeta"}),
        (I2, {"name": "Gleich"}),
        (I4, {"name": "Alpha"}),
        (I1, {"name": "Gleich"}),
    ],
    "staffel": [
        (I3, {"name": "Zeta"}),
        (I2, {"name": "Gleich"}),
        (I4, {"name": "Alpha"}),
        (I1, {"name": "Gleich"}),
    ],
    "regel": [
        (I3, {"start": "2032-01-01"}),
        (I2, {"start": "2030-01-01"}),
        (I4, {"start": "2031-01-01"}),
        (I1, {"start": "2030-01-01"}),
    ],
    "tankung": [
        (I3, {"zeitpunkt": "2030-03-02T08:00:00+00:00", "km": 1600}),
        (I2, {"zeitpunkt": "2030-03-01T08:00:00+00:00", "km": 1500}),
        (I4, {"zeitpunkt": "2030-03-01T08:00:00+00:00", "km": 1400}),
        (I1, {"zeitpunkt": "2030-03-01T08:00:00+00:00", "km": 1500}),
    ],
    "ladung": [
        (I3, {"start": "2030-03-02T08:00:00+00:00", "km": 1600}),
        (I2, {"start": "2030-03-01T08:00:00+00:00", "km": 1500}),
        (I4, {"start": "2030-03-01T08:00:00+00:00", "km": 1400}),
        (I1, {"start": "2030-03-01T08:00:00+00:00", "km": 1500}),
    ],
    "kostenposten": [
        (I3, {"datum": "2030-05-01"}),
        (I2, {"datum": "2030-03-01"}),
        (I4, {"datum": "2030-04-01"}),
        (I1, {"datum": "2030-03-01"}),
    ],
    "restwert": [
        (I3, {"datum": "2030-05-01"}),
        (I2, {"datum": "2030-03-01"}),
        (I4, {"datum": "2030-04-01"}),
        (I1, {"datum": "2030-03-01"}),
    ],
    "bordcomputer": [
        (I3, {"datum": "2030-05-01"}),
        (I2, {"datum": "2030-03-01"}),
        (I4, {"datum": "2030-04-01"}),
        (I1, {"datum": "2030-03-01"}),
    ],
}
ERWARTET = {
    "fahrzeug": [I4, I1, I2, I3],
    "staffel": [I4, I1, I2, I3],
    "regel": [I1, I2, I4, I3],
    "tankung": [I4, I1, I2, I3],
    "ladung": [I4, I1, I2, I3],
    "kostenposten": [I1, I2, I4, I3],
    "restwert": [I1, I2, I4, I3],
    "bordcomputer": [I1, I2, I4, I3],
}


@pytest.mark.parametrize("tabelle", sorted(REIHENFOLGEN))
def test_reihenfolge_beim_auflisten(db, tabelle):
    fz = fahrzeug(db, **PHEV)
    for neue_id, abweichungen in REIHENFOLGEN[tabelle]:
        werte = grundwerte(tabelle, fz, id=neue_id, **abweichungen)
        rufe(db, zugriff.anlegen, tabelle, werte, kontext())
    ids = [e["id"] for e in rufe(db, zugriff.auflisten, tabelle)]
    ids = [i for i in ids if i in ERWARTET[tabelle]]
    assert ids == ERWARTET[tabelle]


def test_reihenfolge_besitz_nach_beginn(db):
    erstes = fahrzeug(db)
    zweites = fahrzeug(db)
    zeilen = [
        (I3, erstes, "2032-01-01", None),
        (I2, erstes, "2030-01-01", "2030-12-31"),
        (I4, erstes, "2031-01-01", "2031-12-31"),
        (I1, zweites, "2030-01-01", None),
    ]
    for neue_id, fz, beginn, ende in zeilen:
        werte = grundwerte("besitz", fz, id=neue_id, beginn=beginn, ende=ende)
        rufe(db, zugriff.anlegen, "besitz", werte, kontext())
    ids = [e["id"] for e in rufe(db, zugriff.auflisten, "besitz")]
    assert ids == [I1, I2, I4, I3]
    nur_erstes = rufe(db, zugriff.auflisten, "besitz", fahrzeug_id=erstes)
    assert [e["id"] for e in nur_erstes] == [I2, I4, I3]


@pytest.mark.parametrize("tabelle", ["tankung", "kostenposten", "restwert", "regel"])
def test_auflisten_nach_fahrzeug(db, tabelle):
    erstes = fahrzeug(db)
    zweites = fahrzeug(db)
    a = eintrag(db, tabelle, erstes)
    b = eintrag(db, tabelle, zweites)
    assert [e["id"] for e in rufe(db, zugriff.auflisten, tabelle, erstes)] == [a]
    assert [
        e["id"] for e in rufe(db, zugriff.auflisten, tabelle, fahrzeug_id=zweites)
    ] == [b]
    assert {e["id"] for e in rufe(db, zugriff.auflisten, tabelle)} == {a, b}


@pytest.mark.parametrize("tabelle", ["fahrzeug", "staffel"])
def test_auflisten_nach_fahrzeug_ohne_fahrzeugspalte_abgewiesen(db, tabelle):
    fz = fahrzeug(db)
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.auflisten, tabelle, fahrzeug_id=fz)


def test_auflisten_ohne_papierkorb(db):
    fz = fahrzeug(db)
    bleibt = eintrag(db, "tankung", fz, km=1500)
    weg = eintrag(db, "tankung", fz, km=1600)
    rufe(db, papierkorb.loeschen, "tankung", weg, kontext())
    assert [e["id"] for e in rufe(db, zugriff.auflisten, "tankung")] == [bleibt]
    alle = rufe(db, zugriff.auflisten, "tankung", mit_geloeschten=True)
    assert {e["id"] for e in alle} == {bleibt, weg}


def test_eintraege_eines_fahrzeugs_im_papierkorb_ausgeblendet(db):
    fz = fahrzeug(db)
    anderes = fahrzeug(db)
    tankung = eintrag(db, "tankung", fz)
    sichtbar = eintrag(db, "tankung", anderes)
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext())
    assert [e["id"] for e in rufe(db, zugriff.auflisten, "tankung")] == [sichtbar]
    assert rufe(db, zugriff.auflisten, "tankung", fahrzeug_id=fz) == []
    mit = rufe(db, zugriff.auflisten, "tankung", fahrzeug_id=fz, mit_geloeschten=True)
    assert [e["id"] for e in mit] == [tankung]
    # Der Eintrag selbst bleibt unverändert.
    assert rufe(db, zugriff.lesen, "tankung", tankung)["geloescht_am"] is None


# ------------------------------------------------ Verweise in den Papierkorb
def test_anlegen_bei_fahrzeug_im_papierkorb_abgelehnt(db):
    fz = fahrzeug(db)
    rufe(db, papierkorb.loeschen, "fahrzeug", fz, kontext())
    with pytest.raises(UngueltigeDaten):
        eintrag(db, "tankung", fz)


def test_aendern_auf_fahrzeug_im_papierkorb_abgelehnt(db):
    fz = fahrzeug(db)
    geloescht = fahrzeug(db)
    tankung = eintrag(db, "tankung", fz)
    rufe(db, papierkorb.loeschen, "fahrzeug", geloescht, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.aendern,
            "tankung",
            tankung,
            {"fahrzeug_id": geloescht},
            kontext(),
        )
    assert rufe(db, zugriff.lesen, "tankung", tankung)["fahrzeug_id"] == fz


def test_staffel_im_papierkorb_nicht_verwendbar(db):
    staffel = eintrag(db, "staffel")
    rufe(db, papierkorb.loeschen, "staffel", staffel, kontext())
    with pytest.raises(UngueltigeDaten):
        eintrag(
            db,
            "besitz",
            art="leasing_miete",
            rate_cent=29_900,
            kaufpreis_cent=None,
            km_modell="staffel",
            staffel_id=staffel,
        )


def test_staffel_im_papierkorb_nicht_per_aendern(db):
    staffel = eintrag(db, "staffel")
    besitz = eintrag(
        db,
        "besitz",
        art="leasing_miete",
        rate_cent=29_900,
        kaufpreis_cent=None,
        km_modell="satz",
    )
    rufe(db, papierkorb.loeschen, "staffel", staffel, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.aendern,
            "besitz",
            besitz,
            {"km_modell": "staffel", "staffel_id": staffel},
            kontext(),
        )


def test_regel_im_papierkorb_nicht_verwendbar(db):
    fz = fahrzeug(db)
    regel = eintrag(db, "regel", fz)
    rufe(db, papierkorb.loeschen, "regel", regel, kontext())
    with pytest.raises(UngueltigeDaten):
        eintrag(
            db,
            "kostenposten",
            fz,
            regel_id=regel,
            regel_faellig_am="2030-01-01",
        )


def test_aktive_staffel_und_regel_verwendbar(db):
    fz = fahrzeug(db)
    staffel = eintrag(db, "staffel")
    regel = eintrag(db, "regel", fz)
    eintrag(
        db,
        "besitz",
        fz,
        art="leasing_miete",
        rate_cent=29_900,
        kaufpreis_cent=None,
        km_modell="staffel",
        staffel_id=staffel,
    )
    eintrag(db, "kostenposten", fz, regel_id=regel, regel_faellig_am="2030-01-01")


# ----------------------------------------- Unbekannte Namen und SQL-Zeichen
UNGUELTIGE_TABELLEN = [
    "protokoll",
    "einstellung",
    "berechtigung",
    "sqlite_master",
    "Fahrzeug",
    "",
    "fahrzeug; DROP TABLE fahrzeug",
    "fahrzeug --",
    'fahrzeug"',
]


@pytest.mark.parametrize("tabelle", UNGUELTIGE_TABELLEN)
def test_unbekannte_tabelle_abgewiesen(db, tabelle):
    fz = fahrzeug(db)
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.anlegen, tabelle, grundwerte("fahrzeug"), kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.aendern, tabelle, fz, {"name": "x"}, kontext())
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.lesen, tabelle, fz)
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.auflisten, tabelle)
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["name"] == "Testwagen Blau"


UNGUELTIGE_SPALTEN = [
    "gibt_es_nicht",
    "name = 'x', notiz",
    "name) VALUES ('x'); --",
    'name"',
    "Name",
    "",
]


@pytest.mark.parametrize("spalte", UNGUELTIGE_SPALTEN)
def test_unbekannte_spalte_abgewiesen(db, spalte):
    fz = fahrzeug(db)
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.anlegen,
            "fahrzeug",
            {**grundwerte("fahrzeug"), spalte: "x"},
            kontext(),
        )
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.aendern, "fahrzeug", fz, {spalte: "x"}, kontext())
    assert len(rufe(db, zugriff.auflisten, "fahrzeug")) == 1


SQL_WERTE = [
    "Robert'); DROP TABLE fahrzeug;--",
    "x' OR '1'='1",
    '"; DELETE FROM tankung; --',
    "50 % Rabatt _ ? :name @wert $1",
]


@pytest.mark.parametrize("wert", SQL_WERTE)
def test_sql_zeichen_werden_unveraendert_gespeichert(db, wert):
    fz = fahrzeug(db, name=wert, notiz=wert)
    eintrag(db, "tankung", fz, kommentar=wert)
    gelesen = rufe(db, zugriff.lesen, "fahrzeug", fz)
    assert gelesen["name"] == wert
    assert gelesen["notiz"] == wert
    rufe(db, zugriff.aendern, "fahrzeug", fz, {"notiz": wert + "!"}, kontext())
    assert rufe(db, zugriff.lesen, "fahrzeug", fz)["notiz"] == wert + "!"
    tankungen = rufe(db, zugriff.auflisten, "tankung", fahrzeug_id=fz)
    assert [t["kommentar"] for t in tankungen] == [wert]
    assert len(rufe(db, zugriff.auflisten, "fahrzeug")) == 1


def test_sql_zeichen_in_id_und_filter(db):
    fahrzeug(db)
    boese = "x' OR '1'='1"
    with pytest.raises((NichtGefunden, UngueltigeDaten)):
        rufe(db, zugriff.lesen, "fahrzeug", boese)
    assert rufe(db, zugriff.auflisten, "tankung", fahrzeug_id=boese) == []


# --------------------------------------------------------------- Einstellungen
def test_einstellung_fehlt(db):
    assert rufe(db, zugriff.einstellung_lesen, "unbekannt_probe") is None
    assert rufe(db, zugriff.einstellung_lesen, "unbekannt_probe", standard=7) == 7


@pytest.mark.parametrize(
    "wert", [{"liste": ["a", "b"], "zahl": 3}, ["super_e10", "super_plus"], "text", 5]
)
def test_einstellung_beliebiges_json(db, wert):
    rufe(db, zugriff.einstellung_setzen, "kraftstoffsorten_probe", wert, kontext())
    assert rufe(db, zugriff.einstellung_lesen, "kraftstoffsorten_probe") == wert


def test_einstellung_ueberschreiben(db):
    rufe(db, zugriff.einstellung_setzen, "papierkorb_tage", 10, kontext())
    rufe(db, zugriff.einstellung_setzen, "papierkorb_tage", 20, kontext())
    assert rufe(db, zugriff.einstellung_lesen, "papierkorb_tage") == 20


@pytest.mark.parametrize(
    ("schluessel", "gueltig", "ungueltig"),
    [
        ("papierkorb_tage", [1, 30, 3650], [0, -1, 3651, "30", 1.5, None, [30]]),
        ("protokoll_monate", [1, 24, 120], [0, 121, "24", 2.5, None, {"m": 24}]),
    ],
)
def test_bekannte_einstellungen_geprueft(db, schluessel, gueltig, ungueltig):
    for wert in gueltig:
        rufe(db, zugriff.einstellung_setzen, schluessel, wert, kontext())
        assert rufe(db, zugriff.einstellung_lesen, schluessel) == wert
    for wert in ungueltig:
        with pytest.raises(UngueltigeDaten):
            rufe(db, zugriff.einstellung_setzen, schluessel, wert, kontext())
    assert rufe(db, zugriff.einstellung_lesen, schluessel) == gueltig[-1]


def test_migrationssperre_nicht_ueber_zugriff(db):
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.einstellung_setzen,
            "migration_angehalten",
            {"version": 2},
            kontext(),
        )
    assert rufe(db, zugriff.einstellung_lesen, "migration_angehalten") is None


# -------------------------------------------------------------- Berechtigungen
# Benutzer-IDs im Format der HA-Benutzer-ID (AP3, F11); Werte erfunden.
BENUTZER_X = "0c" * 16
BENUTZER_V = "0d" * 16
BENUTZER_OHNE = "0e" * 16
BENUTZER_Y = "1f" * 16
BENUTZER_Z = "2a" * 16


def _berechtigung(db, benutzer_id):
    # Ohne Eintrag liefert `berechtigung_lesen` None (AP3, AP1 N4).
    return rufe(db, zugriff.berechtigung_lesen, benutzer_id)


def test_berechtigung_setzen_lesen_entfernen(db):
    assert _berechtigung(db, BENUTZER_X) is None
    rufe(db, zugriff.berechtigung_setzen, BENUTZER_X, True, False, kontext())
    gelesen = rufe(db, zugriff.berechtigung_lesen, BENUTZER_X)
    assert gelesen["erfassen"] is True
    assert gelesen["finanzdetails"] is False
    rufe(db, zugriff.berechtigung_setzen, BENUTZER_X, False, True, kontext())
    gelesen = rufe(db, zugriff.berechtigung_lesen, BENUTZER_X)
    assert gelesen["erfassen"] is False
    assert gelesen["finanzdetails"] is True
    rufe(db, zugriff.berechtigung_entfernen, BENUTZER_X, kontext())
    assert _berechtigung(db, BENUTZER_X) is None


def test_berechtigung_entfernen_ohne_eintrag(db):
    rufe(db, zugriff.berechtigung_setzen, BENUTZER_V, True, True, kontext())
    vorher = rufe(db, protokoll.lesen, "berechtigung")
    with pytest.raises(NichtGefunden):
        rufe(db, zugriff.berechtigung_entfernen, BENUTZER_OHNE, kontext())
    assert rufe(db, protokoll.lesen, "berechtigung") == vorher
    assert _berechtigung(db, BENUTZER_V) is not None


def test_berechtigung_mit_zeit_und_bearbeiter(db):
    zeitpunkt = datetime(2030, 5, 1, 12, 0, tzinfo=MEZ)
    rufe(
        db,
        zugriff.berechtigung_setzen,
        BENUTZER_Y,
        True,
        True,
        kontext(benutzer="admin-1", zeitpunkt=zeitpunkt),
    )
    gelesen = rufe(db, zugriff.berechtigung_lesen, BENUTZER_Y)
    assert gelesen["geaendert_von"] == "admin-1"
    assert als_utc(gelesen["geaendert_am"]) == zeitpunkt


@pytest.mark.parametrize(
    ("erfassen", "finanzdetails"),
    [(2, False), (True, -1), (1, True), (True, 0), ("ja", True), (None, False)],
)
def test_berechtigung_nur_ja_nein(db, erfassen, finanzdetails):
    with pytest.raises(UngueltigeDaten):
        rufe(
            db,
            zugriff.berechtigung_setzen,
            BENUTZER_Z,
            erfassen,
            finanzdetails,
            kontext(),
        )
    assert _berechtigung(db, BENUTZER_Z) is None
