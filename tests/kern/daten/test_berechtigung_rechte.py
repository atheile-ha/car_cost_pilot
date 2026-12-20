"""AP3 Teil A: Benutzer, Rechte, Vorgänge, Rechteprüfung, Fehler und Architektur.

Sollwerte aus `arbeitspakete/AP03.md`, Tabelle „Anforderungen und Vorgänge“.
"""

from __future__ import annotations

import ast
import dataclasses
import enum
import logging
import types
from pathlib import Path

import pytest

from custom_components.car_cost_pilot.kern.daten import berechtigung, zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import (
    DatenbankFehler,
    KeinZugriff,
    NichtGefunden,
    UngueltigeDaten,
)

from .hilfen import kontext, rufe
from .hilfen_berechtigung import (
    ADMIN_ID,
    ADMINS,
    ERFASSER_ID,
    FINANZ_ID,
    OHNE_RECHT,
    PROFIL_NAMEN,
    PROFILE,
    profil,
)

B = berechtigung
A = berechtigung.Anforderung

# Tabelle „Anforderungen und Vorgänge“ (AP03.md)
SOLL_VORGAENGE = {
    "rechte_eigene": "JEDER",
    "fahrzeuge_lesen": "ERFASSEN_ODER_FINANZDETAILS",
    "auswahllisten_lesen": "ERFASSEN_ODER_FINANZDETAILS",
    "kennzahlen_lesen": "ERFASSEN_ODER_FINANZDETAILS",
    "checkheft_lesen": "ERFASSEN_ODER_FINANZDETAILS",
    "belege_lesen": "ERFASSEN_ODER_FINANZDETAILS",
    "belege_schreiben": "ERFASSEN",
    "kostenposten_lesen": "ERFASSEN_ODER_FINANZDETAILS",
    "kostenposten_schreiben": "ERFASSEN",
    "offene_posten_bestaetigen": "ERFASSEN_UND_FINANZDETAILS",
    "eigene_einstellungen": "ERFASSEN_ODER_FINANZDETAILS",
    "kosten_lesen": "FINANZDETAILS",
    "haushalt_lesen": "FINANZDETAILS",
    "finanzstammdaten_lesen": "FINANZDETAILS",
    "excel_bericht": "FINANZDETAILS",
    "stammdaten_schreiben": "VERWALTEN",
    "einstellungen_verwalten": "VERWALTEN",
    "berechtigungen_verwalten": "VERWALTEN",
    "protokoll_lesen": "VERWALTEN",
    "papierkorb_verwalten": "VERWALTEN",
    "export_import": "VERWALTEN",
    "migration": "VERWALTEN",
}

# Erfüllt je Anforderung und Profil (Reihenfolge wie PROFILE):
# Admin ohne Eintrag, Admin 0/0, kein Eintrag, Eintrag 0/0, nur Erfassen,
# nur Finanzdetails, Erfassen + Finanzdetails
SOLL_ERFUELLT = {
    "JEDER": (True, True, True, True, True, True, True),
    "ERFASSEN": (True, True, False, False, True, False, True),
    "FINANZDETAILS": (True, True, False, False, False, True, True),
    "ERFASSEN_ODER_FINANZDETAILS": (True, True, False, False, True, True, True),
    "ERFASSEN_UND_FINANZDETAILS": (True, True, False, False, False, False, True),
    "VERWALTEN": (True, True, False, False, False, False, False),
}


def _soll(anforderung: str, profilname: str) -> bool:
    return SOLL_ERFUELLT[anforderung][PROFIL_NAMEN.index(profilname)]


# ---------------------------------------------------------------- Ausnahme
def test_kein_zugriff_erbt_von_datenbankfehler():
    assert issubclass(KeinZugriff, DatenbankFehler)


def test_kein_zugriff_feste_meldung():
    with pytest.raises(KeinZugriff) as fehler:
        B.pruefen(profil("kein_eintrag").rechte, "kosten_lesen")
    assert str(fehler.value) == "Keine Berechtigung."


