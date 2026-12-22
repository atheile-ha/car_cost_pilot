"""Anlegen, Ändern, Lesen und Auflisten; Einstellungen und Berechtigungen.

Die Funktionen sind intern. Tabellen- und Spaltennamen stammen ausschließlich aus
den festen Listen dieses Moduls; Werte werden immer als Parameter übergeben.
"""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from . import protokoll, pruefungen
from .fehler import NICHT_VORHANDEN, NichtGefunden, UngueltigeDaten, regelverstoss

QUELLEN = ("manuell", "import", "sync", "regel")
META = (
    "erstellt_am",
    "erstellt_von",
    "geaendert_am",
    "geaendert_von",
    "quelle",
    "geloescht_am",
)
JSON_SPALTEN = frozenset(
    {
        "quelle_kraftstoff",
        "quelle_strom",
        "pflichtfelder",
        "stufen",
        "betraege",
        "tags",
        "merker",
        "positionen",
    }
)
# Schlüssel mit fester Prüfung: kleinster und größter zulässiger Wert
EINSTELLUNG_GRENZEN = {"papierkorb_tage": (1, 3650), "protokoll_monate": (1, 120)}
# Standardwerte für neue Tankungen: Land (ISO 3166) und Währung (ISO 4217)
EINSTELLUNG_MUSTER = {"standard_land": "[A-Z]{2}", "standard_waehrung": "[A-Z]{3}"}
# Einstellungen, die ein Import setzen darf (Datenmodell §3); alles andere,
# auch Sync-Stand und Sperre, setzt nur die Integration selbst.
EINSTELLUNG_SCHLUESSEL = frozenset(
    {
        *EINSTELLUNG_GRENZEN,
        *EINSTELLUNG_MUSTER,
        "auswahl_tags",
        "auswahl_unterarten",
        "auswahl_kraftstoffsorten",
        "auswahl_kategorien",
    }
)
SPERRE_MIGRATION = "migration_angehalten"


@dataclass(frozen=True)
class Tabelle:
    """Änderbare Spalten und Sortierung einer Tabelle."""

    spalten: tuple[str, ...]
    reihenfolge: str


def _tabelle(reihenfolge: str, spalten: str) -> Tabelle:
    return Tabelle(tuple(spalten.split()), f"{reihenfolge}, id")


TABELLEN = {
    "fahrzeug": _tabelle(
        "name",
        "typ name hersteller modell antrieb kraftstoffart kennzeichen fin baujahr"
        " tankvolumen_ml kraftstoffsorte_standard akku_netto_wh quelle_kraftstoff"
        " quelle_strom pflichtfelder anzeige_bezug"
        " min_strecke_extremwerte_km mindest_km_verlauf notiz",
    ),
    "staffel": _tabelle("name", "name gueltig_ab basis_tage stufen"),
    "besitz": _tabelle(
        "beginn",
        "fahrzeug_id art bezugsweg finanzierung beginn anmeldedatum km_beginn ende"
        " ende_geplant kaufpreis_cent verkaufspreis_cent rate_cent"
        " sonderzahlung_cent versicherung_inklusive vereinbarte_laufleistung_km"
        " laufleistung_bezug km_modell staffel_id satz_mehr_eur_km satz_minder_eur_km"
        " bruttolistenpreis_cent zinssatz",
    ),
    "regel": _tabelle(
        "start",
        "fahrzeug_id kategorie unterart bezeichnung betraege intervall_monate"
        " faelligkeitstag start ende modus leistungszeitraum erzeugt_bis",
    ),
    "tankung": _tabelle(
        "julianday(zeitpunkt), km",
        "fahrzeug_id zeitpunkt km menge_ml betrag_cent original_betrag_cent waehrung"
        " kurs_eur voll fuellstand_prozent fuellstand_vorher_prozent kraftstoffsorte land anzeige_verbrauch"
        " tags merker kommentar",
    ),
    "ladung": _tabelle(
        "julianday(start), km",
        "fahrzeug_id herkunft quelle_domain session_id revision start ende km"
        " wh_gemessen wh_abgerechnet wh_soc akku_netto_wh energie_quelle soc_vor"
        " soc_nach betrag_cent waehrung kosten_status ladeart ort_typ ort_name"
        " leistung_w tags merker kommentar original_betrag_cent kurs_eur land"
        " anzeige_verbrauch",
    ),
    "kostenposten": _tabelle(
        "datum",
        "fahrzeug_id datum kategorie unterart bezeichnung betrag_cent positionen km"
        " leistung_von leistung_bis durchgefuehrt_von material bemerkung tags"
        " regel_id regel_faellig_am status",
    ),
    "restwert": _tabelle("datum", "fahrzeug_id datum wert_cent quelle_art km"),
    "bordcomputer": _tabelle(
        "datum",
        "fahrzeug_id art datum km verbrauch einheit km_elektrisch reset drive_score",
    ),
}


