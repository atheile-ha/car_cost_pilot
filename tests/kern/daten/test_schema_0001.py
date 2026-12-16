"""Schema 0001 (Schemaversion 1): Tabellen und alle durch die Datenbank erzwungenen Regeln.

Grundlage: Datenmodell §2–§4 und das getestete Schema Version 1. Die Schemadatei liegt laut
Architektur §5 unter `kern/daten/schema/0001_initial.sql`. Alle Werte sind erfunden.
"""

from __future__ import annotations

import sqlite3
import uuid
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[3]
SCHEMA = (
    WURZEL
    / "custom_components"
    / "car_cost_pilot"
    / "kern"
    / "daten"
    / "schema"
    / "0001_initial.sql"
)

JETZT = "2030-03-01T10:15:00+01:00"
WEGLASSEN = object()

TABELLEN = {
    "fahrzeug",
    "staffel",
    "besitz",
    "regel",
    "tankung",
    "ladung",
    "kostenposten",
    "restwert",
    "bordcomputer",
    "einstellung",
    "berechtigung",
    "protokoll",
}

META = {
    "erstellt_am",
    "erstellt_von",
    "geaendert_am",
    "geaendert_von",
    "quelle",
    "geloescht_am",
}

SPALTEN = {
    "fahrzeug": META
    | {
        "id",
        "typ",
        "name",
        "hersteller",
        "modell",
        "antrieb",
        "kraftstoffart",
        "kennzeichen",
        "fin",
        "baujahr",
        "tankvolumen_ml",
        "kraftstoffsorte_standard",
        "akku_netto_wh",
        "quelle_kraftstoff",
        "quelle_strom",
        "pflichtfelder",
        "anzeige_bezug",
        "min_strecke_extremwerte_km",
        "mindest_km_verlauf",
        "notiz",
    },
    "staffel": META | {"id", "name", "gueltig_ab", "basis_tage", "stufen"},
    "besitz": META
    | {
        "id",
        "fahrzeug_id",
        "art",
        "bezugsweg",
        "finanzierung",
        "beginn",
        "anmeldedatum",
        "km_beginn",
        "ende",
        "ende_geplant",
        "kaufpreis_cent",
        "verkaufspreis_cent",
        "rate_cent",
        "sonderzahlung_cent",
        "versicherung_inklusive",
        "vereinbarte_laufleistung_km",
        "laufleistung_bezug",
        "km_modell",
        "staffel_id",
        "satz_mehr_eur_km",
        "satz_minder_eur_km",
        "bruttolistenpreis_cent",
        "zinssatz",
    },
    "regel": META
    | {
        "id",
        "fahrzeug_id",
        "kategorie",
        "unterart",
        "bezeichnung",
        "betraege",
        "intervall_monate",
        "faelligkeitstag",
        "start",
        "ende",
        "modus",
        "leistungszeitraum",
        "erzeugt_bis",
    },
    "tankung": META
    | {
        "id",
        "fahrzeug_id",
        "zeitpunkt",
        "km",
        "menge_ml",
        "betrag_cent",
        "original_betrag_cent",
        "waehrung",
        "kurs_eur",
        "voll",
        "fuellstand_prozent",
        "kraftstoffsorte",
        "land",
        "anzeige_verbrauch",
        "tags",
        "merker",
        "kommentar",
    },
    "ladung": META
    | {
        "id",
        "fahrzeug_id",
        "herkunft",
        "quelle_domain",
        "session_id",
        "revision",
        "start",
        "ende",
        "km",
        "wh_gemessen",
        "wh_abgerechnet",
        "wh_soc",
        "akku_netto_wh",
        "energie_quelle",
        "soc_vor",
        "soc_nach",
        "betrag_cent",
        "waehrung",
        "kosten_status",
        "ladeart",
        "ort_typ",
        "ort_name",
        "leistung_w",
        "tags",
        "merker",
        "kommentar",
    },
    "kostenposten": META
    | {
        "id",
        "fahrzeug_id",
        "datum",
        "kategorie",
        "unterart",
        "bezeichnung",
        "betrag_cent",
        "positionen",
        "km",
        "leistung_von",
        "leistung_bis",
        "durchgefuehrt_von",
        "material",
        "bemerkung",
        "tags",
        "regel_id",
        "regel_faellig_am",
        "status",
    },
    "restwert": META | {"id", "fahrzeug_id", "datum", "wert_cent", "quelle_art", "km"},
    "bordcomputer": META
    | {
        "id",
        "fahrzeug_id",
        "art",
        "datum",
        "km",
        "verbrauch",
        "einheit",
        "km_elektrisch",
        "reset",
        "drive_score",
    },
    "einstellung": {"schluessel", "wert", "geaendert_am", "geaendert_von"},
    "berechtigung": {
        "benutzer_id",
        "erfassen",
        "finanzdetails",
        "geaendert_am",
        "geaendert_von",
    },
    "protokoll": {
        "id",
        "zeitpunkt",
        "benutzer",
        "aktion",
        "tabelle",
        "eintrag_id",
        "vorher",
        "nachher",
    },
}

KATEGORIEN = [
    "behoerde",
    "versicherung",
    "leasing_miete",
    "pflege",
    "wartung",
    "sonstiges",
    "dienstwagen",
    "einnahme",
    "einnahme_energie",
]

# Tabellen mit Fremdschlüssel auf das Fahrzeug (Löschen kaskadiert).
KINDTABELLEN = [
    "besitz",
    "regel",
    "tankung",
    "ladung",
    "kostenposten",
    "restwert",
    "bordcomputer",
]


# --------------------------------------------------------------------- Hilfen
@pytest.fixture
def db():
    """Leere In-Memory-Datenbank mit Schema 0001 und aktiven Fremdschlüsseln."""
    verbindung = sqlite3.connect(":memory:", isolation_level=None)
    verbindung.execute("PRAGMA foreign_keys = ON")
    verbindung.executescript(SCHEMA.read_text(encoding="utf-8"))
    verbindung.execute("PRAGMA foreign_keys = ON")
    yield verbindung
    verbindung.close()


def _neue_id() -> str:
    return str(uuid.uuid4())


