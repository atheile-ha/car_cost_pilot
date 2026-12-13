"""AP3 Teil A: Änderungsprüfung.

Sollwerte aus `arbeitspakete/AP03.md`, Abschnitt „Änderungsprüfung“ und F2, F4, F5.
"""

from __future__ import annotations

import copy
import logging

import pytest

from custom_components.car_cost_pilot.kern.daten import berechtigung as B
from custom_components.car_cost_pilot.kern.daten import zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import (
    KeinZugriff,
    NichtGefunden,
    UngueltigeDaten,
)

from .hilfen import eintrag, rufe
from .hilfen_berechtigung import (
    ADMINS,
    FREMD_ID,
    OHNE_RECHT,
    PROFIL_NAMEN,
    PROFILE,
    Profil,
    datensatz,
    einstellung,
    profil,
)

ADMIN = profil("admin_ohne_eintrag")
ERFASSER = profil("nur_erfassen")
FINANZEN = profil("nur_finanzdetails")
BEIDE = profil("erfassen_und_finanzdetails")
ERFASSER_PROFILE = (ERFASSER, BEIDE)
OHNE_ERFASSEN = (*OHNE_RECHT, FINANZEN)

STAMMDATEN = [
    "fahrzeug",
    "besitz",
    "staffel",
    "regel",
    "restwert",
    "einstellung",
    "berechtigung",
]
ALLE_TABELLEN = [
    *STAMMDATEN,
    "tankung",
    "ladung",
    "bordcomputer",
    "kostenposten",
]
ARTEN = ["anlegen", "aendern", "loeschen"]


def _ids(p: Profil) -> str:
    return p.name


def _pruefen(p: Profil, tabelle, art, vorher, werte):
    return B.aenderung_pruefen(p.benutzer, p.rechte, tabelle, art, vorher, werte)


def _vorher(tabelle: str, **abweichungen) -> dict:
    if tabelle == "einstellung":
        return einstellung("papierkorb_tage", 30)
    if tabelle == "berechtigung":
        return {
            "benutzer_id": FREMD_ID,
            "erfassen": True,
            "finanzdetails": False,
            "geaendert_am": "2030-03-01T09:15:00+00:00",
            "geaendert_von": FREMD_ID,
        }
    return datensatz(tabelle, **abweichungen)


def _werte(tabelle: str, art: str) -> dict:
    if art == "loeschen":
        return {}
    if tabelle == "einstellung":
        return {"wert": 14}
    if tabelle == "berechtigung":
        return {"erfassen": False}
    if art == "anlegen":
        return {
            "tankung": {"fahrzeug_id": "fz-1", "km": 1500, "betrag_cent": 8123},
            "ladung": {"fahrzeug_id": "fz-1", "herkunft": "manuell", "km": 1500},
            "bordcomputer": {"fahrzeug_id": "fz-1", "art": "ablesung", "km": 1500},
            "kostenposten": {"fahrzeug_id": "fz-1", "betrag_cent": 2500},
        }.get(tabelle, {"fahrzeug_id": "fz-1"})
    return {"km": 1600} if tabelle != "kostenposten" else {"bezeichnung": "neu"}


def _fall(tabelle: str, art: str, eigen_von: str | None) -> tuple:
    vorher = None if art == "anlegen" else _vorher(tabelle, erstellt_von=eigen_von)
    return vorher, _werte(tabelle, art)


# ------------------------------------------------------------------- Admin
@pytest.mark.parametrize("p", ADMINS, ids=_ids)
@pytest.mark.parametrize("art", ARTEN)
@pytest.mark.parametrize("tabelle", ALLE_TABELLEN)
def test_admin_darf_alles_auch_fremde(p, tabelle, art):
    vorher, werte = _fall(tabelle, art, FREMD_ID)
    assert _pruefen(p, tabelle, art, vorher, werte) is None


def test_admin_systemfelder_und_id():
    assert (
        _pruefen(
            ADMIN,
            "kostenposten",
            "anlegen",
            None,
            {
                "id": "00000000-0000-4000-8000-000000000001",
                "regel_id": "rg-1",
                "regel_faellig_am": "2030-01-01",
                "status": "offen",
            },
        )
        is None
    )
    vorher = _vorher("ladung", herkunft="integration", erstellt_von=None)
    assert _pruefen(ADMIN, "ladung", "loeschen", vorher, {}) is None
    assert _pruefen(ADMIN, "ladung", "aendern", vorher, {"km": 1}) is None
    vorher = _vorher("bordcomputer", art="eco_coach", erstellt_von=None)
    assert _pruefen(ADMIN, "bordcomputer", "aendern", vorher, {"art": "x"}) is None