@dataclass(frozen=True)
class Kontext:
    """Wer ändert wann und aus welcher Quelle."""

    benutzer: str | None
    zeitpunkt: datetime
    quelle: str = "manuell"

    def __post_init__(self) -> None:
        if self.zeitpunkt.tzinfo is None:
            raise UngueltigeDaten("Der Zeitpunkt braucht eine Zeitzone.")
        if self.quelle not in QUELLEN:
            raise UngueltigeDaten("Unbekannte Quelle.")


def aktion_fuer(kontext: Kontext, grund: str) -> str:
    """Import und Sync werden im Protokoll als solche geführt."""
    return kontext.quelle if kontext.quelle in ("import", "sync") else grund


def tabelle_pruefen(tabelle: str, spalten: Iterable[str] = ()) -> Tabelle:
    """Tabelle und Spalten gegen die festen Listen prüfen."""
    beschreibung = TABELLEN.get(tabelle)
    if beschreibung is None:
        raise UngueltigeDaten("Unbekannte Tabelle.")
    if not set(spalten) <= set(beschreibung.spalten):
        raise UngueltigeDaten("Unbekannte oder nicht änderbare Spalte.")
    return beschreibung


def _spaltenliste(beschreibung: Tabelle) -> tuple[str, ...]:
    return ("id", *beschreibung.spalten, *META)


def _als_datensatz(spalten: tuple[str, ...], zeile: tuple) -> dict:
    datensatz = dict(zip(spalten, zeile, strict=True))
    for spalte in JSON_SPALTEN & datensatz.keys():
        if datensatz[spalte] is not None:
            datensatz[spalte] = json.loads(datensatz[spalte])
    return datensatz


def _als_json(wert: Any, spalte: str) -> str:
    try:
        return json.dumps(wert, ensure_ascii=False)
    except (TypeError, ValueError, RecursionError) as err:
        raise pruefungen.ungueltig(spalte) from err


def _zum_speichern(spalte: str, wert: Any) -> Any:
    if spalte in JSON_SPALTEN and wert is not None:
        return _als_json(wert, spalte)
    return wert


def lesen(
    v: sqlite3.Connection,
    tabelle: str,
    id: str,
    mit_geloeschten: bool = False,
) -> dict:
    """Einen Datensatz lesen."""
    spalten = _spaltenliste(tabelle_pruefen(tabelle))
    bedingung = "" if mit_geloeschten else " AND geloescht_am IS NULL"
    with regelverstoss():
        zeile = v.execute(
            f"SELECT {', '.join(spalten)} FROM {tabelle} WHERE id = ?{bedingung}",
            (id,),
        ).fetchone()
    if zeile is None:
        raise NichtGefunden(NICHT_VORHANDEN)
    return _als_datensatz(spalten, zeile)


