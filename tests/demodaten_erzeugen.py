"""Erzeugt `demodaten/demodaten.json` (nur erfundene Werte, deterministisch).

Aufruf im Projektordner: `python tests/demodaten_erzeugen.py`
"""

from __future__ import annotations

import json
import uuid
from datetime import date, timedelta
from pathlib import Path

ZIEL = Path(__file__).resolve().parents[1] / "demodaten" / "demodaten.json"
RAUM = uuid.UUID("6f9b2a10-0000-4000-8000-000000000000")
ERSTELLT = "2026-12-13T10:00:00Z"
TABELLEN = (
    "fahrzeug besitz regel restwert tankung kostenposten staffel ladung"
    " bordcomputer einstellung berechtigung"
).split()

FAHRZEUGE = (
    {
        "kurz": "kombi",
        "name": "Musterkombi",
        "hersteller": "Beispielwerke",
        "modell": "Kombi 1.5",
        "kraftstoffart": "benzin",
        "sorte": "Super E10",
        "kennzeichen": "XX-DE 101",
        "baujahr": 2021,
        "tank": 50000,
        "beginn": date(2024, 12, 15),
        "km": 35000,
        "preis": 2_150_000,
        "erste": date(2025, 1, 4),
        "abstand": 15,
        "strecke": 610,
        "verbrauch": 6.6,
        "cent": 172,
        "restwerte": (
            (date(2025, 6, 30), 1_990_000),
            (date(2025, 12, 31), 1_860_000),
            (date(2026, 10, 31), 1_670_000),
        ),
    },
    {
        "kurz": "kompakt",
        "name": "Stadtflitzer",
        "hersteller": "Mustermobile",
        "modell": "Kompakt D",
        "kraftstoffart": "diesel",
        "sorte": "Diesel",
        "kennzeichen": "XX-DE 202",
        "baujahr": 2019,
        "tank": 45000,
        "beginn": date(2025, 1, 5),
        "km": 62000,
        "preis": 1_380_000,
        "erste": date(2025, 1, 12),
        "abstand": 16,
        "strecke": 540,
        "verbrauch": 5.1,
        "cent": 164,
        "restwerte": (
            (date(2025, 6, 30), 1_260_000),
            (date(2025, 12, 31), 1_170_000),
            (date(2026, 10, 31), 1_040_000),
        ),
    },
)


def _kennung(name: str) -> str:
    return str(uuid.uuid5(RAUM, name))


def _stammdaten(t: dict, f: dict, fz: str) -> None:
    t["fahrzeug"].append(
        {
            "id": fz,
            "typ": "real",
            "name": f["name"],
            "hersteller": f["hersteller"],
            "modell": f["modell"],
            "antrieb": "verbrenner",
            "kraftstoffart": f["kraftstoffart"],
            "kennzeichen": f["kennzeichen"],
            "fin": None,
            "baujahr": f["baujahr"],
            "tankvolumen_ml": f["tank"],
            "kraftstoffsorte_standard": f["sorte"],
            "akku_netto_wh": None,
            "quelle_kraftstoff": {"typ": "manuell"},
            "quelle_strom": None,
            "pflichtfelder": {},
            "anzeige_bezug": "tankung",
            "min_strecke_extremwerte_km": 100,
            "mindest_km_verlauf": 2000,
            "notiz": "Erfundenes Demofahrzeug",
        }
    )
    leer = dict.fromkeys(
        (
            "ende verkaufspreis_cent rate_cent sonderzahlung_cent"
            " versicherung_inklusive vereinbarte_laufleistung_km"
            " laufleistung_bezug km_modell staffel_id satz_mehr_eur_km"
            " satz_minder_eur_km bruttolistenpreis_cent zinssatz"
        ).split()
    )
    t["besitz"].append(
        {
            "id": _kennung(f["kurz"] + "-besitz"),
            "fahrzeug_id": fz,
            "art": "kauf",
            "bezugsweg": "freier_markt",
            "finanzierung": "netto",
            "beginn": f["beginn"].isoformat(),
            "anmeldedatum": f["beginn"].isoformat(),
            "km_beginn": f["km"],
            "ende_geplant": 0,
            "kaufpreis_cent": f["preis"],
        }
        | leer
    )
    for nummer, (tag, wert) in enumerate(f["restwerte"]):
        t["restwert"].append(
            {
                "id": _kennung(f"{f['kurz']}-rest{nummer}"),
                "fahrzeug_id": fz,
                "datum": tag.isoformat(),
                "wert_cent": wert,
                "quelle_art": "schaetzung",
                "km": None,
            }
        )


