"""Erzeugt `demodaten/demodaten.json` (nur erfundene Werte, deterministisch).

Aufruf im Projektordner: `python tests/demodaten_erzeugen.py`
"""

from __future__ import annotations

import base64
import json
import uuid
from datetime import date, datetime, timedelta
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
    # Erdgas wird in Kilogramm getankt: Menge und Tankinhalt in Gramm.
    {
        "kurz": "erdgas",
        "name": "Erdgaskombi",
        "hersteller": "Beispielwerke",
        "modell": "Kombi CNG",
        "kraftstoffart": "cng",
        "sorte": "Erdgas (CNG)",
        "kennzeichen": "XX-DE 606",
        "baujahr": 2022,
        "tank": 23000,
        "beginn": date(2025, 1, 8),
        "km": 48000,
        "preis": 1_760_000,
        "erste": date(2025, 1, 15),
        "abstand": 14,
        "strecke": 320,
        "verbrauch": 4.3,
        "cent": 129,
        "restwerte": (
            (date(2025, 6, 30), 1_640_000),
            (date(2025, 12, 31), 1_530_000),
            (date(2026, 10, 31), 1_390_000),
        ),
    },
)

# Fahrzeuge mit Stecker: Tage, Kilometer und Ladestand laufen in `_fahrten` mit.
STECKER = (
    {
        "kurz": "phev",
        "name": "Pendlerlimousine",
        "hersteller": "Beispielwerke",
        "modell": "Limousine Plug-in",
        "antrieb": "phev",
        "kraftstoffart": "diesel",
        "sorte": "Diesel",
        "kennzeichen": "XX-DE 303E",
        "baujahr": 2023,
        "tank": 43000,
        "akku": 12800,
        "quelle_strom": {"typ": "manuell"},
        "beginn": date(2026, 1, 10),
        "km": 21500,
        "preis": 3_290_000,
        "restwerte": (
            (date(2026, 6, 30), 3_080_000),
            (date(2026, 11, 30), 2_930_000),
        ),
        "abstand": 4,
        "strecke": 128,
        "strom_je_100": 9.4,
        "kraftstoff_je_100": 2.6,
        "voll_bis": 100,
    },
    {
        "kurz": "elektro",
        "name": "Stromer",
        "hersteller": "Mustermobile",
        "modell": "Elektro 66",
        "antrieb": "elektro",
        "kraftstoffart": "strom",
        "kennzeichen": "XX-DE 404E",
        "baujahr": 2025,
        "akku": 66000,
        "quelle_strom": {
            "typ": "integration",
            "domain": "demo_ladedaten",
            "fahrzeug_id": "demo-stromer",
        },
        "beginn": date(2025, 10, 1),
        "km": 12,
        "vertrag": {
            "art": "leasing_miete",
            "bezugsweg": "firmenangehoerige",
            "ende": "2028-09-30",
            "ende_geplant": 1,
            "rate_cent": 38900,
            "versicherung_inklusive": 0,
            "vereinbarte_laufleistung_km": 15000,
            "laufleistung_bezug": "jahr",
            "km_modell": "satz",
            "satz_mehr_eur_km": "0.09",
            "satz_minder_eur_km": "0.05",
            "bruttolistenpreis_cent": 5_240_000,
        },
        "abstand": 6,
        "strecke": 246,
        "strom_je_100": 16.8,
        "voll_bis": 80,
    },
)


# Verkauftes Fahrzeug, zeigt „inaktiv“ und den Verkaufspreis statt einer Schätzung.
VERKAUFT = {
    "kurz": "alt",
    "name": "Altwagen",
    "hersteller": "Mustermobile",
    "modell": "Mini 1.2",
    "kraftstoffart": "benzin",
    "sorte": "Super E10",
    "kennzeichen": "XX-DE 55",
    "baujahr": 2014,
    "tank": 40000,
    "beginn": date(2023, 3, 1),
    "km": 71000,
    "preis": 890_000,
    "vertrag": {"ende": "2024-12-14", "verkaufspreis_cent": 620_000},
    "restwerte": ((date(2024, 3, 1), 760_000),),
}