# ---------------------------------------------------------------- Benutzer
def test_benutzer_gueltig():
    benutzer = B.Benutzer(id=ADMIN_ID, admin=True)
    assert benutzer.id == ADMIN_ID
    assert benutzer.admin is True
    assert B.Benutzer(ERFASSER_ID, False).admin is False


def test_benutzer_frozen_mit_slots():
    assert dataclasses.is_dataclass(B.Benutzer)
    assert B.Benutzer.__dataclass_params__.frozen is True
    assert hasattr(B.Benutzer, "__slots__")
    benutzer = B.Benutzer(ERFASSER_ID, False)
    with pytest.raises(dataclasses.FrozenInstanceError):
        benutzer.admin = True


UNGUELTIGE_IDS = [
    "",
    "e1" * 15 + "e",  # 31 Zeichen
    "e1" * 16 + "e",  # 33 Zeichen
    "E1" * 16,  # Großbuchstaben
    "e1" * 15 + " e",  # Leerzeichen
    "e1" * 15 + "-e",  # Sonderzeichen
    "e1" * 15 + "g1",  # kein Hex-Zeichen
    "e1" * 15 + "'1",
    "e1" * 15 + "\n1",
    " " + "e1" * 16,
    "e1" * 16 + "\n",
    None,
    12345,
    b"e1" * 16,
]


@pytest.mark.parametrize("benutzer_id", UNGUELTIGE_IDS)
def test_benutzer_ungueltige_id(benutzer_id):
    with pytest.raises(UngueltigeDaten) as fehler:
        B.Benutzer(id=benutzer_id, admin=False)
    assert str(fehler.value) == "Ungültige Benutzer-ID."


@pytest.mark.parametrize("admin", [1, 0, "True", None, "ja"])
def test_benutzer_admin_muss_wahrheitswert_sein(admin):
    with pytest.raises(UngueltigeDaten):
        B.Benutzer(id=ERFASSER_ID, admin=admin)


# ------------------------------------------------------------------ Rechte
def test_rechte_frozen_mit_slots():
    assert dataclasses.is_dataclass(B.Rechte)
    assert B.Rechte.__dataclass_params__.frozen is True
    assert hasattr(B.Rechte, "__slots__")
    with pytest.raises(dataclasses.FrozenInstanceError):
        B.KEINE.erfassen = True


def test_rechte_felder_und_keine():
    rechte = B.Rechte(verwalten=False, erfassen=True, finanzdetails=False)
    assert (rechte.verwalten, rechte.erfassen, rechte.finanzdetails) == (
        False,
        True,
        False,
    )
    assert B.Rechte(False, False, False) == B.KEINE


@pytest.mark.parametrize(
    ("werte", "zugriff_"),
    [
        ((False, False, False), False),
        ((True, False, False), True),
        ((False, True, False), True),
        ((False, False, True), True),
        ((True, True, True), True),
    ],
)
def test_rechte_zugriff(werte, zugriff_):
    assert B.Rechte(*werte).zugriff is zugriff_


def test_keine_ohne_zugriff():
    assert B.KEINE.zugriff is False


@pytest.mark.parametrize("name", PROFIL_NAMEN)
def test_rechte_ermitteln_je_profil(name):
    p = profil(name)
    assert p.rechte == B.Rechte(*p.soll)


@pytest.mark.parametrize("p", ADMINS, ids=lambda p: p.name)
def test_admin_immer_alle_rechte(p):
    assert p.rechte == B.Rechte(True, True, True)


def test_kein_admin_nie_verwalten():
    benutzer = B.Benutzer(ERFASSER_ID, False)
    rechte = B.rechte_ermitteln(benutzer, {"erfassen": True, "finanzdetails": True})
    assert rechte == B.Rechte(False, True, True)
    assert rechte.verwalten is False


def test_kein_eintrag_ergibt_keine():
    assert B.rechte_ermitteln(B.Benutzer(ERFASSER_ID, False), None) == B.KEINE