def _grundzeile(tabelle: str, fz: str | None) -> dict:
    """Gültige Mindestzeile je Tabelle (erfundene Werte)."""
    zeilen = {
        "fahrzeug": {
            "id": _neue_id(),
            "name": "Testwagen Blau",
            "hersteller": "Beispielwerke",
            "modell": "Kompakt 1.0",
            "antrieb": "verbrenner",
            "kraftstoffart": "benzin",
            "erstellt_am": JETZT,
        },
        "staffel": {
            "id": _neue_id(),
            "name": "Musterstaffel",
            "gueltig_ab": "2030-01-01",
            "stufen": '[{"ab_km": 10000, "aufschlag_cent": 1000}]',
            "erstellt_am": JETZT,
        },
        "besitz": {
            "id": _neue_id(),
            "fahrzeug_id": fz,
            "art": "kauf",
            "bezugsweg": "freier_markt",
            "beginn": "2030-01-01",
            "km_beginn": 1000,
            "kaufpreis_cent": 1_500_000,
            "erstellt_am": JETZT,
        },
        "regel": {
            "id": _neue_id(),
            "fahrzeug_id": fz,
            "kategorie": "versicherung",
            "bezeichnung": "Haftpflicht",
            "betraege": '[{"ab": "2030-01-01", "betrag_cent": 50000}]',
            "intervall_monate": 12,
            "faelligkeitstag": 1,
            "start": "2030-01-01",
            "modus": "automatisch",
            "erstellt_am": JETZT,
        },
        "tankung": {
            "id": _neue_id(),
            "fahrzeug_id": fz,
            "zeitpunkt": JETZT,
            "km": 1500,
            "menge_ml": 45123,
            "betrag_cent": 8123,
            "erstellt_am": JETZT,
        },
        "ladung": {
            "id": _neue_id(),
            "fahrzeug_id": fz,
            "herkunft": "manuell",
            "start": JETZT,
            "km": 1500,
            "wh_gemessen": 30125,
            "betrag_cent": 900,
            "erstellt_am": JETZT,
        },
        "kostenposten": {
            "id": _neue_id(),
            "fahrzeug_id": fz,
            "datum": "2030-03-01",
            "kategorie": "wartung",
            "bezeichnung": "Inspektion",
            "betrag_cent": 25000,
            "erstellt_am": JETZT,
        },
        "restwert": {
            "id": _neue_id(),
            "fahrzeug_id": fz,
            "datum": "2030-03-01",
            "wert_cent": 1_200_000,
            "quelle_art": "schaetzung",
            "erstellt_am": JETZT,
        },
        "bordcomputer": {
            "id": _neue_id(),
            "fahrzeug_id": fz,
            "art": "ablesung",
            "datum": "2030-03-01",
            "km": 1500,
            "verbrauch": "6.5",
            "einheit": "l_100km",
            "erstellt_am": JETZT,
        },
        "einstellung": {"schluessel": "test_" + _neue_id(), "wert": "30"},
        "berechtigung": {
            "benutzer_id": _neue_id(),
            "geaendert_am": JETZT,
            "geaendert_von": "admin-benutzer",
        },
        "protokoll": {
            "zeitpunkt": JETZT,
            "aktion": "anlegen",
            "tabelle": "fahrzeug",
        },
    }
    return zeilen[tabelle]


def einfuegen(db: sqlite3.Connection, tabelle: str, /, **abweichungen) -> str | int:
    """Gültige Zeile mit Abweichungen einfügen; WEGLASSEN entfernt eine Spalte."""
    fz = abweichungen.pop("_fz", None)
    if fz is None and tabelle in KINDTABELLEN and "fahrzeug_id" not in abweichungen:
        fz = einfuegen(db, "fahrzeug")
    werte = _grundzeile(tabelle, fz)
    werte.update(abweichungen)
    werte = {k: v for k, v in werte.items() if v is not WEGLASSEN}
    spalten = ", ".join(werte)
    platzhalter = ", ".join("?" for _ in werte)
    cursor = db.execute(
        f"INSERT INTO {tabelle} ({spalten}) VALUES ({platzhalter})",
        list(werte.values()),
    )
    if tabelle == "protokoll":
        return cursor.lastrowid
    return werte.get("id", werte.get("schluessel", werte.get("benutzer_id")))


def lesen(db: sqlite3.Connection, tabelle: str, spalte: str, schluessel: str, wert):
    return db.execute(
        f"SELECT {spalte} FROM {tabelle} WHERE {schluessel} = ?", (wert,)
    ).fetchone()[0]


def _pk(tabelle: str) -> str:
    return {"einstellung": "schluessel", "berechtigung": "benutzer_id"}.get(
        tabelle, "id"
    )


# --------------------------------------------------------------- Struktur
def test_schemadatei_liegt_am_vorgesehenen_ort():
    assert SCHEMA.is_file()


def test_genau_die_zwoelf_tabellen(db):
    namen = {
        z[0]
        for z in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
            " AND name NOT LIKE 'sqlite_%'"
        )
    }
    assert namen == TABELLEN


@pytest.mark.parametrize("tabelle", sorted(TABELLEN))
def test_tabelle_ist_strict(db, tabelle):
    zeile = db.execute(
        "SELECT strict FROM pragma_table_list WHERE name = ? AND schema = 'main'",
        (tabelle,),
    ).fetchone()
    assert zeile == (1,)


@pytest.mark.parametrize("tabelle", sorted(TABELLEN))
def test_spalten_je_tabelle(db, tabelle):
    spalten = {z[1] for z in db.execute(f"PRAGMA table_info({tabelle})")}
    assert spalten == SPALTEN[tabelle]


@pytest.mark.parametrize(
    ("index", "tabelle", "spalten"),
    [
        ("tankung_fz", "tankung", ["fahrzeug_id", "zeitpunkt", "km"]),
        ("ladung_fz", "ladung", ["fahrzeug_id", "start", "km"]),
        ("kostenposten_fz", "kostenposten", ["fahrzeug_id", "datum"]),
        ("bordcomputer_fz", "bordcomputer", ["fahrzeug_id", "art", "datum"]),
        ("protokoll_eintrag", "protokoll", ["tabelle", "eintrag_id"]),
    ],
)
def test_indizes(db, index, tabelle, spalten):
    zeile = db.execute(
        "SELECT tbl_name FROM sqlite_master WHERE type = 'index' AND name = ?",
        (index,),
    ).fetchone()
    assert zeile == (tabelle,)
    gefunden = [z[2] for z in db.execute(f"PRAGMA index_info({index})")]
    assert gefunden == spalten


def test_schema_ohne_berechnete_spalten(db):
    """Berechnete Werte werden nie gespeichert (keine generierten Spalten)."""
    for tabelle in TABELLEN:
        versteckt = [
            z for z in db.execute(f"PRAGMA table_xinfo({tabelle})") if z[6] != 0
        ]
        assert versteckt == []


def test_gueltige_grundzeilen_aller_tabellen(db):
    for tabelle in sorted(TABELLEN):
        einfuegen(db, tabelle)
    for tabelle in TABELLEN:
        anzahl = db.execute(f"SELECT count(*) FROM {tabelle}").fetchone()[0]
        assert anzahl >= 1


