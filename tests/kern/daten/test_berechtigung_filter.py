"""AP3 Teil A: Feldfilter für Datensätze, Listen und das Checkheft.

Sollwerte aus `arbeitspakete/AP03.md`, Tabelle „Feldfilter für Datensätze“.
"""

from __future__ import annotations

import copy
import logging

import pytest

from custom_components.car_cost_pilot.kern.daten import berechtigung as B

from .hilfen_berechtigung import (
    ADMIN_ID,
    AUSWAHLLISTEN,
    BEIDE_ID,
    ERFASSER_ID,
    FINANZ_ID,
    FINANZFELDER_BESITZ,
    FREMD_ID,
    KONFIGURATIONSFELDER_FAHRZEUG,
    PROFIL_NAMEN,
    PROFILE,
    berechtigungseintrag,
    datensatz,
    einstellung,
    profil,
    protokolleintrag,
)

# Spalten der Tabelle: Verwalten, Erfassen + Finanzdetails, nur Erfassen,
# nur Finanzdetails, kein Recht
ALLES = "alles"
OHNE_KONFIG = "ohne_konfig"
OHNE_FINANZ = "ohne_finanz"
EIGENE = "eigene"
AUSWAHL = "auswahl"
FELDFILTER = {
    "fahrzeug": (ALLES, ALLES, ALLES, OHNE_KONFIG, None),
    "besitz": (ALLES, ALLES, OHNE_FINANZ, ALLES, None),
    "staffel": (ALLES, ALLES, None, ALLES, None),
    "regel": (ALLES, ALLES, None, ALLES, None),
    "restwert": (ALLES, ALLES, None, ALLES, None),
    "tankung": (ALLES, ALLES, ALLES, ALLES, None),
    "ladung": (ALLES, ALLES, ALLES, ALLES, None),
    "bordcomputer": (ALLES, ALLES, ALLES, ALLES, None),
    "kostenposten": (ALLES, ALLES, EIGENE, ALLES, None),
    "einstellung": (ALLES, AUSWAHL, AUSWAHL, None, None),
    "berechtigung": (ALLES, None, None, None, None),
    "protokoll": (ALLES, None, None, None, None),
}
SPALTE = {
    "admin_ohne_eintrag": 0,
    "admin_mit_eintrag_00": 0,
    "erfassen_und_finanzdetails": 1,
    "nur_erfassen": 2,
    "nur_finanzdetails": 3,
    "kein_eintrag": 4,
    "eintrag_00": 4,
}


def _zeilen(tabelle: str, benutzer_id: str) -> list[dict]:
    """Beispielzeilen je Tabelle: fremde und eigene Einträge."""
    if tabelle == "einstellung":
        return [
            einstellung(schluessel)
            for schluessel in (*sorted(AUSWAHLLISTEN), "papierkorb_tage")
        ] + [einstellung("sync_stand", {"last_sequence": 4711})]
    if tabelle == "berechtigung":
        return [berechtigungseintrag()]
    if tabelle == "protokoll":
        return [protokolleintrag()]
    return [
        datensatz(tabelle),
        datensatz(tabelle, erstellt_von=benutzer_id),
        datensatz(tabelle, erstellt_von=None),
    ]


def _soll(tabelle: str, name: str, zeile: dict, benutzer_id: str) -> dict | None:
    regel = FELDFILTER[tabelle][SPALTE[name]]
    if regel is None:
        return None
    if regel == ALLES:
        return dict(zeile)
    if regel == OHNE_KONFIG:
        return {
            k: v for k, v in zeile.items() if k not in KONFIGURATIONSFELDER_FAHRZEUG
        }
    if regel == OHNE_FINANZ:
        return {k: v for k, v in zeile.items() if k not in FINANZFELDER_BESITZ}
    if regel == EIGENE:
        return dict(zeile) if zeile["erstellt_von"] == benutzer_id else None
    assert regel == AUSWAHL
    return dict(zeile) if zeile["schluessel"] in AUSWAHLLISTEN else None


MATRIX = [(tabelle, name) for tabelle in sorted(FELDFILTER) for name in PROFIL_NAMEN]