# --------------------------------------------------------------- Stammdaten
@pytest.mark.parametrize("p", [ERFASSER, BEIDE, FINANZEN, *OHNE_RECHT], ids=_ids)
@pytest.mark.parametrize("art", ARTEN)
@pytest.mark.parametrize("tabelle", STAMMDATEN)
def test_stammdaten_nur_admins(p, tabelle, art):
    """Auch eigene Stammdaten (F6: Restwerte nur Admins)."""
    vorher, werte = _fall(tabelle, art, p.benutzer_id)
    with pytest.raises(KeinZugriff):
        _pruefen(p, tabelle, art, vorher, werte)


# ---------------------------------------------------------- ohne Erfassen
@pytest.mark.parametrize("p", OHNE_ERFASSEN, ids=_ids)
@pytest.mark.parametrize("art", ARTEN)
@pytest.mark.parametrize(
    "tabelle", ["tankung", "ladung", "bordcomputer", "kostenposten"]
)
@pytest.mark.parametrize("eigen", [True, False])
def test_ohne_erfassen_keine_aenderung(p, tabelle, art, eigen):
    vorher, werte = _fall(tabelle, art, p.benutzer_id if eigen else FREMD_ID)
    with pytest.raises(KeinZugriff):
        _pruefen(p, tabelle, art, vorher, werte)


# ------------------------------------------------------------------ Tankung
@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize("tabelle", ["tankung", "ladung", "bordcomputer"])
def test_erfasser_legt_belege_an(p, tabelle):
    assert _pruefen(p, tabelle, "anlegen", None, _werte(tabelle, "anlegen")) is None


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize("art", ["aendern", "loeschen"])
@pytest.mark.parametrize("tabelle", ["tankung", "ladung", "bordcomputer"])
def test_erfasser_aendert_eigene_belege(p, tabelle, art):
    vorher, werte = _fall(tabelle, art, p.benutzer_id)
    assert _pruefen(p, tabelle, art, vorher, werte) is None


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize("art", ["aendern", "loeschen"])
@pytest.mark.parametrize("tabelle", ["tankung", "ladung", "bordcomputer"])
@pytest.mark.parametrize("fremd", [FREMD_ID, None, "ad" * 16])
def test_erfasser_fremde_belege_kein_zugriff(p, tabelle, art, fremd):
    """F2: Fremde Belege sind sichtbar, daher KeinZugriff statt NichtGefunden."""
    vorher, werte = _fall(tabelle, art, fremd)
    with pytest.raises(KeinZugriff):
        _pruefen(p, tabelle, art, vorher, werte)


# ------------------------------------------------------------- Bordcomputer
@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
def test_bordcomputer_eco_coach_nicht_anlegbar(p):
    werte = {"fahrzeug_id": "fz-1", "art": "eco_coach", "datum": "2030-03-01"}
    with pytest.raises(KeinZugriff):
        _pruefen(p, "bordcomputer", "anlegen", None, werte)


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize("art", ["aendern", "loeschen"])
def test_bordcomputer_eigener_eco_coach_gesperrt(p, art):
    vorher = _vorher("bordcomputer", art="eco_coach", erstellt_von=p.benutzer_id)
    werte = {} if art == "loeschen" else {"drive_score": "80"}
    with pytest.raises(KeinZugriff):
        _pruefen(p, "bordcomputer", art, vorher, werte)


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
def test_bordcomputer_art_nicht_aenderbar(p):
    vorher = _vorher("bordcomputer", art="ablesung", erstellt_von=p.benutzer_id)
    with pytest.raises(KeinZugriff):
        _pruefen(p, "bordcomputer", "aendern", vorher, {"art": "eco_coach"})


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
def test_bordcomputer_eigene_ablesung_aenderbar(p):
    vorher = _vorher("bordcomputer", art="ablesung", erstellt_von=p.benutzer_id)
    werte = {"verbrauch": "6.1", "km": 1700}
    assert _pruefen(p, "bordcomputer", "aendern", vorher, werte) is None
    assert _pruefen(p, "bordcomputer", "loeschen", vorher, {}) is None