def _tankungen(t: dict, f: dict, fz: str) -> list[tuple[date, int]]:
    """Regelmäßige Tankungen über knapp zwei Jahre; liefert die Kilometerstände."""
    tag, km, stand, nummer = f["erste"], f["km"], [], 0
    while tag <= date(2026, 11, 30):
        strecke = f["strecke"] + (nummer * 37) % 140 - 70
        km += strecke
        faktor = 1 + ((nummer * 13) % 9 - 4) / 100
        menge = round(strecke * f["verbrauch"] * faktor * 10)
        cent = f["cent"] + (nummer * 7) % 15 - 7
        teil = nummer % 17 == 11
        if teil:
            menge = round(menge * 0.6)
        anzeige = None if teil else f"{menge / strecke / 10 + 0.2:.1f}"
        t["tankung"].append(
            {
                "id": _kennung(f"{f['kurz']}-tank{nummer}"),
                "fahrzeug_id": fz,
                "zeitpunkt": f"{tag.isoformat()}T17:{nummer % 50 + 5:02d}:00+01:00",
                "km": km,
                "menge_ml": menge,
                "betrag_cent": round(menge * cent / 1000),
                "original_betrag_cent": None,
                "waehrung": "EUR",
                "kurs_eur": None,
                "voll": 0 if teil else 1,
                "kraftstoffsorte": f["sorte"],
                "land": "DE",
                "anzeige_verbrauch": anzeige,
                "tags": ["urlaub"] if tag.month == 8 else [],
                "merker": [],
                "kommentar": None,
            }
        )
        stand.append((tag, km))
        nummer += 1
        tag += timedelta(days=f["abstand"])
    return stand


def _regeln(t: dict, f: dict, fz: str) -> tuple[str, str]:
    """Beide Regeln sind abgelaufen und bis zum letzten Termin gebucht.

    So bucht die tägliche Aufgabe nach dem Einspielen nichts nach, und ein zweites
    Einspielen findet alle Zeilen unverändert vor.
    """
    versicherung = _kennung(f["kurz"] + "-regel-vers")
    steuer = _kennung(f["kurz"] + "-regel-steuer")
    t["regel"].append(
        {
            "id": versicherung,
            "fahrzeug_id": fz,
            "kategorie": "versicherung",
            "unterart": "haftpflicht",
            "bezeichnung": "Kfz-Versicherung Beispiel",
            "betraege": [
                {"ab": "2025-01-01", "betrag_cent": 48000},
                {"ab": "2026-01-01", "betrag_cent": 51000},
            ],
            "intervall_monate": 12,
            "faelligkeitstag": 15,
            "start": "2025-01-15",
            "ende": "2026-11-30",
            "modus": "automatisch",
            "leistungszeitraum": 1,
            "erzeugt_bis": "2026-01-15",
        }
    )
    t["regel"].append(
        {
            "id": steuer,
            "fahrzeug_id": fz,
            "kategorie": "behoerde",
            "unterart": "kfz_steuer",
            "bezeichnung": "Kfz-Steuer Beispiel",
            "betraege": [{"ab": "2025-01-01", "betrag_cent": 13600}],
            "intervall_monate": 12,
            "faelligkeitstag": 20,
            "start": "2025-02-20",
            "ende": "2026-11-30",
            "modus": "bestaetigung",
            "leistungszeitraum": 1,
            "erzeugt_bis": "2026-02-20",
        }
    )
    return versicherung, steuer