@pytest.mark.parametrize(("tabelle", "name"), MATRIX)
def test_feldfilter_je_tabelle_und_profil(tabelle, name):
    p = profil(name)
    for zeile in _zeilen(tabelle, p.benutzer_id):
        vorher = copy.deepcopy(zeile)
        ergebnis = B.datensatz_filtern(p.benutzer, p.rechte, tabelle, zeile)
        assert ergebnis == _soll(tabelle, name, vorher, p.benutzer_id)
        assert zeile == vorher
        if ergebnis is not None:
            assert type(ergebnis) is dict
            assert ergebnis is not zeile


@pytest.mark.parametrize(("tabelle", "name"), MATRIX)
def test_listenfilter_je_tabelle_und_profil(tabelle, name):
    p = profil(name)
    zeilen = _zeilen(tabelle, p.benutzer_id)
    vorher = copy.deepcopy(zeilen)
    ergebnis = B.liste_filtern(p.benutzer, p.rechte, tabelle, zeilen)
    soll = [_soll(tabelle, name, z, p.benutzer_id) for z in vorher]
    assert ergebnis == [s for s in soll if s is not None]
    assert type(ergebnis) is list
    assert zeilen == vorher


# ------------------------------------------------------------ Einzelregeln
@pytest.mark.parametrize("name", ["nur_erfassen", "kein_eintrag", "eintrag_00"])
def test_besitz_ohne_finanzdetails_ohne_finanzfelder(name):
    p = profil(name)
    zeile = datensatz("besitz")
    ergebnis = B.datensatz_filtern(p.benutzer, p.rechte, "besitz", zeile)
    if ergebnis is None:
        assert not p.rechte.zugriff
        return
    assert FINANZFELDER_BESITZ.isdisjoint(ergebnis)
    assert "laufleistung_bezug" not in ergebnis
    assert "vereinbarte_laufleistung_km" not in ergebnis
    # Km bei Beginn und Metaspalten bleiben (F7, Anforderungen Gruppe 1).
    for spalte in ("km_beginn", "beginn", "ende", "art", "erstellt_von", "erstellt_am"):
        assert ergebnis[spalte] == zeile[spalte]


def test_finanzfelder_werden_entfernt_nicht_geleert():
    p = profil("nur_erfassen")
    zeile = datensatz("besitz")
    ergebnis = B.datensatz_filtern(p.benutzer, p.rechte, "besitz", zeile)
    for feld in FINANZFELDER_BESITZ:
        assert feld not in ergebnis
    assert None not in [ergebnis.get(f, "fehlt") for f in FINANZFELDER_BESITZ]


def test_nur_finanzdetails_belege_sichtbar_ohne_konfiguration_und_einstellungen():
    p = profil("nur_finanzdetails")
    for tabelle in ("tankung", "ladung", "bordcomputer"):
        zeile = datensatz(tabelle)
        assert B.datensatz_filtern(p.benutzer, p.rechte, tabelle, zeile) == zeile
    fz = B.datensatz_filtern(p.benutzer, p.rechte, "fahrzeug", datensatz("fahrzeug"))
    assert KONFIGURATIONSFELDER_FAHRZEUG.isdisjoint(fz)
    for spalte in (
        "name",
        "hersteller",
        "modell",
        "antrieb",
        "kraftstoffart",
        "kennzeichen",
        "fin",
        "baujahr",
        "tankvolumen_ml",
        "akku_netto_wh",
        "notiz",
    ):
        assert spalte in fz
    for schluessel in (*AUSWAHLLISTEN, "papierkorb_tage", "protokoll_monate"):
        zeile = einstellung(schluessel)
        assert B.datensatz_filtern(p.benutzer, p.rechte, "einstellung", zeile) is None


@pytest.mark.parametrize("name", ["nur_erfassen", "erfassen_und_finanzdetails"])
def test_einstellungen_fuer_erfassen_nur_auswahllisten(name):
    p = profil(name)
    zeilen = [
        einstellung(s)
        for s in (
            "auswahl_tags",
            "papierkorb_tage",
            "auswahl_unterarten",
            "protokoll_monate",
            "migration_angehalten",
            "auswahl_kraftstoffsorten",
            "auswahl_kategorien",
            "sync_stand",
            "Auswahl_tags",
            "auswahl_tags_x",
        )
    ]
    ergebnis = B.liste_filtern(p.benutzer, p.rechte, "einstellung", zeilen)
    assert [e["schluessel"] for e in ergebnis] == [
        "auswahl_tags",
        "auswahl_unterarten",
        "auswahl_kraftstoffsorten",
        "auswahl_kategorien",
    ]