# ------------------------------------------------------------------- Ladung
@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
def test_ladung_integration_nicht_anlegbar(p):
    werte = {
        "fahrzeug_id": "fz-1",
        "herkunft": "integration",
        "quelle_domain": "lade_beispiel",
        "session_id": "s-1",
        "revision": 1,
    }
    with pytest.raises(KeinZugriff):
        _pruefen(p, "ladung", "anlegen", None, werte)


ERGAENZUNGEN = [
    {"tags": ["urlaub"]},
    {"merker": ["km_geschaetzt"]},
    {"kommentar": "Ladesäule defekt"},
    {"tags": ["arbeit"], "merker": [], "kommentar": None},
]


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize("werte", ERGAENZUNGEN)
@pytest.mark.parametrize("erstellt_von", [None, FREMD_ID, "eigen"])
def test_integrationsladung_ergaenzungen_erlaubt(p, werte, erstellt_von):
    von = p.benutzer_id if erstellt_von == "eigen" else erstellt_von
    vorher = _vorher("ladung", herkunft="integration", erstellt_von=von)
    assert _pruefen(p, "ladung", "aendern", vorher, werte) is None


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize(
    "werte",
    [
        {"km": 1600},
        {"betrag_cent": 1},
        {"wh_gemessen": 1},
        {"herkunft": "manuell"},
        {"tags": ["urlaub"], "betrag_cent": 1},
        {"kommentar": "x", "start": "2030-03-01T18:00:00+01:00"},
    ],
)
@pytest.mark.parametrize("erstellt_von", [None, "eigen"])
def test_integrationsladung_andere_spalten_gesperrt(p, werte, erstellt_von):
    von = p.benutzer_id if erstellt_von == "eigen" else None
    vorher = _vorher("ladung", herkunft="integration", erstellt_von=von)
    with pytest.raises(KeinZugriff):
        _pruefen(p, "ladung", "aendern", vorher, werte)


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize("erstellt_von", [None, "eigen"])
def test_integrationsladung_nicht_loeschbar(p, erstellt_von):
    von = p.benutzer_id if erstellt_von == "eigen" else None
    vorher = _vorher("ladung", herkunft="integration", erstellt_von=von)
    with pytest.raises(KeinZugriff):
        _pruefen(p, "ladung", "loeschen", vorher, {})


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize("herkunft", ["integration", "", None])
def test_eigene_manuelle_ladung_herkunft_nicht_aenderbar(p, herkunft):
    """Fail-closed: Aus einer manuellen Ladung darf keine Integrations-Ladung werden,
    denn Integrations-Ladungen dürfen Erfasser auch nicht anlegen."""
    vorher = _vorher("ladung", herkunft="manuell", erstellt_von=p.benutzer_id)
    with pytest.raises(KeinZugriff):
        _pruefen(p, "ladung", "aendern", vorher, {"herkunft": herkunft})


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
def test_eigene_manuelle_ladung_herkunft_unveraendert_erlaubt(p):
    vorher = _vorher("ladung", herkunft="manuell", erstellt_von=p.benutzer_id)
    werte = {"herkunft": "manuell", "km": 1600}
    assert _pruefen(p, "ladung", "aendern", vorher, werte) is None


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
def test_ladung_ohne_herkunft_nicht_anlegbar(p):
    """Ohne Angabe ist die Herkunft nicht ausdrücklich manuell (fail-closed)."""
    with pytest.raises(KeinZugriff):
        _pruefen(p, "ladung", "anlegen", None, {"fahrzeug_id": "fz-1", "km": 1500})


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
def test_manuelle_ladung_fremd_auch_ergaenzung_gesperrt(p):
    vorher = _vorher("ladung", herkunft="manuell", erstellt_von=FREMD_ID)
    with pytest.raises(KeinZugriff):
        _pruefen(p, "ladung", "aendern", vorher, {"tags": ["urlaub"]})


# -------------------------------------------------------------- Vorgabe-ID
@pytest.mark.parametrize("p", [*ERFASSER_PROFILE], ids=_ids)
@pytest.mark.parametrize(
    "tabelle", ["tankung", "ladung", "bordcomputer", "kostenposten"]
)
def test_vorgegebene_id_nur_fuer_admins(p, tabelle):
    werte = {**_werte(tabelle, "anlegen"), "id": "00000000-0000-4000-8000-000000000001"}
    with pytest.raises(KeinZugriff):
        _pruefen(p, tabelle, "anlegen", None, werte)
    assert _pruefen(ADMIN, tabelle, "anlegen", None, werte) is None