@pytest.mark.parametrize("wert", [1, "1", "true", "True", None, 2, [True], object()])
@pytest.mark.parametrize("recht", ["erfassen", "finanzdetails"])
def test_nur_genau_true_ergibt_recht(recht, wert):
    andere = "finanzdetails" if recht == "erfassen" else "erfassen"
    benutzer = B.Benutzer(ERFASSER_ID, False)
    rechte = B.rechte_ermitteln(benutzer, {recht: wert, andere: True})
    assert getattr(rechte, recht) is False
    assert getattr(rechte, andere) is True
    assert rechte.verwalten is False


@pytest.mark.parametrize("fehlt", ["erfassen", "finanzdetails"])
def test_fehlender_schluessel_ergibt_kein_recht(fehlt):
    andere = "finanzdetails" if fehlt == "erfassen" else "erfassen"
    rechte = B.rechte_ermitteln(B.Benutzer(ERFASSER_ID, False), {andere: True})
    assert getattr(rechte, fehlt) is False
    assert getattr(rechte, andere) is True


def test_leerer_eintrag_ergibt_keine():
    assert B.rechte_ermitteln(B.Benutzer(ERFASSER_ID, False), {}) == B.KEINE


def test_eintrag_als_beliebiges_mapping():
    eintrag = types.MappingProxyType({"erfassen": True, "finanzdetails": False})
    rechte = B.rechte_ermitteln(B.Benutzer(ERFASSER_ID, False), eintrag)
    assert rechte == B.Rechte(False, True, False)


# ---------------------------------------------------------- Rechte laden
class _KeineDatenbank:
    """Jeder Zugriff auf die Verbindung schlägt fehl."""

    def __getattr__(self, name):
        raise AssertionError(f"Datenbank gelesen: {name}")


def test_attrappe_ohne_datenbank_meldet_jeden_zugriff():
    """Voraussetzung: Die Attrappe erkennt einen Lesezugriff wirklich."""
    with pytest.raises(AssertionError, match="execute"):
        _KeineDatenbank().execute("SELECT 1")
    with pytest.raises(AssertionError):
        B.rechte_laden(_KeineDatenbank(), B.Benutzer(ERFASSER_ID, False))


def test_rechte_laden_admin_ohne_datenbankzugriff():
    admin = B.Benutzer(ADMIN_ID, True)
    assert B.rechte_laden(_KeineDatenbank(), admin) == B.Rechte(True, True, True)


def test_rechte_laden_admin_mit_echter_datenbank(db):
    rufe(db, zugriff.berechtigung_setzen, ADMIN_ID, False, False, kontext())
    admin = B.Benutzer(ADMIN_ID, True)
    assert rufe(db, B.rechte_laden, admin) == B.Rechte(True, True, True)


def test_rechte_laden_ohne_eintrag(db):
    benutzer = B.Benutzer(ERFASSER_ID, False)
    assert rufe(db, B.rechte_laden, benutzer) == B.KEINE


def test_rechte_laden_sofort_wirksam(db):
    benutzer = B.Benutzer(ERFASSER_ID, False)
    rufe(db, zugriff.berechtigung_setzen, ERFASSER_ID, True, False, kontext())
    assert rufe(db, B.rechte_laden, benutzer) == B.Rechte(False, True, False)
    rufe(db, zugriff.berechtigung_setzen, ERFASSER_ID, True, True, kontext())
    assert rufe(db, B.rechte_laden, benutzer) == B.Rechte(False, True, True)
    rufe(db, zugriff.berechtigung_setzen, ERFASSER_ID, False, True, kontext())
    assert rufe(db, B.rechte_laden, benutzer) == B.Rechte(False, False, True)
    rufe(db, zugriff.berechtigung_entfernen, ERFASSER_ID, kontext())
    assert rufe(db, B.rechte_laden, benutzer) == B.KEINE


def test_rechte_laden_nur_eigener_eintrag(db):
    rufe(db, zugriff.berechtigung_setzen, FINANZ_ID, True, True, kontext())
    benutzer = B.Benutzer(ERFASSER_ID, False)
    assert rufe(db, B.rechte_laden, benutzer) == B.KEINE
    assert rufe(db, B.rechte_laden, B.Benutzer(FINANZ_ID, False)) == B.Rechte(
        False, True, True
    )