def auflisten(
    v: sqlite3.Connection,
    tabelle: str,
    fahrzeug_id: str | None = None,
    mit_geloeschten: bool = False,
) -> list[dict]:
    """Datensätze einer Tabelle in fester Reihenfolge."""
    beschreibung = tabelle_pruefen(tabelle)
    spalten = _spaltenliste(beschreibung)
    hat_fahrzeug = "fahrzeug_id" in beschreibung.spalten
    bedingungen = ["1"]
    parameter = []
    if fahrzeug_id is not None:
        if not hat_fahrzeug:
            raise UngueltigeDaten("Die Tabelle hat keinen Bezug zu einem Fahrzeug.")
        bedingungen.append("fahrzeug_id = ?")
        parameter.append(fahrzeug_id)
    if not mit_geloeschten:
        bedingungen.append("geloescht_am IS NULL")
        if hat_fahrzeug:
            bedingungen.append(
                "fahrzeug_id NOT IN"
                " (SELECT id FROM fahrzeug WHERE geloescht_am IS NOT NULL)"
            )
    with regelverstoss():
        zeilen = v.execute(
            f"SELECT {', '.join(spalten)} FROM {tabelle}"
            f" WHERE {' AND '.join(bedingungen)}"
            f" ORDER BY {beschreibung.reihenfolge}",
            parameter,
        ).fetchall()
    return [_als_datensatz(spalten, zeile) for zeile in zeilen]


def anlegen(
    v: sqlite3.Connection,
    tabelle: str,
    werte: Mapping[str, Any],
    kontext: Kontext,
) -> str:
    """Datensatz anlegen und seine ID liefern."""
    tabelle_pruefen(tabelle, set(werte) - {"id"})
    werte = dict(werte)
    eintrag_id = werte.pop("id", None)
    if eintrag_id is None:
        eintrag_id = str(uuid.uuid4())
    elif not isinstance(eintrag_id, str) or not re.fullmatch(
        r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", eintrag_id
    ):
        raise UngueltigeDaten("Ungültiger Wert in Spalte id.")

    with regelverstoss():
        pruefungen.pruefen(v, tabelle, werte, werte, eintrag_id)
        zeile = {spalte: _zum_speichern(spalte, w) for spalte, w in werte.items()}
        zeile |= {
            "id": eintrag_id,
            "erstellt_am": protokoll.utc_text(kontext.zeitpunkt),
            "erstellt_von": kontext.benutzer,
            "quelle": kontext.quelle,
        }
        v.execute(
            f"INSERT INTO {tabelle} ({', '.join(zeile)})"
            f" VALUES ({', '.join('?' * len(zeile))})",
            tuple(zeile.values()),
        )
    protokoll.eintragen(
        v,
        aktion_fuer(kontext, "anlegen"),
        tabelle,
        eintrag_id,
        None,
        lesen(v, tabelle, eintrag_id),
        kontext,
    )
    return eintrag_id


def schreiben(
    v: sqlite3.Connection,
    tabelle: str,
    id: str,
    zeile: Mapping[str, Any],
    kontext: Kontext,
) -> None:
    """Geprüfte Spalten eines vorhandenen Datensatzes mit Änderungsvermerk setzen.

    Rein intern, für `aendern` und den Papierkorb: ohne Regelprüfung und ohne
    Protokoll. Nie mit Eingaben von außen aufrufen.
    """
    tabelle_pruefen(tabelle, set(zeile) - {"geloescht_am"})
    zeile = {
        **zeile,
        "geaendert_am": protokoll.utc_text(kontext.zeitpunkt),
        "geaendert_von": kontext.benutzer,
    }
    with regelverstoss():
        v.execute(
            f"UPDATE {tabelle} SET {', '.join(f'{spalte} = ?' for spalte in zeile)}"
            " WHERE id = ?",
            (*zeile.values(), id),
        )


def aendern(
    v: sqlite3.Connection,
    tabelle: str,
    id: str,
    werte: Mapping[str, Any],
    kontext: Kontext,
) -> None:
    """Nur die übergebenen Spalten ändern."""
    tabelle_pruefen(tabelle, werte)
    vorher = lesen(v, tabelle, id)
    geaendert = {name: w for name, w in werte.items() if vorher[name] != w}
    with regelverstoss():
        pruefungen.pruefen(v, tabelle, {**vorher, **werte}, werte, id, geaendert)
        zeile = {spalte: _zum_speichern(spalte, w) for spalte, w in werte.items()}
    schreiben(v, tabelle, id, zeile, kontext)
    protokoll.eintragen(
        v,
        aktion_fuer(kontext, "aendern"),
        tabelle,
        id,
        vorher,
        lesen(v, tabelle, id),
        kontext,
    )