# ------------------------------------------------------------- Pflichtspalten
PFLICHT = [
    ("fahrzeug", "name"),
    ("fahrzeug", "hersteller"),
    ("fahrzeug", "modell"),
    ("fahrzeug", "antrieb"),
    ("fahrzeug", "kraftstoffart"),
    ("fahrzeug", "erstellt_am"),
    ("fahrzeug", "pflichtfelder"),
    ("fahrzeug", "typ"),
    ("fahrzeug", "quelle"),
    ("staffel", "name"),
    ("staffel", "gueltig_ab"),
    ("staffel", "stufen"),
    ("staffel", "erstellt_am"),
    ("besitz", "fahrzeug_id"),
    ("besitz", "art"),
    ("besitz", "bezugsweg"),
    ("besitz", "beginn"),
    ("besitz", "km_beginn"),
    ("besitz", "erstellt_am"),
    ("regel", "fahrzeug_id"),
    ("regel", "kategorie"),
    ("regel", "bezeichnung"),
    ("regel", "betraege"),
    ("regel", "intervall_monate"),
    ("regel", "faelligkeitstag"),
    ("regel", "start"),
    ("regel", "modus"),
    ("regel", "erstellt_am"),
    ("tankung", "fahrzeug_id"),
    ("tankung", "zeitpunkt"),
    ("tankung", "km"),
    ("tankung", "menge_ml"),
    ("tankung", "betrag_cent"),
    ("tankung", "erstellt_am"),
    ("tankung", "tags"),
    ("tankung", "merker"),
    ("tankung", "waehrung"),
    ("ladung", "fahrzeug_id"),
    ("ladung", "herkunft"),
    ("ladung", "start"),
    ("ladung", "km"),
    ("ladung", "wh_gemessen"),
    ("ladung", "betrag_cent"),
    ("ladung", "erstellt_am"),
    ("ladung", "tags"),
    ("kostenposten", "fahrzeug_id"),
    ("kostenposten", "datum"),
    ("kostenposten", "kategorie"),
    ("kostenposten", "bezeichnung"),
    ("kostenposten", "betrag_cent"),
    ("kostenposten", "erstellt_am"),
    ("kostenposten", "status"),
    ("restwert", "fahrzeug_id"),
    ("restwert", "datum"),
    ("restwert", "wert_cent"),
    ("restwert", "quelle_art"),
    ("restwert", "erstellt_am"),
    ("bordcomputer", "fahrzeug_id"),
    ("bordcomputer", "art"),
    ("bordcomputer", "datum"),
    ("bordcomputer", "erstellt_am"),
    ("einstellung", "wert"),
    ("berechtigung", "geaendert_am"),
    ("berechtigung", "geaendert_von"),
    ("protokoll", "zeitpunkt"),
    ("protokoll", "aktion"),
    ("protokoll", "tabelle"),
]


@pytest.mark.parametrize(("tabelle", "spalte"), PFLICHT)
def test_pflichtspalte_ohne_wert_abgelehnt(db, tabelle, spalte):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, tabelle, **{spalte: None})


@pytest.mark.parametrize("tabelle", sorted(TABELLEN - {"protokoll"}))
def test_primaerschluessel_eindeutig_und_nicht_leer(db, tabelle):
    pk = _pk(tabelle)
    wert = einfuegen(db, tabelle)
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, tabelle, **{pk: wert})
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, tabelle, **{pk: None})


def test_protokoll_id_wird_fortlaufend_vergeben(db):
    erste = einfuegen(db, "protokoll")
    zweite = einfuegen(db, "protokoll")
    assert isinstance(erste, int)
    assert zweite > erste


# ------------------------------------------------------------- Standardwerte
STANDARDWERTE = [
    ("fahrzeug", "typ", "real"),
    ("fahrzeug", "pflichtfelder", "{}"),
    ("fahrzeug", "anzeige_bezug", "tankung"),
    ("fahrzeug", "min_strecke_extremwerte_km", 100),
    ("fahrzeug", "mindest_km_verlauf", 2000),
    ("fahrzeug", "quelle", "manuell"),
    ("staffel", "basis_tage", 365),
    ("staffel", "quelle", "manuell"),
    ("besitz", "finanzierung", "netto"),
    ("besitz", "ende_geplant", 0),
    ("besitz", "quelle", "manuell"),
    ("regel", "leistungszeitraum", 1),
    ("regel", "quelle", "manuell"),
    ("tankung", "waehrung", "EUR"),
    ("tankung", "voll", 1),
    ("tankung", "land", "DE"),
    ("tankung", "tags", "[]"),
    ("tankung", "merker", "[]"),
    ("tankung", "quelle", "manuell"),
    ("ladung", "waehrung", "EUR"),
    ("ladung", "kosten_status", "final"),
    ("ladung", "tags", "[]"),
    ("ladung", "merker", "[]"),
    ("kostenposten", "status", "gebucht"),
    ("kostenposten", "tags", "[]"),
    ("kostenposten", "quelle", "manuell"),
    ("restwert", "quelle", "manuell"),
    ("bordcomputer", "reset", 0),
    ("bordcomputer", "quelle", "manuell"),
    ("berechtigung", "erfassen", 0),
    ("berechtigung", "finanzdetails", 0),
]


@pytest.mark.parametrize(("tabelle", "spalte", "erwartet"), STANDARDWERTE)
def test_standardwerte(db, tabelle, spalte, erwartet):
    schluessel = einfuegen(db, tabelle)
    assert lesen(db, tabelle, spalte, _pk(tabelle), schluessel) == erwartet


@pytest.mark.parametrize(
    "tabelle", sorted(TABELLEN - {"einstellung", "berechtigung", "protokoll"})
)
def test_papierkorb_spalte_standardmaessig_leer(db, tabelle):
    schluessel = einfuegen(db, tabelle)
    assert lesen(db, tabelle, "geloescht_am", "id", schluessel) is None


# ------------------------------------------------------- Feste Wertelisten
WERTELISTEN = [
    ("fahrzeug", "typ", ["real", "szenario"], "plan"),
    ("fahrzeug", "anzeige_bezug", ["tankung", "reset"], "monat"),
    ("besitz", "bezugsweg", ["firmenangehoerige", "freier_markt"], "privat"),
    (
        "besitz",
        "finanzierung",
        ["netto", "gehaltsumwandlung", "sonstige"],
        "brutto",
    ),
    ("regel", "kategorie", KATEGORIEN, "tanken"),
    ("regel", "modus", ["automatisch", "bestaetigung"], "manuell"),
    ("ladung", "herkunft", ["manuell"], "import"),
    ("ladung", "kosten_status", ["final", "pending", "estimated"], "offen"),
    ("ladung", "ladeart", ["ac", "dc"], "hpc"),
    (
        "ladung",
        "ort_typ",
        ["zuhause_wallbox", "zuhause_sonstige", "extern"],
        "home_wallbox",
    ),
    ("kostenposten", "kategorie", KATEGORIEN, "kraftstoff"),
    ("kostenposten", "status", ["gebucht", "offen"], "bestaetigt"),
    (
        "restwert",
        "quelle_art",
        ["schaetzung", "dat_schwacke", "haendlerangebot", "verkauf"],
        "gutachten",
    ),
    (
        "protokoll",
        "aktion",
        [
            "anlegen",
            "aendern",
            "loeschen",
            "wiederherstellen",
            "import",
            "sync",
            "migration",
        ],
        "lesen",
    ),
]


@pytest.mark.parametrize(("tabelle", "spalte", "gueltig", "ungueltig"), WERTELISTEN)
def test_werteliste(db, tabelle, spalte, gueltig, ungueltig):
    for wert in gueltig:
        einfuegen(db, tabelle, **{spalte: wert})
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, tabelle, **{spalte: ungueltig})


def test_werteliste_beachtet_gross_klein(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "kostenposten", kategorie="Wartung")