# ------------------------------------------------------------ Kostenposten
SYSTEMFELDER = [
    {"regel_id": "rg-1"},
    {"regel_faellig_am": "2030-01-01"},
    {"status": "gebucht"},
    {"status": "offen"},
    {"regel_id": None},
]


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
def test_kostenposten_anlegen_erlaubt(p):
    werte = {
        "fahrzeug_id": "fz-1",
        "datum": "2030-03-01",
        "kategorie": "wartung",
        "bezeichnung": "Inspektion",
        "betrag_cent": 25_000,
        "positionen": [{"bezeichnung": "Öl", "betrag_cent": 25_000}],
    }
    assert _pruefen(p, "kostenposten", "anlegen", None, werte) is None


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize("system", SYSTEMFELDER)
def test_kostenposten_anlegen_ohne_systemfelder(p, system):
    werte = {"fahrzeug_id": "fz-1", "betrag_cent": 2500, **system}
    with pytest.raises(KeinZugriff):
        _pruefen(p, "kostenposten", "anlegen", None, werte)


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
def test_kostenposten_eigene_aendern_und_loeschen(p):
    vorher = _vorher("kostenposten", erstellt_von=p.benutzer_id)
    werte = {"bezeichnung": "Inspektion groß", "betrag_cent": 9_000, "tags": []}
    assert _pruefen(p, "kostenposten", "aendern", vorher, werte) is None
    assert _pruefen(p, "kostenposten", "loeschen", vorher, {}) is None


@pytest.mark.parametrize("p", ERFASSER_PROFILE, ids=_ids)
@pytest.mark.parametrize("system", SYSTEMFELDER)
def test_kostenposten_eigene_ohne_systemfelder(p, system):
    vorher = _vorher("kostenposten", erstellt_von=p.benutzer_id)
    with pytest.raises(KeinZugriff):
        _pruefen(p, "kostenposten", "aendern", vorher, {"bemerkung": "x", **system})


@pytest.mark.parametrize("art", ["aendern", "loeschen"])
@pytest.mark.parametrize("fremd", [FREMD_ID, None, "ad" * 16])
@pytest.mark.parametrize("status", ["gebucht", "offen"])
def test_kostenposten_fremd_ohne_finanzdetails_nicht_gefunden(art, fremd, status):
    """F4: Fremde Kostenposten sind für Erfasser ohne Finanzdetails nicht vorhanden."""
    vorher = _vorher("kostenposten", erstellt_von=fremd, status=status)
    werte = {} if art == "loeschen" else {"bemerkung": "x"}
    with pytest.raises(NichtGefunden):
        _pruefen(ERFASSER, "kostenposten", art, vorher, werte)


@pytest.mark.parametrize("art", ["aendern", "loeschen"])
@pytest.mark.parametrize("fremd", [FREMD_ID, None])
def test_kostenposten_fremd_mit_finanzdetails_kein_zugriff(art, fremd):
    vorher = _vorher("kostenposten", erstellt_von=fremd, status="gebucht")
    werte = {} if art == "loeschen" else {"bemerkung": "x"}
    with pytest.raises(KeinZugriff):
        _pruefen(BEIDE, "kostenposten", art, vorher, werte)


# ------------------------------------------------- Offene Posten bestätigen
def _offen(erstellt_von=None) -> dict:
    return _vorher(
        "kostenposten",
        erstellt_von=erstellt_von,
        status="offen",
        regel_id="rg-1",
        regel_faellig_am="2030-03-01",
        quelle="regel",
    )