# Teilbetankungen mit Angaben zum Tankinhalt: Füllstand vorher und nachher, und
# „Angaben geschätzt“ ohne Füllstand.
SONDERFAELLE = {("kombi", 4): "beide", ("kompakt", 4): "geschaetzt"}
GRAUSTUFEN = {
    "kombi": 150,
    "kompakt": 110,
    "phev": 190,
    "elektro": 90,
    "alt": 130,
    "erdgas": 70,
}


def _kennung(name: str) -> str:
    return str(uuid.uuid5(RAUM, name))


def _segment(marke: int, inhalt: bytes) -> bytes:
    return bytes([0xFF, marke]) + (len(inhalt) + 2).to_bytes(2, "big") + inhalt


def _jpeg(breite: int, hoehe: int, grau: int) -> bytes:
    """Einfarbiges Graustufenbild als Baseline-JPEG ohne Zusatzangaben.

    Ohne Bibliothek erzeugt, damit die Bytes überall gleich sind: Jeder Block hat
    nur einen Gleichanteil, der erste die Helligkeit, alle weiteren die Differenz 0.
    """
    dc_wert = round((grau - 128) * 8 / 16)
    kategorie = abs(dc_wert).bit_length()
    bits = ""
    bloecke = (breite // 8) * (hoehe // 8)
    zusatz = (
        format(
            dc_wert if dc_wert >= 0 else (1 << kategorie) - 1 + dc_wert,
            f"0{kategorie}b",
        )
        if kategorie
        else ""
    )
    bits += format(kategorie, "04b") + zusatz + "0"
    bits += ("0000" + "0") * (bloecke - 1)
    bits += "1" * (-len(bits) % 8)
    roh = int(bits, 2).to_bytes(len(bits) // 8, "big")
    daten = roh.replace(b"\xff", b"\xff\x00")
    jfif = b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    dc_tabelle = bytes([0x00]) + bytes([0, 0, 0, 8] + [0] * 12) + bytes(range(8))
    ac_tabelle = bytes([0x10]) + bytes([1] + [0] * 15) + b"\x00"
    return (
        b"\xff\xd8"
        + _segment(0xE0, jfif)
        + _segment(0xDB, b"\x00" + bytes([16]) * 64)
        + _segment(
            0xC0,
            b"\x08"
            + hoehe.to_bytes(2, "big")
            + breite.to_bytes(2, "big")
            + b"\x01\x01\x11\x00",
        )
        + _segment(0xC4, dc_tabelle)
        + _segment(0xC4, ac_tabelle)
        + _segment(0xDA, b"\x01\x01\x00\x00\x3f\x00")
        + daten
        + b"\xff\xd9"
    )


def _bild(kurz: str) -> dict:
    grau = GRAUSTUFEN[kurz]
    return {
        "klein": base64.b64encode(_jpeg(160, 120, grau)).decode("ascii"),
        "gross": base64.b64encode(_jpeg(640, 480, grau)).decode("ascii"),
    }


def _stammdaten(t: dict, f: dict, fz: str) -> None:
    t["fahrzeug"].append(
        {
            "id": fz,
            "typ": "real",
            "name": f["name"],
            "hersteller": f["hersteller"],
            "modell": f["modell"],
            "antrieb": f.get("antrieb", "verbrenner"),
            "kraftstoffart": f["kraftstoffart"],
            "kennzeichen": f["kennzeichen"],
            "fin": None,
            "baujahr": f["baujahr"],
            "tankvolumen_ml": f.get("tank"),
            "kraftstoffsorte_standard": f.get("sorte"),
            "akku_netto_wh": f.get("akku"),
            "quelle_kraftstoff": {"typ": "manuell"} if "tank" in f else None,
            "quelle_strom": f.get("quelle_strom"),
            "pflichtfelder": {},
            "anzeige_bezug": "tankung",
            "min_strecke_extremwerte_km": 100,
            "mindest_km_verlauf": 2000,
            "notiz": "Erfundenes Demofahrzeug",
            "fahrzeugbild": _bild(f["kurz"]),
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
            "kaufpreis_cent": f.get("preis"),
        }
        | leer
        | f.get("vertrag", {})
    )
    for nummer, (tag, wert) in enumerate(f.get("restwerte", ())):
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
    tag, km, stand, nummer, rest = f["erste"], f["km"], [], 0, 0
    while tag <= date(2026, 11, 30):
        strecke = f["strecke"] + (nummer * 37) % 140 - 70
        km += strecke
        faktor = 1 + ((nummer * 13) % 9 - 4) / 100
        voll_menge = round(strecke * f["verbrauch"] * faktor * 10)
        menge = voll_menge + rest
        cent = f["cent"] + (nummer * 7) % 15 - 7
        sonderfall = SONDERFAELLE.get((f["kurz"], nummer))
        teil = nummer % 17 == 11 or sonderfall is not None
        # Was bei einer Teilbetankung fehlt, kommt bei der nächsten Tankung dazu.
        rest = round(menge * 0.15) if teil else 0
        menge -= rest
        fuellstand = round(100 * (1 - rest / f["tank"])) if teil else None
        vorher = None
        merker = []
        if sonderfall == "beide":
            vorher = max(fuellstand - round(100 * menge / f["tank"]), 0)
        elif sonderfall == "geschaetzt":
            fuellstand = None
            merker = ["tankinhalt_geschaetzt"]
        anzeige = None if teil else f"{voll_menge / strecke / 10 + 0.2:.1f}"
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
                "fuellstand_prozent": fuellstand,
                "fuellstand_vorher_prozent": vorher,
                "kraftstoffsorte": f["sorte"],
                "land": "DE",
                "anzeige_verbrauch": anzeige,
                "tags": ["Urlaub"] if tag.month == 8 else [],
                "merker": merker,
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
            "unterart": "Haftpflicht",
            "bezeichnung": "Kfz-Versicherung",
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
            "unterart": "Kfz-Steuer",
            "bezeichnung": "Kfz-Steuer",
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

    def mit_positionen(name, datum, kategorie, unterart, bezeichnung, paare, **mehr):
        # Ein dritter Wert ist Material/Teilenummer der Position.
        positionen = [
            {"bezeichnung": b, "betrag_cent": c} | ({"material": m[0]} if m else {})
            for b, c, *m in paare
        ]
        posten(
            name,
            datum,
            kategorie,
            unterart,
            bezeichnung,
            sum(p["betrag_cent"] for p in positionen),
            positionen=positionen,
            km=km_am(datum),
            durchgefuehrt_von="Musterwerkstatt",
            **mehr,
        )

    for jahr, betrag in ((2025, 48000), (2026, 51000)):
        posten(
            f"vers{jahr}",
            date(jahr, 1, 15),
            "versicherung",
            "Haftpflicht",
            "Kfz-Versicherung",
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
            "Kfz-Steuer",
            "Kfz-Steuer",
            13600,
            regel_id=steuer,
            regel_faellig_am=f"{jahr}-02-20",
            status=status,
            leistung_von=f"{jahr}-02-20",
            leistung_bis=f"{jahr + 1}-02-19",
        )

    inspektion = ("wartung", "Inspektion", "Jahresinspektion")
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
        "Reparatur",
        "Bremsen vorn",
        (
            ("Scheiben", 11800, "MW-4711"),
            ("Beläge", 5400, "MW-0815"),
            ("Montage", 9000),
        ),
        bemerkung="Beläge hinten noch etwa 60 %, bei der nächsten Inspektion prüfen.",
        tags=["Arbeit"],
    )
    mit_positionen(
        "hu",
        date(2025, 9, 23),
        "behoerde",
        "Hauptuntersuchung",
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
            "Reifen",
            "Räderwechsel",
            (("Montage", 3200), ("Einlagerung", 4800)),
        )
    if f["kraftstoffart"] == "diesel":
        for nummer, (datum, liter, betrag) in enumerate(
            (
                (date(2025, 5, 20), "10,40", 1135),
                (date(2025, 12, 14), "9,80", 1098),
                (date(2026, 7, 10), "10,90", 1243),
            )
        ):
            posten(
                f"adblue{nummer}",
                datum,
                "wartung",
                "AdBlue",
                "AdBlue",
                betrag,
                km=km_am(datum),
                material=f"{liter} L",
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
            "Wäsche",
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
        tags=["Urlaub"],
    )
    posten("dachbox", date(2026, 7, 1), "einnahme", None, "Verkauf Dachbox", -6000)
    posten(
        "vorbesitzer",
        date(2023, 5, 10),
        "wartung",
        "Inspektion",
        "Inspektion beim Vorbesitzer",
        21000,
        km=f["km"] - 9000,
        bemerkung="Laut Serviceheft",
    )


def _ladung(f: dict, fz: str, nummer: int, tag: date, km: int, vor: int) -> dict:
    """Eine Ladung; jede siebte unterwegs, beim Elektroauto mit Gleichstrom."""
    unterwegs = nummer % 7 == 5
    automatisch = f["quelle_strom"]["typ"] == "integration"
    schnell = unterwegs and automatisch
    nach = min(f["voll_bis"], 100) - (nummer * 3) % 4 * (not schnell)
    soc_wh = round((nach - vor) * f["akku"] / 100)
    verlust = 0.05 if schnell else 0.11 + (nummer % 5) / 100
    gemessen = round(soc_wh / (1 - verlust))
    cent = (59 if schnell else 49) if unterwegs else 27 + (nummer * 5) % 4
    stunden = gemessen / (110000 if schnell else 10500 if automatisch else 3500)
    beginn = datetime(tag.year, tag.month, tag.day, 18, nummer * 7 % 60)
    ende = beginn + timedelta(minutes=round(stunden * 60))
    return {
        "id": _kennung(f"{f['kurz']}-ladung{nummer}"),
        "fahrzeug_id": fz,
        "herkunft": "integration" if automatisch else "manuell",
        "quelle_domain": "demo_ladedaten" if automatisch else None,
        "session_id": f"demo-{nummer:04d}" if automatisch else None,
        "revision": 1 if automatisch else None,
        "start": f"{beginn.isoformat()}+01:00",
        "ende": f"{ende.isoformat()}+01:00",
        "km": km,
        "wh_gemessen": gemessen,
        "wh_abgerechnet": gemessen if unterwegs else None,
        "wh_soc": soc_wh if automatisch else None,
        "akku_netto_wh": f["akku"] if automatisch else None,
        "energie_quelle": "gemessen" if automatisch else None,
        "soc_vor": vor,
        "soc_nach": nach,
        "betrag_cent": round(gemessen * cent / 1000),
        "waehrung": "EUR",
        "kosten_status": "final",
        "ladeart": "dc" if schnell else "ac",
        "ort_typ": "extern" if unterwegs else "zuhause_wallbox",
        "ort_name": "Ladepark Musterstadt" if unterwegs else None,
        "leistung_w": 110000 if schnell else 10500 if automatisch else 3500,
        "tags": ["Urlaub"] if tag.month == 8 and unterwegs else [],
        "merker": [],
        "kommentar": None,
    }


def _fahrten(t: dict, f: dict, fz: str) -> list[tuple[date, int]]:
    """Ladungen und beim Plug-in-Hybrid Tankungen mit einem gemeinsamen Kilometerstand."""
    tag, km, stand = f["beginn"] + timedelta(days=2), f["km"], []
    ladestand, getankt_bei, nummer = f["voll_bis"], f["km"], 0
    while tag <= date(2026, 12, 10):
        winter = 1.12 if tag.month in (12, 1, 2) else 1
        strecke = f["strecke"] + nummer * 37 % 60 - 30
        km += strecke
        verbraucht = strecke * f["strom_je_100"] * winter * 1000 / f["akku"]
        vor = max(round(ladestand - verbraucht), 6)
        ladung = _ladung(f, fz, nummer, tag, km, vor)
        t["ladung"].append(ladung)
        ladestand = ladung["soc_nach"]
        # Von Hand erfasste Ladungen kommen auch ohne Ladestand vor.
        if ladung["herkunft"] == "manuell" and nummer % 5 == 2:
            ladung["soc_vor"] = ladung["soc_nach"] = None
        if "tank" in f and nummer % 9 == 8:
            gefahren = km + 14 - getankt_bei
            faktor = winter * (1 + (nummer * 5 % 7 - 3) / 12)
            menge = round(gefahren * f["kraftstoff_je_100"] * faktor * 10)
            t["tankung"].append(
                _tankung(f, fz, nummer, tag + timedelta(days=1), km + 14, menge)
                | {"anzeige_verbrauch": f"{menge / gefahren / 10 + 0.1:.1f}"}
            )
            getankt_bei = km = km + 14
        stand.append((tag, km))
        nummer += 1
        tag += timedelta(days=f["abstand"])
    return stand


def _tankung(f: dict, fz: str, nummer: int, tag: date, km: int, menge: int) -> dict:
    return {
        "id": _kennung(f"{f['kurz']}-tank{nummer}"),
        "fahrzeug_id": fz,
        "zeitpunkt": f"{tag.isoformat()}T08:{nummer % 50 + 5:02d}:00+01:00",
        "km": km,
        "menge_ml": menge,
        "betrag_cent": round(menge * (176 + nummer * 7 % 12) / 1000),
        "original_betrag_cent": None,
        "waehrung": "EUR",
        "kurs_eur": None,
        "voll": 1,
        "fuellstand_prozent": None,
        "fuellstand_vorher_prozent": None,
        "kraftstoffsorte": f["sorte"],
        "land": "DE",
        "anzeige_verbrauch": None,
        "tags": [],
        "merker": [],
        "kommentar": None,
    }


def _posten(f: dict, fz: str, name: str, datum: date, **mehr) -> dict:
    """Gebuchter Kostenposten mit leeren Vorgaben."""
    leer = dict.fromkeys(
        (
            "unterart positionen km leistung_von leistung_bis durchgefuehrt_von"
            " material bemerkung regel_id regel_faellig_am"
        ).split()
    )
    return (
        {
            "id": _kennung(f"{f['kurz']}-posten-{name}"),
            "fahrzeug_id": fz,
            "datum": datum.isoformat(),
        }
        | leer
        | {"tags": [], "status": "gebucht"}
        | mehr
    )


def _stecker_kosten(t: dict, f: dict, fz: str, stand: list) -> None:
    """Kosten der Fahrzeuge mit Stecker; beim Leasing eine Rate je Monat."""

    def neu(
        name: str, datum: date, kategorie: str, unterart, bezeichnung, cent, **mehr
    ):
        t["kostenposten"].append(
            _posten(f, fz, name, datum, kategorie=kategorie, unterart=unterart)
            | {"bezeichnung": bezeichnung, "betrag_cent": cent}
            | mehr
        )

    def km_am(datum: date) -> int:
        return [km for tag, km in stand if tag <= datum][-1]

    beginn = f["beginn"]
    jahr_spaeter = beginn.replace(year=beginn.year + 1) - timedelta(days=1)
    neu(
        "vers",
        beginn,
        "versicherung",
        "Vollkasko",
        "Kfz-Versicherung",
        72000 if f["antrieb"] == "phev" else 69000,
        leistung_von=beginn.isoformat(),
        leistung_bis=jahr_spaeter.isoformat(),
    )
    neu("zul", beginn, "behoerde", "Zulassung", "Zulassung und Kennzeichen", 6500)
    raeder = date(2026, 10, 24)
    neu(
        "raeder",
        raeder,
        "wartung",
        "Reifen",
        "Räderwechsel",
        8000,
        positionen=[
            {"bezeichnung": "Montage", "betrag_cent": 3200},
            {"bezeichnung": "Einlagerung", "betrag_cent": 4800},
        ],
        km=km_am(raeder),
        durchgefuehrt_von="Musterwerkstatt",
    )
    neu("waesche", date(2026, 5, 9), "pflege", "Wäsche", "Fahrzeugwäsche", 1500)
    if f["antrieb"] == "phev":
        neu("steuer", beginn, "behoerde", "Kfz-Steuer", "Kfz-Steuer", 3200)
        service = date(2026, 7, 14)
        neu(
            "insp",
            service,
            "wartung",
            "Inspektion",
            "Jahresinspektion",
            28900,
            km=km_am(service),
            durchgefuehrt_von="Musterwerkstatt",
        )
        adblue = date(2026, 8, 6)
        neu(
            "adblue",
            adblue,
            "wartung",
            "AdBlue",
            "AdBlue",
            1180,
            km=km_am(adblue),
            material="10,10 L",
        )
        return
    neu("thg", date(2026, 3, 20), "einnahme", "THG-Prämie", "THG-Prämie 2026", -11000)
    regel = _kennung(f["kurz"] + "-regel-rate")
    t["regel"].append(
        {
            "id": regel,
            "fahrzeug_id": fz,
            "kategorie": "leasing_miete",
            "unterart": "Rate",
            "bezeichnung": "Leasingrate",
            "betraege": [{"ab": "2025-10-01", "betrag_cent": 38900}],
            "intervall_monate": 1,
            "faelligkeitstag": 1,
            "start": "2025-10-01",
            "ende": "2026-12-01",
            "modus": "automatisch",
            "leistungszeitraum": 1,
            "erzeugt_bis": "2026-12-01",
        }
    )
    for nummer in range(15):
        monat = date(2025 + (9 + nummer) // 12, (9 + nummer) % 12 + 1, 1)
        letzter = (monat + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        neu(
            f"rate{nummer}",
            monat,
            "leasing_miete",
            "Rate",
            "Leasingrate",
            38900,
            leistung_von=monat.isoformat(),
            leistung_bis=letzter.isoformat(),
            regel_id=regel,
            regel_faellig_am=monat.isoformat(),
        )


def _verkauft(t: dict, f: dict, fz: str) -> None:
    """Belege eines beendeten Besitzes, dazu eine Erstattung nach dem Verkauf."""
    tag, km, stand = date(2023, 3, 4), f["km"], []
    for nummer in range(28):
        strecke = 560 + nummer * 37 % 120 - 60
        km += strecke
        menge = round(strecke * 58 * (1 + (nummer * 5 % 7 - 3) / 60))
        t["tankung"].append(_tankung(f, fz, nummer, tag, km, menge))
        stand.append((tag, km))
        tag += timedelta(days=23)

    def neu(name, datum, kategorie, unterart, bezeichnung, cent, **mehr):
        t["kostenposten"].append(
            _posten(f, fz, name, datum, kategorie=kategorie, unterart=unterart)
            | {"bezeichnung": bezeichnung, "betrag_cent": cent}
            | mehr
        )

    for jahr, cent in ((2023, 39000), (2024, 41000)):
        neu(
            f"vers{jahr}",
            date(jahr, 3, 1),
            "versicherung",
            "Haftpflicht",
            "Kfz-Versicherung",
            cent,
            leistung_von=f"{jahr}-03-01",
            leistung_bis=f"{jahr + 1}-02-28",
        )
        neu(
            f"steuer{jahr}",
            date(jahr, 3, 10),
            "behoerde",
            "Kfz-Steuer",
            "Kfz-Steuer",
            7400,
        )
    service = date(2024, 4, 16)
    neu(
        "insp",
        service,
        "wartung",
        "Inspektion",
        "Jahresinspektion",
        24800,
        km=[k for d, k in stand if d <= service][-1],
        durchgefuehrt_von="Musterwerkstatt",
    )
    neu(
        "erstattung",
        date(2025, 1, 8),
        "versicherung",
        "Haftpflicht",
        "Beitragserstattung nach Verkauf",
        -8600,
    )


def erzeugen() -> dict:
    tabellen: dict[str, list] = {name: [] for name in TABELLEN}
    for f in FAHRZEUGE:
        fz = _kennung(f["kurz"])
        _stammdaten(tabellen, f, fz)
        stand = _tankungen(tabellen, f, fz)
        _kostenposten(tabellen, f, fz, stand)
    for f in STECKER:
        fz = _kennung(f["kurz"])
        _stammdaten(tabellen, f, fz)
        _stecker_kosten(tabellen, f, fz, _fahrten(tabellen, f, fz))
    fz = _kennung(VERKAUFT["kurz"])
    _stammdaten(tabellen, VERKAUFT, fz)
    _verkauft(tabellen, VERKAUFT, fz)
    tabellen["einstellung"] = [
        {
            "schluessel": "auswahl_kraftstoffsorten",
            "wert": {
                "benzin": ["Super E10", "Super E5", "Super Plus"],
                "diesel": ["Diesel", "Premium-Diesel"],
            },
        },
        {"schluessel": "auswahl_tags", "wert": ["Urlaub", "Arbeit", "Anhänger"]},
        {
            "schluessel": "auswahl_unterarten",
            "wert": {
                "wartung": [
                    "Inspektion",
                    "Reparatur",
                    "Reifen",
                    "Verschleißteile",
                    "AdBlue",
                ],
                "behoerde": ["Kfz-Steuer", "Hauptuntersuchung", "Zulassung"],
                "versicherung": ["Haftpflicht", "Teilkasko", "Vollkasko"],
                "pflege": ["Wäsche"],
            },
        },
        {"schluessel": "papierkorb_tage", "wert": 30},
        {"schluessel": "protokoll_monate", "wert": 24},
    ]
    return {
        "format": "car_cost_pilot",
        "version": 1,
        "schema_version": 5,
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