def _kostenposten(t: dict, f: dict, fz: str, stand: list) -> None:
    versicherung, steuer = _regeln(t, f, fz)

    def km_am(datum: date) -> int:
        frueher = [km for tag, km in stand if tag <= datum]
        return frueher[-1] + 5 if frueher else f["km"] + 1

    def posten(name, datum, kategorie, unterart, bezeichnung, betrag, **mehr):
        t["kostenposten"].append(
            {
                "id": _kennung(f"{f['kurz']}-posten-{name}"),
                "fahrzeug_id": fz,
                "datum": datum.isoformat(),
                "kategorie": kategorie,
                "unterart": unterart,
                "bezeichnung": bezeichnung,
                "betrag_cent": betrag,
                "positionen": None,
                "km": None,
                "leistung_von": None,
                "leistung_bis": None,
                "durchgefuehrt_von": None,
                "material": None,
                "bemerkung": None,
                "tags": [],
                "regel_id": None,
                "regel_faellig_am": None,
                "status": "gebucht",
            }
            | mehr
        )

    def mit_positionen(name, datum, kategorie, unterart, bezeichnung, paare):
        positionen = [{"bezeichnung": b, "betrag_cent": c} for b, c in paare]
        posten(
            name,
            datum,
            kategorie,
            unterart,
            bezeichnung,
            sum(c for _, c in paare),
            positionen=positionen,
            km=km_am(datum),
            durchgefuehrt_von="Werkstatt Beispiel",
        )

    for jahr, betrag in ((2025, 48000), (2026, 51000)):
        posten(
            f"vers{jahr}",
            date(jahr, 1, 15),
            "versicherung",
            "haftpflicht",
            "Kfz-Versicherung Beispiel",
            betrag,
            regel_id=versicherung,
            regel_faellig_am=f"{jahr}-01-15",
            leistung_von=f"{jahr}-01-15",
            leistung_bis=f"{jahr + 1}-01-14",
        )
    for jahr, status in ((2025, "gebucht"), (2026, "offen")):
        posten(
            f"steuer{jahr}",
            date(jahr, 2, 20),
            "behoerde",
            "kfz_steuer",
            "Kfz-Steuer Beispiel",
            13600,
            regel_id=steuer,
            regel_faellig_am=f"{jahr}-02-20",
            status=status,
            leistung_von=f"{jahr}-02-20",
            leistung_bis=f"{jahr + 1}-02-19",
        )

    inspektion = ("wartung", "inspektion", "Jahresinspektion")
    mit_positionen(
        "insp1",
        date(2025, 3, 11),
        *inspektion,
        (("Arbeitszeit", 14500), ("Motoröl", 6200), ("Filter", 3800)),
    )
    mit_positionen(
        "insp2",
        date(2026, 3, 17),
        *inspektion,
        (("Arbeitszeit", 15200), ("Motoröl", 6500), ("Bremsflüssigkeit", 4100)),
    )
    mit_positionen(
        "brems",
        date(2026, 6, 9),
        "wartung",
        "reparatur",
        "Bremsen vorn",
        (("Scheiben", 11800), ("Beläge", 5400), ("Montage", 9000)),
    )
    mit_positionen(
        "hu",
        date(2025, 9, 23),
        "behoerde",
        "hauptuntersuchung",
        "Hauptuntersuchung",
        (("Prüfgebühr", 9800), ("Abgasprüfung", 4200)),
    )
    for name, datum in (
        ("rad1", date(2025, 4, 8)),
        ("rad2", date(2025, 10, 21)),
        ("rad3", date(2026, 4, 14)),
        ("rad4", date(2026, 10, 20)),
    ):
        mit_positionen(
            name,
            datum,
            "wartung",
            "reifen",
            "Räderwechsel",
            (("Montage", 3200), ("Einlagerung", 4800)),
        )
    waschtage = (
        date(2025, 2, 8),
        date(2025, 7, 19),
        date(2025, 11, 15),
        date(2026, 5, 2),
        date(2026, 9, 5),
    )
    for nummer, datum in enumerate(waschtage):
        posten(
            f"waesche{nummer}",
            datum,
            "pflege",
            "wäsche",
            "Fahrzeugwäsche",
            1200 + nummer * 100,
        )
    posten(
        "park",
        date(2025, 8, 3),
        "sonstiges",
        None,
        "Parkgebühr Urlaub",
        4200,
        tags=["urlaub"],
    )
    posten("dachbox", date(2026, 7, 1), "einnahme", None, "Verkauf Dachbox", -6000)
    posten(
        "vorbesitzer",
        date(2023, 5, 10),
        "wartung",
        "inspektion",
        "Inspektion beim Vorbesitzer",
        21000,
        km=f["km"] - 9000,
        bemerkung="Laut Serviceheft",
    )


def erzeugen() -> dict:
    tabellen: dict[str, list] = {name: [] for name in TABELLEN}
    for f in FAHRZEUGE:
        fz = _kennung(f["kurz"])
        _stammdaten(tabellen, f, fz)
        stand = _tankungen(tabellen, f, fz)
        _kostenposten(tabellen, f, fz, stand)
    tabellen["einstellung"] = [
        {
            "schluessel": "auswahl_kraftstoffsorten",
            "wert": ["Super E10", "Super E5", "Diesel"],
        },
        {"schluessel": "auswahl_tags", "wert": ["urlaub", "arbeit", "anhänger"]},
        {
            "schluessel": "auswahl_unterarten",
            "wert": {
                "wartung": ["inspektion", "reparatur", "reifen"],
                "behoerde": ["kfz_steuer", "hauptuntersuchung"],
                "versicherung": ["haftpflicht", "teilkasko"],
                "pflege": ["wäsche"],
            },
        },
        {"schluessel": "papierkorb_tage", "wert": 30},
        {"schluessel": "protokoll_monate", "wert": 24},
    ]
    return {
        "format": "car_cost_pilot",
        "version": 1,
        "schema_version": 1,
        "erstellt": ERSTELLT,
        "synthetisch": True,
        "tabellen": tabellen,
    }


def als_text(inhalt: dict) -> str:
    """Eine Zeile je Datensatz, damit Änderungen lesbar bleiben."""
    bloecke = []
    for name, zeilen in inhalt["tabellen"].items():
        if not zeilen:
            bloecke.append(f'  "{name}": []')
            continue
        inneres = ",\n".join(
            "   " + json.dumps(zeile, ensure_ascii=False) for zeile in zeilen
        )
        bloecke.append(f'  "{name}": [\n{inneres}\n  ]')
    kopf = {k: v for k, v in inhalt.items() if k != "tabellen"}
    anfang = json.dumps(kopf, ensure_ascii=False)[:-1]
    text = anfang + ',\n "tabellen": {\n' + ",\n".join(bloecke) + "\n }\n}\n"
    assert json.loads(text) == inhalt
    return text


def schreiben(ziel: Path) -> None:
    ziel.parent.mkdir(exist_ok=True)
    ziel.write_text(als_text(erzeugen()), encoding="utf-8", newline="\n")


if __name__ == "__main__":  # pragma: no cover - Aufruf von der Kommandozeile
    schreiben(ZIEL)
    for name, zeilen in erzeugen()["tabellen"].items():
        print(name, len(zeilen))