def test_rechte_laden_entzug_ohne_zwischenspeicher(db):
    """F8: Ein entzogenes Recht wirkt bei der nächsten Anfrage."""
    benutzer = B.Benutzer(ERFASSER_ID, False)
    rufe(db, zugriff.berechtigung_setzen, ERFASSER_ID, True, True, kontext())
    for _ in range(3):
        assert B.darf(rufe(db, B.rechte_laden, benutzer), "kosten_lesen")
    rufe(db, zugriff.berechtigung_setzen, ERFASSER_ID, True, False, kontext())
    assert not B.darf(rufe(db, B.rechte_laden, benutzer), "kosten_lesen")


# ------------------------------------------------------ Anforderungen
def test_anforderung_genau_sechs_werte():
    assert issubclass(A, enum.Enum)
    assert {a.name for a in A} == set(SOLL_ERFUELLT)


@pytest.mark.parametrize("name", PROFIL_NAMEN)
@pytest.mark.parametrize("anforderung", sorted(SOLL_ERFUELLT))
def test_erfuellt_je_profil(anforderung, name):
    rechte = profil(name).rechte
    assert B.erfuellt(rechte, A[anforderung]) is _soll(anforderung, name)


def test_jeder_auch_ohne_recht():
    assert B.erfuellt(B.KEINE, A.JEDER) is True


# --------------------------------------------------------------- Vorgänge
def test_vorgaenge_genau_die_tabelle():
    assert set(B.VORGAENGE) == set(SOLL_VORGAENGE)
    for vorgang, anforderung in SOLL_VORGAENGE.items():
        assert B.VORGAENGE[vorgang] is A[anforderung], vorgang


def test_vorgaenge_unveraenderlich():
    assert isinstance(B.VORGAENGE, types.MappingProxyType)
    with pytest.raises(TypeError):
        B.VORGAENGE["neu"] = A.JEDER
    with pytest.raises(TypeError):
        B.VORGAENGE["rechte_eigene"] = A.VERWALTEN
    assert B.VORGAENGE["rechte_eigene"] is A.JEDER


RECHTEMATRIX = [
    (vorgang, name) for vorgang in sorted(SOLL_VORGAENGE) for name in PROFIL_NAMEN
]


@pytest.mark.parametrize(("vorgang", "name"), RECHTEMATRIX)
def test_rechtematrix(vorgang, name):
    rechte = profil(name).rechte
    soll = _soll(SOLL_VORGAENGE[vorgang], name)
    assert B.darf(rechte, vorgang) is soll
    if soll:
        assert B.pruefen(rechte, vorgang) is None
    else:
        with pytest.raises(KeinZugriff):
            B.pruefen(rechte, vorgang)


UNBEKANNTE_VORGAENGE = [
    "",
    "unbekannt",
    "Fahrzeuge_lesen",
    "fahrzeuge_lesen ",
    "fahrzeug_lesen",
    "rechte_eigene; --",
    "__class__",
    None,
    42,
]


@pytest.mark.parametrize("vorgang", UNBEKANNTE_VORGAENGE)
@pytest.mark.parametrize("name", PROFIL_NAMEN)
def test_unbekannter_vorgang_abgelehnt(name, vorgang):
    rechte = profil(name).rechte
    with pytest.raises(KeinZugriff):
        B.pruefen(rechte, vorgang)
    assert B.darf(rechte, vorgang) is False


@pytest.mark.parametrize("vorgang", ["", "geheim_4711", "migration_x"])
def test_meldung_ohne_vorgang(vorgang):
    for name in PROFIL_NAMEN:
        with pytest.raises(KeinZugriff) as fehler:
            B.pruefen(profil(name).rechte, vorgang)
        assert str(fehler.value) == "Keine Berechtigung."