@pytest.mark.parametrize(
    ("antrieb", "kraftstoffart", "akku"),
    [
        ("verbrenner", "benzin", None),
        ("verbrenner", "diesel", None),
        ("verbrenner", "lpg", None),
        ("verbrenner", "cng", None),
        ("hev", "benzin", None),
        ("phev", "benzin", 12_000),
        ("phev", "diesel", 12_000),
        ("elektro", "strom", 58_000),
    ],
)
def test_fahrzeug_gueltige_antriebe(db, antrieb, kraftstoffart, akku):
    einfuegen(
        db,
        "fahrzeug",
        antrieb=antrieb,
        kraftstoffart=kraftstoffart,
        akku_netto_wh=akku,
    )


@pytest.mark.parametrize(
    ("antrieb", "kraftstoffart"),
    [
        ("wasserstoff", "benzin"),
        ("verbrenner", "wasserstoff"),
        ("verbrenner", "Benzin"),
    ],
)
def test_fahrzeug_unbekannter_antrieb_oder_kraftstoff(db, antrieb, kraftstoffart):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "fahrzeug", antrieb=antrieb, kraftstoffart=kraftstoffart)


# ------------------------------------------------ Antrieb und Energiespeicher
@pytest.mark.parametrize(
    ("antrieb", "kraftstoffart"),
    [
        ("verbrenner", "strom"),
        ("hev", "strom"),
        ("phev", "strom"),
        ("elektro", "benzin"),
    ],
)
def test_kraftstoffart_strom_genau_bei_elektro(db, antrieb, kraftstoffart):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db,
            "fahrzeug",
            antrieb=antrieb,
            kraftstoffart=kraftstoffart,
            akku_netto_wh=40_000,
        )


@pytest.mark.parametrize(
    ("antrieb", "kraftstoffart"), [("elektro", "strom"), ("phev", "benzin")]
)
def test_elektro_und_phev_brauchen_akkukapazitaet(db, antrieb, kraftstoffart):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "fahrzeug", antrieb=antrieb, kraftstoffart=kraftstoffart)


@pytest.mark.parametrize(
    ("antrieb", "kraftstoffart"), [("elektro", "strom"), ("phev", "diesel")]
)
def test_szenario_ohne_akkukapazitaet_erlaubt(db, antrieb, kraftstoffart):
    einfuegen(
        db, "fahrzeug", typ="szenario", antrieb=antrieb, kraftstoffart=kraftstoffart
    )


@pytest.mark.parametrize("spalte", ["tankvolumen_ml", "akku_netto_wh"])
@pytest.mark.parametrize("wert", [0, -1])
def test_fahrzeug_volumen_und_akku_positiv(db, spalte, wert):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "fahrzeug", **{spalte: wert})


def test_fahrzeug_volumen_und_akku_positiv_gueltig(db):
    einfuegen(db, "fahrzeug", tankvolumen_ml=50_000, akku_netto_wh=1)


# ----------------------------------------------------------- Ja/Nein-Werte
JA_NEIN = [
    ("besitz", "ende_geplant"),
    ("besitz", "versicherung_inklusive"),
    ("regel", "leistungszeitraum"),
    ("tankung", "voll"),
    ("bordcomputer", "reset"),
    ("berechtigung", "erfassen"),
    ("berechtigung", "finanzdetails"),
]


@pytest.mark.parametrize(("tabelle", "spalte"), JA_NEIN)
def test_ja_nein_nur_null_oder_eins(db, tabelle, spalte):
    einfuegen(db, tabelle, **{spalte: 0})
    einfuegen(db, tabelle, **{spalte: 1})
    for ungueltig in (2, -1, "ja"):
        with pytest.raises(sqlite3.IntegrityError):
            einfuegen(db, tabelle, **{spalte: ungueltig})


# ------------------------------------------------------------- Datumswerte
DATUMSSPALTEN = [
    ("staffel", "gueltig_ab"),
    ("besitz", "beginn"),
    ("besitz", "anmeldedatum"),
    ("besitz", "ende"),
    ("regel", "start"),
    ("regel", "ende"),
    ("regel", "erzeugt_bis"),
    ("kostenposten", "datum"),
    ("restwert", "datum"),
    ("bordcomputer", "datum"),
]
UNGUELTIGE_DATEN = [
    "2030-02-30",
    "2031-02-29",
    "2030-13-01",
    "2030-00-10",
    "2030-1-05",
    "01.03.2030",
    "2030-03-01T00:00:00",
    "2030-03-01 ",
    "",
    "morgen",
]


@pytest.mark.parametrize(("tabelle", "spalte"), DATUMSSPALTEN)
@pytest.mark.parametrize("wert", UNGUELTIGE_DATEN)
def test_ungueltiges_datum_abgelehnt(db, tabelle, spalte, wert):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, tabelle, **{spalte: wert})


@pytest.mark.parametrize(("tabelle", "spalte"), DATUMSSPALTEN)
def test_schalttag_gueltig(db, tabelle, spalte):
    einfuegen(db, tabelle, **{spalte: "2032-02-29"})


@pytest.mark.parametrize(
    ("tabelle", "spalte"),
    [
        ("besitz", "anmeldedatum"),
        ("besitz", "ende"),
        ("regel", "ende"),
        ("regel", "erzeugt_bis"),
    ],
)
def test_optionales_datum_darf_fehlen(db, tabelle, spalte):
    einfuegen(db, tabelle, **{spalte: None})


# ------------------------------------------------- AP4 Teil C: regel.erzeugt_bis
def test_erzeugt_bis_folgt_auf_leistungszeitraum(db):
    namen = [z[1] for z in db.execute("PRAGMA table_info(regel)")]
    assert namen[namen.index("leistungszeitraum") + 1] == "erzeugt_bis"


def test_erzeugt_bis_ist_text_ohne_standardwert(db):
    spalte = {z[1]: z for z in db.execute("PRAGMA table_info(regel)")}["erzeugt_bis"]
    assert spalte[2] == "TEXT"
    assert spalte[3] == 0
    assert spalte[4] is None


def test_erzeugt_bis_standardmaessig_leer(db):
    rid = einfuegen(db, "regel")
    assert lesen(db, "regel", "erzeugt_bis", "id", rid) is None


def test_erzeugt_bis_gueltiges_datum(db):
    rid = einfuegen(db, "regel", erzeugt_bis="2030-03-31")
    assert lesen(db, "regel", "erzeugt_bis", "id", rid) == "2030-03-31"


@pytest.mark.parametrize("wert", ["2030-02-30", "", "2030-1-5"])
def test_erzeugt_bis_ungueltig(db, wert):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "regel", erzeugt_bis=wert)


@pytest.mark.parametrize("wert", ["2030-02-30", "", "2030-1-5", 20300331])
def test_erzeugt_bis_beim_aendern_geprueft(db, wert):
    rid = einfuegen(db, "regel", erzeugt_bis="2030-03-31")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE regel SET erzeugt_bis = ? WHERE id = ?", (wert, rid))
    assert lesen(db, "regel", "erzeugt_bis", "id", rid) == "2030-03-31"
    db.execute("UPDATE regel SET erzeugt_bis = NULL WHERE id = ?", (rid,))
    assert lesen(db, "regel", "erzeugt_bis", "id", rid) is None


