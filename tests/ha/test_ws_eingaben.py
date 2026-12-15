"""AP5 Teil B: Eingabe-Grundregeln (Schema nach der Rechteprüfung)."""

from __future__ import annotations

import pytest

from .hilfen_ws import (
    BEFEHLE,
    FEHLENDE_ID,
    tankung,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

WERT = "WERT-AUFF-5150"


def _ungueltig(fehler: dict, feld: str) -> None:
    assert fehler["code"] == "invalid_format", fehler
    assert fehler["message"] == f"Ungültige Eingabe: {feld}."


@pytest.mark.parametrize("befehl", list(BEFEHLE))
async def test_unbekannter_schluessel(umgebung, befehl):
    eingabe = await umgebung.eingabe(befehl, "admin")
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(befehl, **eingabe, unbekannt_x=WERT)
    assert fehler["code"] == "invalid_format"
    assert fehler["message"].startswith("Ungültige Eingabe: ")
    assert WERT not in fehler["message"]
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("schluessel", ["vorgang", "art", "quelle", "erstellt_von"])
@pytest.mark.parametrize(
    "befehl", ["tankung_speichern", "kostenposten_speichern", "posten_bestaetigen"]
)
async def test_servergesetzte_angaben_nicht_vom_client(umgebung, befehl, schluessel):
    """D8: Vorgang, Tabelle und `art` legt immer der Server fest."""
    eingabe = await umgebung.eingabe(befehl, "admin")
    vorher = await umgebung.dump()
    for name in (schluessel, "tabelle"):
        fehler = await umgebung.fehler(befehl, **eingabe, **{name: "fahrzeug"})
        assert fehler["code"] == "invalid_format"
    assert await umgebung.dump() == vorher


FALSCH = {
    "von_ohne_nullen": ("tankungen", {"von": "2025-1-1"}, "von"),
    "bis_kein_datum": ("tankungen", {"bis": "2025-02-30"}, "bis"),
    "von_mit_uhrzeit": ("tankungen", {"von": "2025-01-01T00:00:00"}, "von"),
    "fahrzeug_id_fehlt": ("tankungen", {"fahrzeug_id": None}, "fahrzeug_id"),
    "fahrzeug_id_format": ("kennzahlen", {"fahrzeug_id": WERT}, "fahrzeug_id"),
    "fahrzeug_id_zahl": ("kalenderjahre", {"fahrzeug_id": 5}, "fahrzeug_id"),
    "mit_beendeten": ("fahrzeuge", {"mit_beendeten": "ja"}, "mit_beendeten"),
    "status": ("kostenposten", {"status": "bezahlt"}, "status"),
    "seite_null": ("protokoll", {"seite": 0}, "seite"),
    "je_seite_null": ("protokoll", {"je_seite": 0}, "je_seite"),
    "je_seite_201": ("protokoll", {"je_seite": 201}, "je_seite"),
    "vergleich_101": (
        "vergleich",
        {"fahrzeug_ids": [FEHLENDE_ID] * 101},
        "fahrzeug_ids",
    ),
    "tabelle_staffel": (
        "papierkorb_wiederherstellen",
        {"tabelle": "staffel"},
        "tabelle",
    ),
    "tabelle_protokoll": (
        "papierkorb_wiederherstellen",
        {"tabelle": "protokoll"},
        "tabelle",
    ),
    "tabelle_sql": (
        "papierkorb_endgueltig_loeschen",
        {"tabelle": "tankung; DROP TABLE tankung"},
        "tabelle",
    ),
    "nicht_bestaetigt": (
        "papierkorb_endgueltig_loeschen",
        {"bestaetigt": False},
        "bestaetigt",
    ),
    "bestaetigung_fehlt": (
        "papierkorb_endgueltig_loeschen",
        {"bestaetigt": None},
        "bestaetigt",
    ),
    "liste": ("auswahlliste_speichern", {"liste": "farben"}, "liste"),
    "werte_fehlt": ("tankung_speichern", {"werte": None}, "werte"),
    "werte_zahl": ("kostenposten_speichern", {"werte": 5}, "werte"),
    "eintrag_id_format": ("tankung_speichern", {"eintrag_id": WERT}, "eintrag_id"),
    "loeschen_ohne_id": ("tankung_loeschen", {"eintrag_id": None}, "eintrag_id"),
    "datum_bestaetigen": ("posten_bestaetigen", {"datum": "01.02.2025"}, "datum"),
}


@pytest.mark.parametrize("fall", FALSCH)
async def test_eingabe_passt_nicht_zum_schema(umgebung, fall):
    """`None` in der Abweichung entfernt den Schlüssel aus der gültigen Eingabe."""
    befehl, abweichung, feld = FALSCH[fall]
    eingabe = await umgebung.eingabe(befehl, "admin") | abweichung
    eingabe = {name: wert for name, wert in eingabe.items() if wert is not None}
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(befehl, **eingabe)
    _ungueltig(fehler, feld)
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    ("spalte", "wert"),
    [
        ("id", FEHLENDE_ID),
        ("erstellt_von", "ab" * 16),
        ("geloescht_am", "2025-01-01T00:00:00+00:00"),
        ("quelle", "sync"),
        ("unbekannte_spalte", 1),
    ],
)
async def test_nur_spalten_der_festen_listen(umgebung, spalte, wert):
    werte = tankung(umgebung.ids["a"], "2025-07-01", 12500) | {spalte: wert}
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("tankung_speichern", werte=werte)
    assert fehler["code"] == "invalid_format"
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    ("spalte", "wert"),
    [
        ("km", WERT),
        ("menge_ml", WERT),
        ("menge_ml", 0),
        ("zeitpunkt", WERT),
        ("zeitpunkt", "2025-07-01T12:00:00"),
        ("tags", WERT),
        ("kurs_eur", WERT),
    ],
)
async def test_falsche_werte_in_spalten(umgebung, spalte, wert):
    """Schema oder Datenschicht lehnen ab; die Meldung nennt nur den Namen."""
    werte = tankung(umgebung.ids["a"], "2025-07-01", 12500) | {spalte: wert}
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("tankung_speichern", werte=werte)
    assert fehler["code"] in ("invalid_format", "ungueltige_daten")
    assert WERT not in fehler["message"]
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    ("befehl", "eingabe"),
    [
        ("einstellungen_speichern", {"papierkorb_tage": "dreißig"}),
        ("einstellungen_speichern", {"protokoll_monate": -1}),
        (
            "berechtigung_speichern",
            {"benutzer_id": "AB" * 16, "erfassen": True, "finanzdetails": True},
        ),
        (
            "berechtigung_speichern",
            {"benutzer_id": "ab" * 16, "erfassen": 1, "finanzdetails": True},
        ),
        ("berechtigung_entfernen", {"benutzer_id": "kurz"}),
        ("auswahlliste_speichern", {"liste": "tags", "werte": ["a", "a"]}),
        ("auswahlliste_speichern", {"liste": "tags", "werte": [""]}),
        ("auswahlliste_speichern", {"liste": "tags", "werte": [1]}),
        ("auswahlliste_speichern", {"liste": "kraftstoffsorten", "werte": "E10"}),
        ("auswahlliste_speichern", {"liste": "unterarten", "werte": ["a"]}),
    ],
)
async def test_ungueltige_einstellungen_und_listen(umgebung, befehl, eingabe):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(befehl, **eingabe)
    assert fehler["code"] in ("invalid_format", "ungueltige_daten")
    assert await umgebung.dump() == vorher