def test_einstellungen_fuer_nur_finanzdetails_nur_auswahllisten():
    p = profil("nur_finanzdetails")
    zeilen = [einstellung(s) for s in ("auswahl_tags", "papierkorb_tage")]
    ergebnis = B.liste_filtern(p.benutzer, p.rechte, "einstellung", zeilen)
    assert [e["schluessel"] for e in ergebnis] == ["auswahl_tags"]


def test_nur_eigene_kostenposten_fuer_erfassen():
    p = profil("nur_erfassen")
    eigen_1 = datensatz("kostenposten", id="kp-1", erstellt_von=ERFASSER_ID)
    fremd = datensatz("kostenposten", id="kp-2", erstellt_von=FREMD_ID)
    regel = datensatz("kostenposten", id="kp-3", erstellt_von=None, status="offen")
    admin = datensatz("kostenposten", id="kp-4", erstellt_von=ADMIN_ID)
    eigen_2 = datensatz("kostenposten", id="kp-5", erstellt_von=ERFASSER_ID)
    ergebnis = B.liste_filtern(
        p.benutzer, p.rechte, "kostenposten", [eigen_1, fremd, regel, admin, eigen_2]
    )
    assert ergebnis == [eigen_1, eigen_2]
    # Eigene Posten vollständig, auch mit Betrag und Positionen.
    assert ergebnis[0]["betrag_cent"] == 7000
    assert ergebnis[0]["positionen"] == eigen_1["positionen"]


@pytest.mark.parametrize("name", ["nur_finanzdetails", "erfassen_und_finanzdetails"])
def test_mit_finanzdetails_alle_kostenposten(name):
    p = profil(name)
    zeilen = [
        datensatz("kostenposten", erstellt_von=FREMD_ID),
        datensatz("kostenposten", erstellt_von=None),
        datensatz("kostenposten", erstellt_von=p.benutzer_id),
    ]
    assert B.liste_filtern(p.benutzer, p.rechte, "kostenposten", zeilen) == zeilen


UNBEKANNTE_TABELLEN = [
    "",
    "Fahrzeug",
    "fahrzeug ",
    "sqlite_master",
    "schema",
    "fahrzeug; DROP TABLE fahrzeug",
    "checkheft",
    None,
]


@pytest.mark.parametrize("tabelle", UNBEKANNTE_TABELLEN)
@pytest.mark.parametrize("name", PROFIL_NAMEN)
def test_unbekannte_tabelle_nicht_sichtbar(name, tabelle):
    p = profil(name)
    zeile = datensatz("fahrzeug")
    assert B.datensatz_filtern(p.benutzer, p.rechte, tabelle, zeile) is None
    assert B.liste_filtern(p.benutzer, p.rechte, tabelle, [zeile, zeile]) == []


def test_ergebnis_unabhaengig_von_der_eingabe():
    p = profil("nur_erfassen")
    zeile = datensatz("besitz")
    ergebnis = B.datensatz_filtern(p.benutzer, p.rechte, "besitz", zeile)
    ergebnis["notiz_neu"] = "x"
    ergebnis["km_beginn"] = 99
    assert "notiz_neu" not in zeile
    assert zeile["km_beginn"] == 12
    admin = profil("admin_ohne_eintrag")
    voll = B.datensatz_filtern(admin.benutzer, admin.rechte, "besitz", zeile)
    voll["kaufpreis_cent"] = 1
    assert zeile["kaufpreis_cent"] == "besitz-kaufpreis_cent"


def test_listenfilter_behaelt_reihenfolge():
    p = profil("erfassen_und_finanzdetails")
    zeilen = [datensatz("tankung", id=f"tk-{i:03d}", km=1000 + i) for i in range(50)]
    ergebnis = B.liste_filtern(p.benutzer, p.rechte, "tankung", zeilen[::-1])
    assert [e["id"] for e in ergebnis] == [f"tk-{i:03d}" for i in reversed(range(50))]


def test_listenfilter_leere_liste():
    p = profil("admin_ohne_eintrag")
    assert B.liste_filtern(p.benutzer, p.rechte, "fahrzeug", []) == []