# ---------------------------------------------------------- Datentypen (STRICT)
@pytest.mark.parametrize(
    ("tabelle", "spalte", "wert"),
    [
        ("fahrzeug", "baujahr", "neunzehnhundert"),
        ("tankung", "km", "viel"),
        ("tankung", "betrag_cent", 12.5),
        ("tankung", "menge_ml", 45.5),
        ("kostenposten", "betrag_cent", "zehn Euro"),
        ("ladung", "soc_vor", "halb"),
        ("restwert", "wert_cent", b"\x00\x01"),
        ("fahrzeug", "name", b"\x00\x01"),
    ],
)
def test_falscher_datentyp_abgelehnt(db, tabelle, spalte, wert):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, tabelle, **{spalte: wert})


def test_geld_bleibt_ganzzahlig_in_cent(db):
    tid = einfuegen(db, "tankung", betrag_cent=8123, menge_ml=45123)
    zeile = db.execute(
        "SELECT betrag_cent, typeof(betrag_cent), menge_ml, typeof(menge_ml)"
        " FROM tankung WHERE id = ?",
        (tid,),
    ).fetchone()
    assert zeile == (8123, "integer", 45123, "integer")


# --------------------------------------------------------------- JSON-Spalten
JSON_ARRAY_SPALTEN = [
    ("staffel", "stufen"),
    ("regel", "betraege"),
    ("tankung", "tags"),
    ("tankung", "merker"),
    ("ladung", "tags"),
    ("ladung", "merker"),
    ("kostenposten", "positionen"),
    ("kostenposten", "tags"),
]


@pytest.mark.parametrize(("tabelle", "spalte"), JSON_ARRAY_SPALTEN)
@pytest.mark.parametrize("wert", ['{"a": 1}', '"text"', "42", "null"])
def test_json_spalte_muss_liste_sein(db, tabelle, spalte, wert):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, tabelle, **{spalte: wert})


@pytest.mark.parametrize(("tabelle", "spalte"), JSON_ARRAY_SPALTEN)
@pytest.mark.parametrize("wert", ["[1, 2", "kein json", "['a']"])
def test_json_spalte_ungueltiges_json_abgelehnt(db, tabelle, spalte, wert):
    # Ungültiges JSON kann je nach Auswertungsreihenfolge als Prüf- oder Funktionsfehler
    # gemeldet werden; beides verhindert das Speichern.
    with pytest.raises(sqlite3.DatabaseError):
        einfuegen(db, tabelle, **{spalte: wert})
    assert (
        db.execute(
            f"SELECT count(*) FROM {tabelle} WHERE {spalte} = ?", (wert,)
        ).fetchone()[0]
        == 0
    )


@pytest.mark.parametrize(("tabelle", "spalte"), JSON_ARRAY_SPALTEN)
def test_json_spalte_liste_gueltig(db, tabelle, spalte):
    einfuegen(db, tabelle, **{spalte: '[{"bezeichnung": "Teil", "betrag_cent": 100}]'})
    einfuegen(db, tabelle, **{spalte: "[]"})


def test_positionen_duerfen_fehlen(db):
    einfuegen(db, "kostenposten", positionen=None)


JSON_BELIEBIG = [
    ("fahrzeug", "quelle_kraftstoff"),
    ("fahrzeug", "quelle_strom"),
    ("fahrzeug", "pflichtfelder"),
    ("einstellung", "wert"),
    ("protokoll", "vorher"),
    ("protokoll", "nachher"),
]


@pytest.mark.parametrize(("tabelle", "spalte"), JSON_BELIEBIG)
@pytest.mark.parametrize("wert", ["{kein: json}", "['x']", "", "[1,"])
def test_json_spalte_nur_gueltiges_json(db, tabelle, spalte, wert):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, tabelle, **{spalte: wert})


@pytest.mark.parametrize(("tabelle", "spalte"), JSON_BELIEBIG)
@pytest.mark.parametrize("wert", ['{"typ": "manuell"}', "[]", '"text"', "30"])
def test_json_spalte_gueltiges_json(db, tabelle, spalte, wert):
    einfuegen(db, tabelle, **{spalte: wert})


@pytest.mark.parametrize(
    ("tabelle", "spalte"),
    [
        ("fahrzeug", "quelle_kraftstoff"),
        ("fahrzeug", "quelle_strom"),
        ("protokoll", "vorher"),
        ("protokoll", "nachher"),
    ],
)
def test_optionale_json_spalte_darf_leer_sein(db, tabelle, spalte):
    einfuegen(db, tabelle, **{spalte: None})


# ------------------------------------------------------------------- Besitz
def test_kauf_braucht_kaufpreis(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "besitz", art="kauf", kaufpreis_cent=None)


def test_leasing_braucht_rate(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db, "besitz", art="leasing_miete", kaufpreis_cent=None, rate_cent=None
        )
    einfuegen(db, "besitz", art="leasing_miete", kaufpreis_cent=None, rate_cent=29_900)


def test_dienstwagen_ohne_preis_und_rate(db):
    einfuegen(db, "besitz", art="dienstwagen", kaufpreis_cent=None)


def test_unbekannte_besitzart(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "besitz", art="geschenk")


def test_staffelmodell_braucht_staffel(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db,
            "besitz",
            art="leasing_miete",
            rate_cent=29_900,
            km_modell="staffel",
            staffel_id=None,
        )
    staffel = einfuegen(db, "staffel")
    einfuegen(
        db,
        "besitz",
        art="leasing_miete",
        rate_cent=29_900,
        km_modell="staffel",
        staffel_id=staffel,
    )


def test_satzmodell_ohne_staffel(db):
    einfuegen(
        db,
        "besitz",
        art="leasing_miete",
        rate_cent=29_900,
        km_modell="satz",
        satz_mehr_eur_km="0.0712",
        satz_minder_eur_km="0.0356",
    )


def test_unbekanntes_km_modell(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db, "besitz", art="leasing_miete", rate_cent=29_900, km_modell="pauschal"
        )


def test_staffel_muss_existieren(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db,
            "besitz",
            art="leasing_miete",
            rate_cent=29_900,
            km_modell="staffel",
            staffel_id=_neue_id(),
        )


def test_besitz_km_beginn_nicht_negativ(db):
    einfuegen(db, "besitz", km_beginn=0)
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "besitz", km_beginn=-1)


# --------------------------------- Bezug der vereinbarten Laufleistung (AP3 Teil C)
def _leasing(**abweichungen) -> dict:
    werte = {
        "art": "leasing_miete",
        "kaufpreis_cent": None,
        "rate_cent": 29_900,
        "vereinbarte_laufleistung_km": 15_000,
        "laufleistung_bezug": "jahr",
    }
    werte.update(abweichungen)
    return werte


def test_laufleistung_bezug_folgt_auf_vereinbarte_laufleistung(db):
    namen = [z[1] for z in db.execute("PRAGMA table_info(besitz)")]
    position = namen.index("vereinbarte_laufleistung_km")
    assert namen[position + 1] == "laufleistung_bezug"


def test_laufleistung_bezug_ist_text(db):
    typen = {z[1]: z[2] for z in db.execute("PRAGMA table_info(besitz)")}
    assert typen["laufleistung_bezug"] == "TEXT"