@pytest.mark.parametrize("p", OHNE_RECHT, ids=lambda p: p.name)
def test_meldung_ohne_benutzer_und_vorgang(p):
    with pytest.raises(KeinZugriff) as fehler:
        B.pruefen(p.rechte, "stammdaten_schreiben")
    meldung = str(fehler.value)
    assert meldung == "Keine Berechtigung."
    assert p.benutzer_id not in meldung
    assert "stammdaten" not in meldung
    for teil in fehler.value.args:
        assert "stammdaten" not in str(teil)
        assert p.benutzer_id not in str(teil)


# ------------------------------------------------------- Feste Konstanten
@pytest.mark.parametrize(
    "name",
    ["FINANZFELDER_BESITZ", "KONFIGURATIONSFELDER_FAHRZEUG", "AUSWAHLLISTEN"],
)
def test_feldlisten_unveraenderlich(name):
    assert isinstance(getattr(B, name), frozenset)


def test_feldlisten_inhalt():
    from .hilfen_berechtigung import (
        AUSWAHLLISTEN,
        FINANZFELDER_BESITZ,
        KONFIGURATIONSFELDER_FAHRZEUG,
    )

    assert B.FINANZFELDER_BESITZ == FINANZFELDER_BESITZ
    assert B.KONFIGURATIONSFELDER_FAHRZEUG == KONFIGURATIONSFELDER_FAHRZEUG
    assert B.AUSWAHLLISTEN == AUSWAHLLISTEN


# ------------------------------------------------------------- Architektur
QUELLE = (
    Path(__file__).resolve().parents[3]
    / "custom_components"
    / "car_cost_pilot"
    / "kern"
    / "daten"
    / "berechtigung.py"
)
VERBOTEN = {"homeassistant", "sqlite3", "logging"}


def _importe_pruefen(text: str) -> None:
    baum = ast.parse(text)
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Import):
            for alias in knoten.names:
                teile = alias.name.split(".")
                assert teile[0] not in VERBOTEN, alias.name
                assert "rechnen" not in teile, alias.name
        elif isinstance(knoten, ast.ImportFrom):
            teile = (knoten.module or "").split(".")
            if knoten.level == 0:
                assert teile[0] not in VERBOTEN, knoten.module
            assert "rechnen" not in teile, knoten.module
            for alias in knoten.names:
                assert alias.name != "rechnen", alias.name
                assert alias.name not in VERBOTEN, alias.name
        elif isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Name):
            assert knoten.func.id != "print"
        elif isinstance(knoten, ast.Attribute):
            assert knoten.attr != "getLogger"


def test_modul_ohne_ha_sqlite_rechenkern_und_log():
    _importe_pruefen(QUELLE.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "quelltext",
    [
        "import homeassistant",
        "from homeassistant.core import HomeAssistant",
        "import sqlite3",
        "import logging",
        "from ..rechnen import typen",
        "from ..rechnen.typen import HINWEIS_CODES",
        "from .. import rechnen",
        "from custom_components.car_cost_pilot.kern.rechnen import typen",
        "import custom_components.car_cost_pilot.kern.rechnen.typen",
        "print('x')",
        "x = y.getLogger(__name__)",
    ],
)
def test_importpruefung_erkennt_verstoesse(quelltext):
    with pytest.raises(AssertionError):
        _importe_pruefen(quelltext)


def test_importpruefung_laesst_erlaubtes_zu():
    _importe_pruefen(
        "from __future__ import annotations\n"
        "import types\n"
        "from . import zugriff\n"
        "from .fehler import KeinZugriff\n"
    )


def test_modul_schreibt_kein_log(caplog):
    caplog.set_level(logging.DEBUG)
    for p in PROFILE:
        rechte = p.rechte
        for vorgang in [*SOLL_VORGAENGE, "unbekannt"]:
            B.darf(rechte, vorgang)
            try:
                B.pruefen(rechte, vorgang)
            except KeinZugriff:
                pass
        B.rechte_laden(_KeineDatenbank(), B.Benutzer(ADMIN_ID, True))
    try:
        B.Benutzer("ungueltig", False)
    except UngueltigeDaten:
        pass
    assert caplog.records == []


def test_nicht_gefunden_bleibt_datenbankfehler():
    assert issubclass(NichtGefunden, DatenbankFehler)