# ------------------------------------------------------------------ Einstellungen
def _einstellung(v: sqlite3.Connection, schluessel: str) -> dict | None:
    spalten = ("schluessel", "wert", "geaendert_am", "geaendert_von")
    zeile = v.execute(
        f"SELECT {', '.join(spalten)} FROM einstellung WHERE schluessel = ?",
        (schluessel,),
    ).fetchone()
    if zeile is None:
        return None
    datensatz = dict(zip(spalten, zeile, strict=True))
    datensatz["wert"] = json.loads(datensatz["wert"])
    return datensatz


def einstellung_lesen(
    v: sqlite3.Connection, schluessel: str, standard: Any = None
) -> Any:
    """Wert einer Einstellung oder `standard`."""
    datensatz = _einstellung(v, schluessel)
    return standard if datensatz is None else datensatz["wert"]


def einstellung_setzen(
    v: sqlite3.Connection, schluessel: str, wert: Any, kontext: Kontext
) -> None:
    """Einstellung anlegen oder ändern."""
    if schluessel == SPERRE_MIGRATION:
        raise UngueltigeDaten("Diese Einstellung setzt nur die Migration.")
    grenzen = EINSTELLUNG_GRENZEN.get(schluessel)
    if grenzen is not None and (
        type(wert) is not int or not grenzen[0] <= wert <= grenzen[1]
    ):
        raise UngueltigeDaten(
            "Der Wert der Einstellung liegt außerhalb der Grenzen.", schluessel
        )
    muster = EINSTELLUNG_MUSTER.get(schluessel)
    if muster is not None and not (
        isinstance(wert, str) and re.fullmatch(muster, wert)
    ):
        raise UngueltigeDaten("Der Wert der Einstellung ist ungültig.", schluessel)
    pruefungen.auswahlliste(schluessel, wert)
    vorher = _einstellung(v, schluessel)
    text = _als_json(wert, "wert")
    with regelverstoss():
        v.execute(
            "INSERT OR REPLACE INTO einstellung"
            " (schluessel, wert, geaendert_am, geaendert_von) VALUES (?, ?, ?, ?)",
            (
                schluessel,
                text,
                protokoll.utc_text(kontext.zeitpunkt),
                kontext.benutzer,
            ),
        )
    protokoll.eintragen(
        v,
        aktion_fuer(kontext, "anlegen" if vorher is None else "aendern"),
        "einstellung",
        schluessel,
        vorher,
        _einstellung(v, schluessel),
        kontext,
    )


# ------------------------------------------------------- Einstellungen je Benutzer
BENUTZER_EINSTELLUNGEN = {"darstellung": ("hell", "dunkel", "auto")}


def _benutzer_einstellung(
    v: sqlite3.Connection, benutzer_id: str, schluessel: str
) -> dict | None:
    zeile = v.execute(
        "SELECT wert FROM benutzer_einstellung WHERE benutzer_id = ? AND schluessel = ?",
        (benutzer_id, schluessel),
    ).fetchone()
    return None if zeile is None else {"wert": json.loads(zeile[0])}


def benutzer_einstellungen_lesen(v: sqlite3.Connection, benutzer_id: str) -> dict:
    """Eigene Einstellungen mit Standardwerten."""
    return {
        "darstellung": (_benutzer_einstellung(v, benutzer_id, "darstellung") or {}).get(
            "wert", "auto"
        )
    }