# --------------------------------------------------------------- Checkheft
def _checkheft_ohne_kosten(zeile: dict) -> dict:
    soll = {k: v for k, v in zeile.items() if k != "betrag_cent"}
    if zeile.get("positionen") is not None:
        soll["positionen"] = [
            {"bezeichnung": pos["bezeichnung"]} for pos in zeile["positionen"]
        ]
    return soll


CHECKHEFT = {
    "admin_ohne_eintrag": ALLES,
    "admin_mit_eintrag_00": ALLES,
    "erfassen_und_finanzdetails": ALLES,
    "nur_finanzdetails": ALLES,
    "nur_erfassen": "ohne_kosten",
    "kein_eintrag": None,
    "eintrag_00": None,
}


@pytest.mark.parametrize("name", PROFIL_NAMEN)
@pytest.mark.parametrize("erstellt_von", [FREMD_ID, None, "eigen"])
@pytest.mark.parametrize("mit_positionen", [True, False])
def test_checkheft_je_profil(name, erstellt_von, mit_positionen):
    p = profil(name)
    zeile = datensatz(
        "kostenposten",
        erstellt_von=p.benutzer_id if erstellt_von == "eigen" else erstellt_von,
    )
    if not mit_positionen:
        zeile["positionen"] = None
    vorher = copy.deepcopy(zeile)
    ergebnis = B.checkheft_filtern(p.benutzer, p.rechte, zeile)
    regel = CHECKHEFT[name]
    if regel is None:
        assert ergebnis is None
    elif regel == ALLES:
        assert ergebnis == vorher
        assert ergebnis is not zeile
    else:
        assert ergebnis == _checkheft_ohne_kosten(vorher)
        assert "betrag_cent" not in ergebnis
        for position in ergebnis["positionen"] or []:
            assert set(position) == {"bezeichnung"}
    # Eingabe einschließlich der verschachtelten Positionen unverändert
    assert zeile == vorher


def test_checkheft_ohne_finanzdetails_keine_betraege_irgendwo():
    p = profil("nur_erfassen")
    zeile = datensatz("kostenposten", erstellt_von=FREMD_ID)
    ergebnis = B.checkheft_filtern(p.benutzer, p.rechte, zeile)

    def betraege(wert):
        if isinstance(wert, dict):
            for k, v in wert.items():
                assert k != "betrag_cent"
                betraege(v)
        elif isinstance(wert, list):
            for v in wert:
                betraege(v)

    betraege(ergebnis)
    assert [pos["bezeichnung"] for pos in ergebnis["positionen"]] == [
        "Motoröl",
        "Filter",
    ]


def test_checkheft_positionen_der_eingabe_bleiben():
    p = profil("nur_erfassen")
    zeile = datensatz("kostenposten", erstellt_von=FREMD_ID)
    positionen = zeile["positionen"]
    erste = positionen[0]
    ergebnis = B.checkheft_filtern(p.benutzer, p.rechte, zeile)
    ergebnis["positionen"][0]["bezeichnung"] = "geändert"
    assert zeile["positionen"] is positionen
    assert erste == {"bezeichnung": "Motoröl", "betrag_cent": 5000}


# ---------------------------------------------------------------- Kein Log
def test_filter_schreiben_kein_log(caplog):
    caplog.set_level(logging.DEBUG)
    for p in PROFILE:
        for tabelle in FELDFILTER:
            B.liste_filtern(
                p.benutzer, p.rechte, tabelle, _zeilen(tabelle, p.benutzer_id)
            )
        B.checkheft_filtern(p.benutzer, p.rechte, datensatz("kostenposten"))
        B.datensatz_filtern(p.benutzer, p.rechte, "unbekannt", {})
    assert caplog.records == []


def test_hilfe_datensatz_ohne_metaspalten():
    """Voraussetzung: Die Hilfe ergänzt Metaspalten nur dort, wo das Schema sie hat."""
    zeile = datensatz("einstellung")
    assert "erstellt_von" not in zeile
    assert "geloescht_am" not in zeile
    assert datensatz("tankung")["erstellt_von"] == FREMD_ID


def test_ids_der_profile_unterschiedlich():
    """Voraussetzung der Tests zu eigenen Datensätzen."""
    assert len({ADMIN_ID, ERFASSER_ID, FINANZ_ID, BEIDE_ID, FREMD_ID}) == 5