BESTAETIGUNG_ERLAUBT = [
    {"status": "gebucht"},
    {"status": "gebucht", "betrag_cent": 51_200},
    {"status": "gebucht", "betrag_cent": 51_200, "datum": "2030-03-03"},
    {"status": "gebucht", "betrag_cent": 1, "datum": "2030-03-03", "bemerkung": "ok"},
    {"status": "gebucht", "datum": "2030-03-04", "bemerkung": "Termin verschoben"},
]
BESTAETIGUNG_VERBOTEN = [
    {"status": "offen"},
    {"status": "storniert"},
    {"status": "gebucht", "bezeichnung": "anders"},
    {"status": "gebucht", "kategorie": "sonstiges"},
    {"status": "gebucht", "regel_id": None},
    {"status": "gebucht", "regel_faellig_am": "2030-04-01"},
    {"status": "gebucht", "fahrzeug_id": "fz-2"},
    {"status": "gebucht", "positionen": [{"bezeichnung": "A", "betrag_cent": 1}]},
    {"tags": ["urlaub"]},
    {"leistung_von": "2030-03-01", "leistung_bis": "2030-03-31"},
]


@pytest.mark.parametrize("werte", BESTAETIGUNG_ERLAUBT)
def test_offenen_posten_bestaetigen_erlaubt(werte):
    """F5: Erfassen und Finanzdetails dürfen offene Posten einer Regel bestätigen."""
    assert _pruefen(BEIDE, "kostenposten", "aendern", _offen(), werte) is None
    assert _pruefen(ADMIN, "kostenposten", "aendern", _offen(), werte) is None


@pytest.mark.parametrize("werte", BESTAETIGUNG_VERBOTEN)
def test_offenen_posten_bestaetigen_unzulaessige_spalten(werte):
    with pytest.raises(KeinZugriff):
        _pruefen(BEIDE, "kostenposten", "aendern", _offen(), werte)


def test_offenen_posten_nicht_loeschen():
    with pytest.raises(KeinZugriff):
        _pruefen(BEIDE, "kostenposten", "loeschen", _offen(), {})


def test_offenen_posten_nur_erfassen_nicht_gefunden():
    with pytest.raises(NichtGefunden):
        _pruefen(ERFASSER, "kostenposten", "aendern", _offen(), {"status": "gebucht"})


@pytest.mark.parametrize("p", [FINANZEN, *OHNE_RECHT], ids=_ids)
def test_offenen_posten_ohne_erfassen_kein_zugriff(p):
    with pytest.raises(KeinZugriff):
        _pruefen(p, "kostenposten", "aendern", _offen(), {"status": "gebucht"})


def test_offener_posten_eines_anderen_benutzers_bleibt_fremd():
    vorher = _offen(erstellt_von=FREMD_ID)
    with pytest.raises(KeinZugriff):
        _pruefen(BEIDE, "kostenposten", "aendern", vorher, {"status": "gebucht"})


def test_gebuchter_regelposten_nicht_aenderbar():
    vorher = _offen()
    vorher["status"] = "gebucht"
    with pytest.raises(KeinZugriff):
        _pruefen(BEIDE, "kostenposten", "aendern", vorher, {"betrag_cent": 1})


# ------------------------- Regression AP3 N1/N2: Speichern bestätigt, Regelbezug
# AP03.md F5 und „Ausnahme Bestätigen offener Posten“ (Auftraggeber, 13.12.2026):
# N1: `werte` muss `status = 'gebucht'` enthalten, jedes Speichern bestätigt.
# N2: Als Posten einer Regel gilt nur ein Posten ohne Erfasser mit `regel_id`.
SPEICHERN_OHNE_BESTAETIGUNG = [
    {},
    {"betrag_cent": 51_200},
    {"datum": "2030-03-04"},
    {"bemerkung": "Termin verschoben"},
    {"datum": "2030-03-04", "bemerkung": "Termin verschoben"},
    {"betrag_cent": 51_200, "datum": "2030-03-03", "bemerkung": "ok"},
    {"status": None},
    {"status": ""},
    {"status": "Gebucht"},
    {"status": "GEBUCHT"},
    {"status": "gebucht "},
    {"status": " gebucht"},
    {"status": True},
    {"status": 1},
    {"status": None, "betrag_cent": 51_200},
]


@pytest.mark.parametrize("werte", SPEICHERN_OHNE_BESTAETIGUNG)
def test_ap3_n1_offener_posten_ohne_status_gebucht_abgelehnt(werte):
    with pytest.raises(KeinZugriff):
        _pruefen(BEIDE, "kostenposten", "aendern", _offen(), werte)


@pytest.mark.parametrize("werte", SPEICHERN_OHNE_BESTAETIGUNG)
def test_ap3_n1_admin_darf_offenen_posten_ohne_bestaetigung_aendern(werte):
    """Admins ändern alles; die Pflicht zum Bestätigen gilt der Ausnahme F5."""
    assert _pruefen(ADMIN, "kostenposten", "aendern", _offen(), werte) is None