@pytest.mark.parametrize("bezug", ["jahr", "laufzeit"])
def test_laufleistung_bezug_gueltig(db, bezug):
    bid = einfuegen(db, "besitz", **_leasing(laufleistung_bezug=bezug))
    assert lesen(db, "besitz", "laufleistung_bezug", "id", bid) == bezug


@pytest.mark.parametrize("bezug", ["monat", "Jahr", "LAUFZEIT", "", "jahr "])
def test_laufleistung_bezug_unbekannter_wert(db, bezug):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "besitz", **_leasing(laufleistung_bezug=bezug))


def test_laufleistung_ohne_bezug_abgelehnt(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "besitz", **_leasing(laufleistung_bezug=None))


def test_bezug_ohne_laufleistung_abgelehnt(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "besitz", **_leasing(vereinbarte_laufleistung_km=None))


def test_laufleistung_und_bezug_beide_leer(db):
    bid = einfuegen(
        db,
        "besitz",
        **_leasing(vereinbarte_laufleistung_km=None, laufleistung_bezug=None),
    )
    assert lesen(db, "besitz", "laufleistung_bezug", "id", bid) is None
    bid = einfuegen(db, "besitz")
    assert lesen(db, "besitz", "laufleistung_bezug", "id", bid) is None


@pytest.mark.parametrize(
    ("sql", "parameter"),
    [
        ("UPDATE besitz SET laufleistung_bezug = ? WHERE id = ?", ("monat",)),
        ("UPDATE besitz SET laufleistung_bezug = ? WHERE id = ?", (None,)),
        ("UPDATE besitz SET vereinbarte_laufleistung_km = ? WHERE id = ?", (None,)),
    ],
)
def test_laufleistung_bezug_beim_aendern_geprueft(db, sql, parameter):
    bid = einfuegen(db, "besitz", **_leasing())
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(sql, (*parameter, bid))
    assert lesen(db, "besitz", "laufleistung_bezug", "id", bid) == "jahr"
    assert lesen(db, "besitz", "vereinbarte_laufleistung_km", "id", bid) == 15_000


def test_laufleistung_bezug_beim_aendern_ohne_laufleistung_abgelehnt(db):
    bid = einfuegen(db, "besitz")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "UPDATE besitz SET laufleistung_bezug = 'laufzeit' WHERE id = ?", (bid,)
        )


def test_laufleistung_und_bezug_gemeinsam_aenderbar(db):
    bid = einfuegen(db, "besitz", **_leasing())
    db.execute(
        "UPDATE besitz SET vereinbarte_laufleistung_km = ?, laufleistung_bezug = ?"
        " WHERE id = ?",
        (60_000, "laufzeit", bid),
    )
    assert lesen(db, "besitz", "laufleistung_bezug", "id", bid) == "laufzeit"
    db.execute(
        "UPDATE besitz SET vereinbarte_laufleistung_km = NULL,"
        " laufleistung_bezug = NULL WHERE id = ?",
        (bid,),
    )
    assert lesen(db, "besitz", "laufleistung_bezug", "id", bid) is None


def test_besitz_ende_nicht_vor_beginn(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "besitz", beginn="2030-05-02", ende="2030-05-01")
    einfuegen(db, "besitz", beginn="2030-05-01", ende="2030-05-01")


# ------------------------------------------- Besitzverhältnisse überlappen nie
def _fahrzeug_mit_besitz(db, beginn, ende):
    fz = einfuegen(db, "fahrzeug")
    bid = einfuegen(db, "besitz", _fz=fz, beginn=beginn, ende=ende)
    return fz, bid


@pytest.mark.parametrize(
    ("beginn", "ende"),
    [
        ("2030-12-31", "2031-06-30"),  # gleicher Tag wie Ende des ersten
        ("2029-06-01", "2030-01-01"),  # endet am Beginn des ersten
        ("2030-03-01", "2030-04-01"),  # liegt innerhalb
        ("2029-01-01", "2031-12-31"),  # umschließt
        ("2029-01-01", None),  # offen, beginnt vorher
        ("2030-06-01", None),  # offen, beginnt innerhalb
    ],
)
def test_ueberlappender_besitz_abgelehnt(db, beginn, ende):
    fz, _ = _fahrzeug_mit_besitz(db, "2030-01-01", "2030-12-31")
    with pytest.raises(sqlite3.IntegrityError, match="Besitzverhältnisse überlappen"):
        einfuegen(db, "besitz", _fz=fz, beginn=beginn, ende=ende)


@pytest.mark.parametrize(
    ("beginn", "ende"),
    [("2031-01-01", None), ("2029-01-01", "2029-12-31")],
)
def test_angrenzender_besitz_erlaubt(db, beginn, ende):
    fz, _ = _fahrzeug_mit_besitz(db, "2030-01-01", "2030-12-31")
    einfuegen(db, "besitz", _fz=fz, beginn=beginn, ende=ende)


def test_offener_besitz_blockiert_spaeteren(db):
    fz, _ = _fahrzeug_mit_besitz(db, "2030-01-01", None)
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "besitz", _fz=fz, beginn="2045-01-01", ende=None)
    einfuegen(db, "besitz", _fz=fz, beginn="2028-01-01", ende="2029-12-31")


def test_ueberlappung_bei_anderem_fahrzeug_erlaubt(db):
    _fahrzeug_mit_besitz(db, "2030-01-01", None)
    _fahrzeug_mit_besitz(db, "2030-01-01", None)


def test_geloeschter_besitz_zaehlt_nicht(db):
    fz, bid = _fahrzeug_mit_besitz(db, "2030-01-01", None)
    db.execute("UPDATE besitz SET geloescht_am = ? WHERE id = ?", (JETZT, bid))
    einfuegen(db, "besitz", _fz=fz, beginn="2030-06-01", ende=None)


def test_geloeschter_neuer_besitz_darf_ueberlappen(db):
    fz, _ = _fahrzeug_mit_besitz(db, "2030-01-01", None)
    einfuegen(db, "besitz", _fz=fz, beginn="2030-06-01", geloescht_am=JETZT)


def test_aenderung_auf_ueberlappung_abgelehnt(db):
    fz, _ = _fahrzeug_mit_besitz(db, "2030-01-01", "2030-12-31")
    zweiter = einfuegen(db, "besitz", _fz=fz, beginn="2031-01-01", ende=None)
    with pytest.raises(sqlite3.IntegrityError, match="Besitzverhältnisse überlappen"):
        db.execute("UPDATE besitz SET beginn = ? WHERE id = ?", ("2030-12-01", zweiter))
    assert lesen(db, "besitz", "beginn", "id", zweiter) == "2031-01-01"


def test_aenderung_ohne_ueberlappung_erlaubt(db):
    fz, erster = _fahrzeug_mit_besitz(db, "2030-01-01", None)
    db.execute(
        "UPDATE besitz SET ende = ?, verkaufspreis_cent = ? WHERE id = ?",
        ("2032-06-30", 900_000, erster),
    )
    einfuegen(db, "besitz", _fz=fz, beginn="2032-07-01", ende=None)


def test_wiederherstellen_aus_papierkorb_bei_ueberlappung_abgelehnt(db):
    fz, erster = _fahrzeug_mit_besitz(db, "2030-01-01", None)
    db.execute("UPDATE besitz SET geloescht_am = ? WHERE id = ?", (JETZT, erster))
    einfuegen(db, "besitz", _fz=fz, beginn="2030-06-01", ende=None)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE besitz SET geloescht_am = NULL WHERE id = ?", (erster,))


