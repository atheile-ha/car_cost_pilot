"""AP4: Texte für Einrichtung, Reparaturhinweise und Fehler (de/en), Version 0.4.0."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from awesomeversion import AwesomeVersion

WURZEL = Path(__file__).resolve().parents[2]
INTEGRATION = WURZEL / "custom_components" / "car_cost_pilot"

HINWEISE = [
    "startpruefung_fehlgeschlagen",
    "migration_fehlgeschlagen",
    "migration_angehalten",
    "tagesaufgaben_fehlgeschlagen",
    "regel_ungueltig",
]
AUSNAHMEN = [
    "startpruefung_fehlgeschlagen",
    "migration_fehlgeschlagen",
    "migration_angehalten",
    "sicherung_nicht_moeglich",
]
ABBRUECHE = ["nicht_noetig", "freigabe_fehlgeschlagen"]

DE_TITEL = {
    "startpruefung_fehlgeschlagen": "Car Cost Pilot: Datenbank kann nicht geöffnet werden",
    "migration_fehlgeschlagen": (
        "Car Cost Pilot: Datenbank konnte nicht aktualisiert werden"
    ),
    "migration_angehalten": "Car Cost Pilot: Aktualisierung der Datenbank angehalten",
    "tagesaufgaben_fehlgeschlagen": "Car Cost Pilot: Tägliche Aufgaben fehlgeschlagen",
    "regel_ungueltig": "Car Cost Pilot: Wiederkehrende Kosten nicht gebucht",
}
DE_TEXT = {
    "startpruefung_fehlgeschlagen": (
        "Die Prüfung der Datenbank beim Start ist fehlgeschlagen. Car Cost Pilot "
        "bleibt inaktiv, bis die Ursache behoben ist. Stelle die Datenbank aus einer "
        "Home-Assistant-Sicherung wieder her und lade die Integration danach neu. "
        "Die Fehlerart steht im Protokoll von Home Assistant."
    ),
    "migration_fehlgeschlagen": (
        "Die Datenbank konnte nicht auf den Stand dieser Version gebracht werden und "
        "ist unverändert. Installiere wieder die vorherige Version von Car Cost Pilot "
        "und melde den Fehler."
    ),
    "migration_angehalten": (
        "Die letzte Aktualisierung der Datenbank wurde zurückgesetzt und ist deshalb "
        "angehalten. Installiere die vorherige Version von Car Cost Pilot oder gib "
        "die Aktualisierung frei, wenn die Ursache behoben ist."
    ),
    "tagesaufgaben_fehlgeschlagen": (
        "Mindestens eine tägliche Aufgabe (Buchung wiederkehrender Kosten, Leeren "
        "des Papierkorbs, Bereinigung des Änderungsprotokolls) ist fehlgeschlagen. "
        "Sie wird beim nächsten Lauf wiederholt. Welche Aufgabe betroffen ist, steht "
        "in der Diagnose der Integration."
    ),
    "regel_ungueltig": (
        "{anzahl} wiederkehrende Regel(n) konnten nicht verarbeitet werden. Für diese "
        "Regeln wurden keine Kostenposten angelegt. Prüfe Intervall, Fälligkeitstag "
        "und Beträge der Regeln."
    ),
}
DE_FIX_FLOW = (
    "Aktualisierung freigeben? Car Cost Pilot wird danach neu geladen und "
    "aktualisiert die Datenbank. Vorher wird eine Sicherungskopie angelegt."
)
DE_ABBRUCH = {
    "nicht_noetig": "Car Cost Pilot ist bereits geladen.",
    "freigabe_fehlgeschlagen": (
        "Die Aktualisierung konnte nicht freigegeben werden. Die Fehlerart steht im "
        "Protokoll von Home Assistant."
    ),
}
DE_OEFFNEN = (
    "Die Datenbank von Car Cost Pilot kann nicht geöffnet werden. Einzelheiten unter "
    "Einstellungen → Reparaturen."
)
DE_SICHERUNG = (
    "Car Cost Pilot konnte die Datenbank nicht für die Sicherung vorbereiten."
)
DE_EINRICHTEN = (
    "Car Cost Pilot einrichten? Die Daten werden im Konfigurationsordner unter "
    "car_cost_pilot gespeichert und beim Entfernen der Integration nicht gelöscht."
)


def _texte(sprache: str) -> dict:
    pfad = INTEGRATION / "translations" / f"{sprache}.json"
    return json.loads(pfad.read_text(encoding="utf-8"))


def _alle_zeichenketten(wert) -> list[str]:
    if isinstance(wert, dict):
        return [t for inhalt in wert.values() for t in _alle_zeichenketten(inhalt)]
    return [wert]


def _schritte(hinweis: dict) -> dict:
    return hinweis["fix_flow"]["step"]


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_einrichtungsdialog_mit_hinweis_zum_datenort(sprache):
    text = _texte(sprache)["config"]["step"]["user"]["description"]
    assert "car_cost_pilot" in text


def test_einrichtungsdialog_deutsch():
    assert _texte("de")["config"]["step"]["user"]["description"] == DE_EINRICHTEN


@pytest.mark.parametrize("sprache", ["de", "en"])
@pytest.mark.parametrize("kennung", HINWEISE)
def test_jeder_reparaturhinweis_hat_titel_und_text(sprache, kennung):
    hinweis = _texte(sprache)["issues"][kennung]
    assert hinweis["title"].strip()
    texte = [t for t in _alle_zeichenketten(hinweis) if t is not hinweis["title"]]
    assert texte
    assert all(isinstance(t, str) and t.strip() for t in texte)


@pytest.mark.parametrize("kennung", HINWEISE)
def test_deutsche_titel(kennung):
    assert _texte("de")["issues"][kennung]["title"] == DE_TITEL[kennung]


@pytest.mark.parametrize(
    "kennung",
    [k for k in HINWEISE if k != "migration_angehalten"],
)
def test_deutsche_texte_nicht_behebbarer_hinweise(kennung):
    assert _texte("de")["issues"][kennung]["description"] == DE_TEXT[kennung]


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_platzhalter_anzahl(sprache):
    assert "{anzahl}" in _texte(sprache)["issues"]["regel_ungueltig"]["description"]


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_fix_flow_mit_bestaetigungsschritt_und_abbruechen(sprache):
    hinweis = _texte(sprache)["issues"]["migration_angehalten"]
    schritte = _schritte(hinweis)
    assert len(schritte) == 1
    (schritt,) = schritte.values()
    assert schritt["description"].strip()
    for grund in ABBRUECHE:
        assert hinweis["fix_flow"]["abort"][grund].strip()


def test_fix_flow_deutsch():
    hinweis = _texte("de")["issues"]["migration_angehalten"]
    texte = " ".join(_alle_zeichenketten(hinweis))
    assert DE_TEXT["migration_angehalten"] in texte
    assert DE_FIX_FLOW in texte
    for grund, text in DE_ABBRUCH.items():
        assert hinweis["fix_flow"]["abort"][grund] == text


@pytest.mark.parametrize("sprache", ["de", "en"])
@pytest.mark.parametrize("kennung", AUSNAHMEN)
def test_jede_ausnahme_hat_text(sprache, kennung):
    assert _texte(sprache)["exceptions"][kennung]["message"].strip()


@pytest.mark.parametrize("kennung", AUSNAHMEN[:3])
def test_deutsche_texte_der_ausnahmen_beim_oeffnen(kennung):
    assert _texte("de")["exceptions"][kennung]["message"] == DE_OEFFNEN


def test_deutscher_text_sicherung():
    text = _texte("de")["exceptions"]["sicherung_nicht_moeglich"]["message"]
    assert text == DE_SICHERUNG


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_texte_ohne_pfade_und_platzhalter_fuer_interna(sprache):
    texte = _alle_zeichenketten(_texte(sprache))
    for text in texte:
        assert "/config" not in text
        assert "{pfad}" not in text
        assert "{fehler}" not in text


def test_version_0_4_0():
    """Umsetzungsplan §5.2: AP4 trägt die Version 0.4.0."""
    manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
    assert AwesomeVersion(manifest["version"]) >= AwesomeVersion("0.4.0")