@pytest.mark.parametrize("werte", SPEICHERN_OHNE_BESTAETIGUNG)
def test_ap3_n1_nur_erfassen_bleibt_nicht_gefunden(werte):
    with pytest.raises(NichtGefunden):
        _pruefen(ERFASSER, "kostenposten", "aendern", _offen(), werte)


def _offen_ohne_regel(**abweichungen) -> dict:
    vorher = _offen()
    vorher.update(abweichungen)
    return vorher


OHNE_REGELBEZUG = [
    pytest.param({"regel_id": None}, id="regel_id_leer"),
    pytest.param({"regel_id": None, "regel_faellig_am": None}, id="beides_leer"),
    pytest.param({"regel_id": None, "quelle": "import"}, id="import"),
    pytest.param({"regel_id": None, "quelle": "migration"}, id="migration"),
]


@pytest.mark.parametrize("abweichung", OHNE_REGELBEZUG)
@pytest.mark.parametrize("werte", BESTAETIGUNG_ERLAUBT)
def test_ap3_n2_offener_posten_ohne_regel_id_bleibt_fremd(abweichung, werte):
    """Ohne `regel_id` ist ein offener Posten ohne Erfasser kein Regelposten."""
    vorher = _offen_ohne_regel(**abweichung)
    with pytest.raises(KeinZugriff):
        _pruefen(BEIDE, "kostenposten", "aendern", vorher, werte)
    with pytest.raises(NichtGefunden):
        _pruefen(ERFASSER, "kostenposten", "aendern", vorher, werte)
    assert _pruefen(ADMIN, "kostenposten", "aendern", vorher, werte) is None


@pytest.mark.parametrize("werte", BESTAETIGUNG_ERLAUBT)
def test_ap3_n2_offener_posten_ohne_schluessel_regel_id_bleibt_fremd(werte):
    vorher = _offen()
    del vorher["regel_id"]
    with pytest.raises(KeinZugriff):
        _pruefen(BEIDE, "kostenposten", "aendern", vorher, werte)
    with pytest.raises(NichtGefunden):
        _pruefen(ERFASSER, "kostenposten", "aendern", vorher, werte)
    assert _pruefen(ADMIN, "kostenposten", "aendern", vorher, werte) is None


def test_ap3_n2_offener_posten_ohne_regel_id_nicht_loeschbar():
    vorher = _offen_ohne_regel(regel_id=None)
    with pytest.raises(KeinZugriff):
        _pruefen(BEIDE, "kostenposten", "loeschen", vorher, {})
    with pytest.raises(NichtGefunden):
        _pruefen(ERFASSER, "kostenposten", "loeschen", vorher, {})


def test_ap3_n1_n2_regelposten_mit_bestaetigung_erlaubt():
    """Gegenprobe: Regelposten mit `regel_id` und `status = 'gebucht'` bleibt bestätigbar."""
    vorher = _offen()
    assert vorher["erstellt_von"] is None
    assert vorher["regel_id"] == "rg-1"
    werte = {"status": "gebucht", "betrag_cent": 51_200}
    assert _pruefen(BEIDE, "kostenposten", "aendern", vorher, werte) is None


# --------------------------------------------------------- Unbekannte Tabelle
@pytest.mark.parametrize("name", PROFIL_NAMEN)
@pytest.mark.parametrize(
    "tabelle", ["", "protokoll", "Tankung", "sqlite_master", "unbekannt", None]
)
@pytest.mark.parametrize("art", ARTEN)
def test_unbekannte_tabelle_kein_zugriff(name, tabelle, art):
    p = profil(name)
    vorher = None if art == "anlegen" else datensatz("tankung", erstellt_von=None)
    with pytest.raises(KeinZugriff):
        _pruefen(p, tabelle, art, vorher, {})


# ---------------------------------------------------- Art und Vorher prüfen
@pytest.mark.parametrize("art", ["lesen", "", "Anlegen", "loeschen_endgueltig", None])
@pytest.mark.parametrize("p", [ADMIN, ERFASSER], ids=_ids)
def test_unbekannte_art_ungueltig(p, art):
    with pytest.raises(UngueltigeDaten):
        _pruefen(p, "tankung", art, None, {"km": 1})