def test_verschieben_in_papierkorb_trotz_ueberlappung_erlaubt(db):
    fz, erster = _fahrzeug_mit_besitz(db, "2030-01-01", None)
    zweiter = einfuegen(db, "besitz", _fz=fz, beginn="2030-06-01", geloescht_am=JETZT)
    db.execute("UPDATE besitz SET geloescht_am = ? WHERE id = ?", (JETZT, erster))
    db.execute(
        "UPDATE besitz SET kaufpreis_cent = ? WHERE id = ?", (1_000_000, zweiter)
    )


# -------------------------------------------------------------------- Regel
@pytest.mark.parametrize(
    ("spalte", "ungueltig", "gueltig"),
    [
        ("intervall_monate", [0, -12], [1, 12]),
        ("faelligkeitstag", [0, 32, -1], [1, 15, 31]),
    ],
)
def test_regel_wertebereiche(db, spalte, ungueltig, gueltig):
    for wert in gueltig:
        einfuegen(db, "regel", **{spalte: wert})
    for wert in ungueltig:
        with pytest.raises(sqlite3.IntegrityError):
            einfuegen(db, "regel", **{spalte: wert})


# ------------------------------------------------------------------- Tankung
@pytest.mark.parametrize(
    ("spalte", "ungueltig", "gueltig"),
    [
        ("km", [-1], [0, 250_000]),
        ("menge_ml", [0, -1], [1, 45123]),
        ("betrag_cent", [-1], [0, 8123]),
    ],
)
def test_tankung_wertebereiche(db, spalte, ungueltig, gueltig):
    for wert in gueltig:
        einfuegen(db, "tankung", **{spalte: wert})
    for wert in ungueltig:
        with pytest.raises(sqlite3.IntegrityError):
            einfuegen(db, "tankung", **{spalte: wert})


@pytest.mark.parametrize(
    ("original", "kurs"),
    [(None, None), (7850, None), (None, "1.0345")],
)
def test_fremdwaehrung_braucht_originalbetrag_und_kurs(db, original, kurs):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db,
            "tankung",
            waehrung="CHF",
            original_betrag_cent=original,
            kurs_eur=kurs,
        )


def test_fremdwaehrung_vollstaendig(db):
    einfuegen(
        db,
        "tankung",
        waehrung="CHF",
        land="CH",
        original_betrag_cent=7850,
        kurs_eur="1.0345",
        betrag_cent=8121,
    )


def test_euro_ohne_originalbetrag(db):
    einfuegen(db, "tankung", waehrung="EUR")


# -------------------------------------------------------------------- Ladung
@pytest.mark.parametrize(
    ("spalte", "ungueltig", "gueltig"),
    [
        ("km", [-1], [0]),
        ("wh_gemessen", [-1], [0, 30125]),
        ("betrag_cent", [-1], [0]),
        ("soc_vor", [-0.1, 100.1], [0, 0.0, 55.5, 100]),
        ("soc_nach", [-1, 101], [0, 100.0]),
    ],
)
def test_ladung_wertebereiche(db, spalte, ungueltig, gueltig):
    for wert in gueltig:
        einfuegen(db, "ladung", **{spalte: wert})
    for wert in ungueltig:
        with pytest.raises(sqlite3.IntegrityError):
            einfuegen(db, "ladung", **{spalte: wert})


def test_ladung_wh_soc_nicht_negativ(db):
    """Änderung Z: Energie laut SOC-Hub ist nie negativ, 0 ist zulässig."""
    einfuegen(db, "ladung", wh_soc=0)
    einfuegen(db, "ladung", wh_soc=None)
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "ladung", wh_soc=-1)


def test_ladung_akku_netto_wh_positiv(db):
    einfuegen(db, "ladung", akku_netto_wh=1)
    einfuegen(db, "ladung", akku_netto_wh=None)
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "ladung", akku_netto_wh=0)


@pytest.mark.parametrize("wert", ["gemessen", "manuell", "berechnet", None])
def test_ladung_energie_quelle_gueltig(db, wert):
    einfuegen(db, "ladung", energie_quelle=wert)


@pytest.mark.parametrize("wert", ["geschaetzt", "Gemessen", ""])
def test_ladung_energie_quelle_ungueltig(db, wert):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "ladung", energie_quelle=wert)


def test_ladung_neue_spalten_ganzzahlig(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "ladung", wh_soc="viel")
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "ladung", akku_netto_wh=1.5)


def test_fahrzeug_ohne_spalte_eco_coach(db):
    """Änderung Z: Der Eco-Coach-Schalter am Fahrzeug entfällt."""
    spalten = {z[1] for z in db.execute("PRAGMA table_info(fahrzeug)")}
    assert "eco_coach" not in spalten
    with pytest.raises(sqlite3.OperationalError):
        einfuegen(db, "fahrzeug", eco_coach=0)


def test_neue_ladungsspalten_folgen_auf_wh_abgerechnet(db):
    namen = [z[1] for z in db.execute("PRAGMA table_info(ladung)")]
    position = namen.index("wh_abgerechnet")
    assert namen[position + 1 : position + 4] == [
        "wh_soc",
        "akku_netto_wh",
        "energie_quelle",
    ]


def _integrationsladung(**abweichungen):
    werte = {
        "herkunft": "integration",
        "quelle_domain": "lade_beispiel",
        "session_id": "sitzung-0001",
        "revision": 1,
    }
    werte.update(abweichungen)
    return werte


@pytest.mark.parametrize("fehlt", ["quelle_domain", "session_id", "revision"])
def test_integrationsladung_braucht_quelle_sitzung_revision(db, fehlt):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "ladung", **_integrationsladung(**{fehlt: None}))


def test_integrationsladung_eindeutig_je_quelle_und_sitzung(db):
    fz = einfuegen(db, "fahrzeug")
    einfuegen(db, "ladung", _fz=fz, **_integrationsladung())
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "ladung", _fz=fz, **_integrationsladung(revision=2))
    einfuegen(db, "ladung", _fz=fz, **_integrationsladung(session_id="sitzung-0002"))
    einfuegen(db, "ladung", _fz=fz, **_integrationsladung(quelle_domain="lade_zwei"))


def test_manuelle_ladungen_ohne_sitzung_mehrfach(db):
    fz = einfuegen(db, "fahrzeug")
    einfuegen(db, "ladung", _fz=fz)
    einfuegen(db, "ladung", _fz=fz)


# -------------------------------------------------------------- Kostenposten
@pytest.mark.parametrize("betrag", [0, -5000, 25000])
def test_kostenposten_betrag_auch_negativ_oder_null(db, betrag):
    einfuegen(db, "kostenposten", betrag_cent=betrag)


@pytest.mark.parametrize(
    ("von", "bis"),
    [("2030-01-01", None), (None, "2030-12-31"), ("2030-12-31", "2030-01-01")],
)
def test_leistungszeitraum_vollstaendig_und_aufsteigend(db, von, bis):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "kostenposten", leistung_von=von, leistung_bis=bis)