# --------------------------------------------------------------------- Grenzwerte
async def test_text_hoechstens_2000_zeichen(umgebung):
    werte = tankung(umgebung.ids["a"], "2025-07-01", 12500)
    fehler = await umgebung.fehler(
        "tankung_speichern", werte=werte | {"kommentar": "x" * 2001}
    )
    assert fehler["code"] == "invalid_format"
    assert "kommentar" in fehler["message"]
    assert "xxx" not in fehler["message"]
    await umgebung.ok("tankung_speichern", werte=werte | {"kommentar": "x" * 2000})


async def test_listen_hoechstens_100_eintraege(umgebung):
    zuviel = [f"tag{n}" for n in range(101)]
    werte = tankung(umgebung.ids["a"], "2025-07-01", 12500)
    for befehl, eingabe in (
        ("auswahlliste_speichern", {"liste": "tags", "werte": zuviel}),
        ("tankung_speichern", {"werte": werte | {"tags": zuviel}}),
    ):
        fehler = await umgebung.fehler(befehl, **eingabe)
        assert fehler["code"] == "invalid_format", fehler
    await umgebung.ok("auswahlliste_speichern", liste="tags", werte=zuviel[:100])
    await umgebung.ok("tankung_speichern", werte=werte | {"tags": zuviel[:100]})


async def test_n2_unterarten_listen_hoechstens_100_eintraege(umgebung):
    """AP05 Teil B: Listen höchstens 100 Einträge, auch unterhalb von `werte`."""
    zuviel = [f"art{n}" for n in range(101)]
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "auswahlliste_speichern", liste="unterarten", werte={"wartung": zuviel}
    )
    assert fehler["code"] == "invalid_format", fehler
    assert "art1" not in fehler["message"]
    assert await umgebung.dump() == vorher
    await umgebung.ok(
        "auswahlliste_speichern", liste="unterarten", werte={"wartung": zuviel[:100]}
    )


@pytest.mark.parametrize("kategorie", ["Ungültig Ä", "x" * 41, "", "gross_Klein"])
async def test_n2_unterarten_ungueltige_kategorie_mit_langer_liste(umgebung, kategorie):
    zuviel = [f"art{n}" for n in range(101)]
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "auswahlliste_speichern", liste="unterarten", werte={kategorie: zuviel}
    )
    assert fehler["code"] in ("invalid_format", "ungueltige_daten"), fehler
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    ("befehl", "eingabe"),
    [
        ("protokoll", {"seite": 1, "je_seite": 1}),
        ("protokoll", {"je_seite": 200}),
        ("vergleich", {"fahrzeug_ids": []}),
    ],
)
async def test_grenzwerte_werden_angenommen(umgebung, befehl, eingabe):
    await umgebung.ok(befehl, **eingabe)