@pytest.mark.parametrize("p", [ADMIN, ERFASSER], ids=_ids)
def test_anlegen_mit_vorher_ungueltig(p):
    vorher = _vorher("tankung", erstellt_von=p.benutzer_id)
    with pytest.raises(UngueltigeDaten):
        _pruefen(p, "tankung", "anlegen", vorher, {"km": 1})


@pytest.mark.parametrize("p", [ADMIN, ERFASSER], ids=_ids)
@pytest.mark.parametrize("art", ["aendern", "loeschen"])
def test_aendern_und_loeschen_ohne_vorher_ungueltig(p, art):
    with pytest.raises(UngueltigeDaten):
        _pruefen(p, "tankung", art, None, {"km": 1})


# ------------------------------------------------------------ Eingaben bleiben
def test_eingaben_bleiben_unveraendert():
    for p in PROFILE:
        for tabelle in ALLE_TABELLEN:
            for art in ARTEN:
                vorher, werte = _fall(tabelle, art, p.benutzer_id)
                kopie_vorher = copy.deepcopy(vorher)
                kopie_werte = copy.deepcopy(werte)
                try:
                    _pruefen(p, tabelle, art, vorher, werte)
                except (KeinZugriff, NichtGefunden):
                    pass
                assert vorher == kopie_vorher
                assert werte == kopie_werte


# ------------------------------------------------------------- Meldungen
AUFFAELLIG = "a7a7a7a7a7a7a7a7a7a7a7a7a7a7a7a7"


def test_meldungen_ohne_interna(db):
    """KeinZugriff und NichtGefunden ohne Vorgang, Tabelle, ID, Benutzer-ID und Wert."""
    vorher = _vorher(
        "kostenposten",
        id="kp-auffaellig-4711",
        erstellt_von=AUFFAELLIG,
        bezeichnung="Bezeichnung-Auffaellig-4711",
    )
    werte = {"bemerkung": "Wert-Auffaellig-4711"}
    with pytest.raises(NichtGefunden) as nicht_gefunden:
        _pruefen(ERFASSER, "kostenposten", "aendern", vorher, werte)
    with pytest.raises(KeinZugriff) as kein_zugriff:
        _pruefen(BEIDE, "kostenposten", "aendern", vorher, werte)
    for fehler in (nicht_gefunden.value, kein_zugriff.value):
        texte = [str(fehler), *(str(a) for a in fehler.args)]
        for text in texte:
            for verboten in (
                "kostenposten",
                "aendern",
                "kp-auffaellig",
                AUFFAELLIG,
                ERFASSER.benutzer_id,
                BEIDE.benutzer_id,
                "Auffaellig",
                "4711",
            ):
                assert verboten not in text
    assert str(kein_zugriff.value) == "Keine Berechtigung."
    # Gleiche Meldung wie bei einem tatsächlich nicht vorhandenen Datensatz (F4).
    with pytest.raises(NichtGefunden) as wirklich_fehlend:
        rufe(db, zugriff.lesen, "kostenposten", "00000000-0000-4000-8000-0000000000ff")
    assert str(nicht_gefunden.value) == str(wirklich_fehlend.value)


def test_nicht_gefunden_wie_bei_echtem_fremden_posten(db):
    """Fremder Posten aus der echten Datenbank: dieselbe Antwort wie ein fehlender."""
    posten = eintrag(db, "kostenposten")
    gelesen = rufe(db, zugriff.lesen, "kostenposten", posten)
    assert gelesen["erstellt_von"] != ERFASSER.benutzer_id
    with pytest.raises(NichtGefunden):
        _pruefen(ERFASSER, "kostenposten", "loeschen", gelesen, {})
    assert _pruefen(ADMIN, "kostenposten", "loeschen", gelesen, {}) is None


def test_aenderungspruefung_schreibt_kein_log(caplog):
    caplog.set_level(logging.DEBUG)
    for p in PROFILE:
        for tabelle in [*ALLE_TABELLEN, "unbekannt"]:
            for art in ARTEN:
                vorlage = tabelle if tabelle in ALLE_TABELLEN else "tankung"
                vorher, werte = _fall(vorlage, art, FREMD_ID)
                try:
                    _pruefen(p, tabelle, art, vorher, werte)
                except (KeinZugriff, NichtGefunden):
                    pass
    assert caplog.records == []