@pytest.mark.parametrize(
    ("von", "bis"),
    [(None, None), ("2030-01-01", "2030-12-31"), ("2030-06-01", "2030-06-01")],
)
def test_leistungszeitraum_gueltig(db, von, bis):
    einfuegen(db, "kostenposten", leistung_von=von, leistung_bis=bis)


def test_regel_erzeugt_je_faelligkeit_genau_einen_posten(db):
    fz = einfuegen(db, "fahrzeug")
    regel = einfuegen(db, "regel", _fz=fz)
    einfuegen(db, "kostenposten", _fz=fz, regel_id=regel, regel_faellig_am="2030-01-01")
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db, "kostenposten", _fz=fz, regel_id=regel, regel_faellig_am="2030-01-01"
        )
    einfuegen(db, "kostenposten", _fz=fz, regel_id=regel, regel_faellig_am="2031-01-01")


def test_posten_ohne_regel_mehrfach(db):
    fz = einfuegen(db, "fahrzeug")
    einfuegen(db, "kostenposten", _fz=fz)
    einfuegen(db, "kostenposten", _fz=fz)


def test_kostenposten_regel_muss_existieren(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db, "kostenposten", regel_id=_neue_id(), regel_faellig_am="2030-01-01"
        )


# ------------------------------------------------------------------ Restwert
def test_restwert_nicht_negativ(db):
    einfuegen(db, "restwert", wert_cent=0)
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "restwert", wert_cent=-1)


# -------------------------------------------------------------- Bordcomputer
def test_ablesung_braucht_km(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "bordcomputer", art="ablesung", km=None)


def test_eco_coach_ohne_km(db):
    einfuegen(
        db,
        "bordcomputer",
        art="eco_coach",
        datum="2030-03-01",
        km=None,
        verbrauch=None,
        einheit=None,
        drive_score="78",
    )


def test_unbekannte_bordcomputer_art(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "bordcomputer", art="schaetzung")


@pytest.mark.parametrize(("verbrauch", "einheit"), [("6.5", None), (None, "l_100km")])
def test_verbrauch_nur_mit_einheit(db, verbrauch, einheit):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db,
            "bordcomputer",
            verbrauch=verbrauch,
            einheit=einheit,
            km_elektrisch=120,
        )


@pytest.mark.parametrize("einheit", ["l_100km", "kwh_100km"])
def test_gueltige_einheiten(db, einheit):
    einfuegen(db, "bordcomputer", verbrauch="16.8", einheit=einheit)


def test_unbekannte_einheit(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "bordcomputer", verbrauch="6.5", einheit="mpg")


def test_bordcomputer_braucht_mindestens_einen_messwert(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(
            db,
            "bordcomputer",
            verbrauch=None,
            einheit=None,
            km_elektrisch=None,
            drive_score=None,
        )


@pytest.mark.parametrize(
    "werte",
    [
        {"verbrauch": None, "einheit": None, "km_elektrisch": 0},
        {"verbrauch": None, "einheit": None, "drive_score": "81"},
        {"verbrauch": "5.9", "einheit": "l_100km"},
    ],
)
def test_bordcomputer_ein_messwert_genuegt(db, werte):
    einfuegen(db, "bordcomputer", **werte)


def test_km_elektrisch_nicht_negativ(db):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "bordcomputer", km_elektrisch=-1)


# ------------------------------------------------------------ Fremdschlüssel
@pytest.mark.parametrize("tabelle", KINDTABELLEN)
def test_fahrzeug_muss_existieren(db, tabelle):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, tabelle, fahrzeug_id=_neue_id())


def test_loeschen_des_fahrzeugs_entfernt_abhaengige_zeilen(db):
    fz = einfuegen(db, "fahrzeug")
    anderes = einfuegen(db, "fahrzeug")
    regel = einfuegen(db, "regel", _fz=fz)
    for tabelle in KINDTABELLEN:
        einfuegen(db, tabelle, _fz=fz)
        einfuegen(db, tabelle, _fz=anderes)
    einfuegen(db, "kostenposten", _fz=fz, regel_id=regel, regel_faellig_am="2030-01-01")
    db.execute("DELETE FROM fahrzeug WHERE id = ?", (fz,))
    for tabelle in KINDTABELLEN:
        assert (
            db.execute(
                f"SELECT count(*) FROM {tabelle} WHERE fahrzeug_id = ?", (fz,)
            ).fetchone()[0]
            == 0
        )
        assert (
            db.execute(
                f"SELECT count(*) FROM {tabelle} WHERE fahrzeug_id = ?", (anderes,)
            ).fetchone()[0]
            == 1
        )


def test_benutzte_regel_nicht_loeschbar(db):
    fz = einfuegen(db, "fahrzeug")
    regel = einfuegen(db, "regel", _fz=fz)
    einfuegen(db, "kostenposten", _fz=fz, regel_id=regel, regel_faellig_am="2030-01-01")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM regel WHERE id = ?", (regel,))


def test_benutzte_staffel_nicht_loeschbar(db):
    staffel = einfuegen(db, "staffel")
    einfuegen(
        db,
        "besitz",
        art="leasing_miete",
        rate_cent=29_900,
        km_modell="staffel",
        staffel_id=staffel,
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM staffel WHERE id = ?", (staffel,))


def test_unbenutzte_staffel_und_regel_loeschbar(db):
    staffel = einfuegen(db, "staffel")
    regel = einfuegen(db, "regel")
    db.execute("DELETE FROM staffel WHERE id = ?", (staffel,))
    db.execute("DELETE FROM regel WHERE id = ?", (regel,))


# ------------------------------------------------------ Füllstand (AP7b, A1)
@pytest.mark.parametrize("wert", [1, 50, 100, None])
def test_fuellstand_gueltige_werte_bei_teilbetankung(db, wert):
    einfuegen(db, "tankung", voll=0, fuellstand_prozent=wert)


@pytest.mark.parametrize("wert", [0, -1, 101, "text", 50.5])
def test_fuellstand_ausserhalb_des_bereichs_abgelehnt(db, wert):
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "tankung", voll=0, fuellstand_prozent=wert)


def test_fuellstand_nur_bei_teilbetankung(db):
    einfuegen(db, "tankung", voll=1, fuellstand_prozent=None)
    with pytest.raises(sqlite3.IntegrityError):
        einfuegen(db, "tankung", voll=1, fuellstand_prozent=50)


def test_fuellstand_fehlt_standardmaessig(db):
    kennung = einfuegen(db, "tankung", voll=0)
    zeile = db.execute(
        "SELECT fuellstand_prozent FROM tankung WHERE id = ?", (kennung,)
    ).fetchone()
    assert zeile[0] is None


def test_schemadatei_stimmt_in_der_fuellstandsspalte_mit_der_dokumentation_ueberein():
    doku = (WURZEL / "docs" / "03-schema-v1.sql").read_text(encoding="utf-8")

    def zeilen(text: str) -> list[str]:
        return [
            " ".join(z.split())
            for z in text.splitlines()
            if "fuellstand_prozent" in z
        ]

    assert zeilen(doku)
    assert zeilen(SCHEMA.read_text(encoding="utf-8")) == zeilen(doku)