def benutzer_einstellung_setzen(
    v: sqlite3.Connection,
    benutzer_id: str,
    schluessel: str,
    wert: Any,
    kontext: Kontext,
) -> None:
    erlaubt = BENUTZER_EINSTELLUNGEN.get(schluessel)
    if erlaubt is None:
        raise UngueltigeDaten("Unbekannte Einstellung.", "schluessel")
    if not isinstance(wert, str) or wert not in erlaubt:
        raise UngueltigeDaten("Der Wert der Einstellung ist ungültig.", "wert")
    vorher = _benutzer_einstellung(v, benutzer_id, schluessel)
    with regelverstoss():
        v.execute(
            "INSERT OR REPLACE INTO benutzer_einstellung"
            " (benutzer_id, schluessel, wert, geaendert_am) VALUES (?, ?, ?, ?)",
            (
                benutzer_id,
                schluessel,
                _als_json(wert, "wert"),
                protokoll.utc_text(kontext.zeitpunkt),
            ),
        )
    protokoll.eintragen(
        v,
        aktion_fuer(kontext, "anlegen" if vorher is None else "aendern"),
        "benutzer_einstellung",
        f"{benutzer_id}:{schluessel}",
        vorher,
        _benutzer_einstellung(v, benutzer_id, schluessel),
        kontext,
    )


# ----------------------------------------------------------------- Berechtigungen
def berechtigung_lesen(v: sqlite3.Connection, benutzer_id: str) -> dict | None:
    """Rechte eines Benutzers; ohne Eintrag `None`."""
    spalten = (
        "benutzer_id",
        "erfassen",
        "finanzdetails",
        "geaendert_am",
        "geaendert_von",
    )
    zeile = v.execute(
        f"SELECT {', '.join(spalten)} FROM berechtigung WHERE benutzer_id = ?",
        (benutzer_id,),
    ).fetchone()
    if zeile is None:
        return None
    eintrag = dict(zip(spalten, zeile, strict=True))
    for recht in ("erfassen", "finanzdetails"):
        eintrag[recht] = bool(eintrag[recht])
    return eintrag


def berechtigungen_auflisten(v: sqlite3.Connection) -> list[dict]:
    """Alle Einträge, nach Benutzer-ID."""
    zeilen = v.execute(
        "SELECT benutzer_id FROM berechtigung ORDER BY benutzer_id"
    ).fetchall()
    return [berechtigung_lesen(v, zeile[0]) for zeile in zeilen]


def berechtigung_setzen(
    v: sqlite3.Connection,
    benutzer_id: str,
    erfassen: bool,
    finanzdetails: bool,
    kontext: Kontext,
) -> None:
    """Rechte eines Benutzers anlegen oder ändern."""
    pruefungen.benutzer_id(benutzer_id)
    if type(erfassen) is not bool or type(finanzdetails) is not bool:
        raise UngueltigeDaten("Rechte müssen Wahrheitswerte sein.")
    vorher = berechtigung_lesen(v, benutzer_id)
    with regelverstoss():
        v.execute(
            "INSERT OR REPLACE INTO berechtigung"
            " (benutzer_id, erfassen, finanzdetails, geaendert_am, geaendert_von)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                benutzer_id,
                erfassen,
                finanzdetails,
                protokoll.utc_text(kontext.zeitpunkt),
                kontext.benutzer,
            ),
        )
    protokoll.eintragen(
        v,
        aktion_fuer(kontext, "anlegen" if vorher is None else "aendern"),
        "berechtigung",
        benutzer_id,
        vorher,
        berechtigung_lesen(v, benutzer_id),
        kontext,
    )


def berechtigung_entfernen(
    v: sqlite3.Connection, benutzer_id: str, kontext: Kontext
) -> None:
    """Alle Rechte eines Benutzers entziehen."""
    vorher = berechtigung_lesen(v, benutzer_id)
    if vorher is None:
        raise NichtGefunden(NICHT_VORHANDEN)
    v.execute("DELETE FROM berechtigung WHERE benutzer_id = ?", (benutzer_id,))
    protokoll.eintragen(
        v, "loeschen", "berechtigung", benutzer_id, vorher, None, kontext
    )
