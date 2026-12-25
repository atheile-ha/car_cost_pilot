"""Komplettexport und -import im Format `car_cost_pilot`, Version 1.

Der Export enthält nur fachliche Spalten und nur, was sich wieder einspielen lässt:
keine Zeilen im Papierkorb, keine Verweise dorthin, kein Protokoll. Der Import führt
nach ID zusammen und überschreibt nie. Alle Funktionen laufen im Datenbank-Thread.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from . import bild, pruefungen, zugriff
from .fehler import NichtGefunden, UngueltigeDaten

FORMAT = "car_cost_pilot"
VERSION = 1
# Ab diesem Schema fehlen nur Spalten, die leer bleiben dürfen.
_AELTESTES_SCHEMA = 4
# Reihenfolge in der Datei
TABELLEN = (
    "fahrzeug",
    "besitz",
    "regel",
    "restwert",
    "tankung",
    "kostenposten",
    "staffel",
    "ladung",
    "bordcomputer",
    "einstellung",
    "berechtigung",
)
# Reihenfolge beim Einspielen: Verweisziele zuerst
_EINSPIELFOLGE = (
    "fahrzeug",
    "staffel",
    "besitz",
    "regel",
    "restwert",
    "tankung",
    "kostenposten",
    "ladung",
    "bordcomputer",
    "einstellung",
    "berechtigung",
)
MAX_ZEILEN = 200_000
MAX_MELDUNGEN = 100
_ID = re.compile(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")

NICHT_LESBAR = "Die Datei ist nicht lesbar."
_FALSCHE_ZEILE = "Die Zeile ist ungültig."
_UNBEKANNTE_SPALTE = "Unbekannte Spalte."
_UNGUELTIG = "Ungültige Angabe."
_KONFLIKT = "Der Datensatz ist mit anderen Werten oder im Papierkorb vorhanden."
_FEHLT = object()


# ------------------------------------------------------------------------- Export
def _verweis_vorhanden(v: sqlite3.Connection, regel_id: str) -> bool:
    """Ob die Regel selbst im Export steht."""
    return (
        v.execute(
            "SELECT 1 FROM regel WHERE id = ? AND geloescht_am IS NULL"
            " AND fahrzeug_id NOT IN"
            " (SELECT id FROM fahrzeug WHERE geloescht_am IS NOT NULL)",
            (regel_id,),
        ).fetchone()
        is not None
    )


def _exportzeile(
    v: sqlite3.Connection, tabelle: str, datensatz: Mapping[str, Any]
) -> dict:
    zeile = {"id": datensatz["id"]}
    for spalte in zugriff.TABELLEN[tabelle].spalten:
        zeile[spalte] = datensatz[spalte]
    if tabelle == "fahrzeug":
        foto = bild.fuer_export(v, datensatz["id"])
        if foto is not None:
            zeile["fahrzeugbild"] = foto
    regel_id = zeile.get("regel_id")
    if regel_id is not None and not _verweis_vorhanden(v, regel_id):
        zeile["regel_id"] = None
    return zeile


def _zeilen(v: sqlite3.Connection, tabelle: str) -> list[dict]:
    if tabelle == "einstellung":
        return [
            {"schluessel": schluessel, "wert": json.loads(wert)}
            for schluessel, wert in v.execute(
                "SELECT schluessel, wert FROM einstellung ORDER BY schluessel"
            )
            if schluessel in zugriff.EINSTELLUNG_SCHLUESSEL
        ]
    if tabelle == "berechtigung":
        return [
            {
                "benutzer_id": benutzer_id,
                "erfassen": bool(erfassen),
                "finanzdetails": bool(finanzdetails),
            }
            for benutzer_id, erfassen, finanzdetails in v.execute(
                "SELECT benutzer_id, erfassen, finanzdetails FROM berechtigung"
                " ORDER BY benutzer_id"
            )
        ]
    datensaetze = zugriff.auflisten(v, tabelle)
    if tabelle == "restwert":
        datensaetze = [
            d for d in datensaetze if pruefungen.hat_kauf(v, d["fahrzeug_id"])
        ]
    return [
        _exportzeile(v, tabelle, datensatz)
        for datensatz in sorted(datensaetze, key=lambda d: d["id"])
    ]


def _schema_version(v: sqlite3.Connection) -> int:
    return v.execute("PRAGMA user_version").fetchone()[0]


def exportieren(v: sqlite3.Connection, zeitpunkt: datetime) -> bytes:
    """Alle fachlichen Daten als UTF-8 ohne Einrückung."""
    inhalt = {
        "format": FORMAT,
        "version": VERSION,
        "schema_version": _schema_version(v),
        "erstellt": zeitpunkt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "synthetisch": False,
        "tabellen": {tabelle: _zeilen(v, tabelle) for tabelle in TABELLEN},
    }
    return json.dumps(inhalt, ensure_ascii=False, separators=(",", ":")).encode()


# ------------------------------------------------------------------------- Import
def _keine_zahl(wert: str) -> None:
    raise ValueError(wert)


def einlesen(rohdaten: bytes) -> dict:
    """Datei als Objekt lesen; jede andere Form ist `UngueltigeDaten`."""
    try:
        inhalt = json.loads(rohdaten.decode("utf-8"), parse_constant=_keine_zahl)
    except (ValueError, RecursionError) as err:
        raise UngueltigeDaten(NICHT_LESBAR) from err
    if not isinstance(inhalt, dict):
        raise UngueltigeDaten(NICHT_LESBAR)
    return inhalt


class _Bericht:
    """Zählwerte je Tabelle und die ersten Meldungen; Texte enthalten keine Werte."""

    def __init__(self, synthetisch: bool) -> None:
        self.synthetisch = synthetisch
        self.gueltig = True
        self.tabellen = {
            tabelle: {"neu": 0, "unveraendert": 0, "konflikt": 0, "fehler": 0}
            for tabelle in TABELLEN
        }
        self.meldungen: list[dict] = []

    def meldung(self, tabelle: str, text: str, **angaben: Any) -> None:
        self.gueltig = False
        if len(self.meldungen) < MAX_MELDUNGEN:
            eintrag = {"tabelle": tabelle, "text": text}
            eintrag |= {k: w for k, w in angaben.items() if w is not None}
            self.meldungen.append(eintrag)

    def als_dict(self) -> dict:
        return {
            "gueltig": self.gueltig,
            "synthetisch": self.synthetisch,
            "tabellen": self.tabellen,
            "meldungen": self.meldungen,
        }


def _foto(wert: Any) -> dict:
    """Foto einer Fahrzeugzeile: genau `klein` und `gross`, beide gültig."""
    if not isinstance(wert, dict) or wert.keys() != {"klein", "gross"}:
        raise UngueltigeDaten(_UNGUELTIG, "fahrzeugbild")
    try:
        bild.paar_pruefen(wert["klein"], wert["gross"])
    except UngueltigeDaten:
        raise UngueltigeDaten(_UNGUELTIG, "fahrzeugbild") from None
    return wert


def _datensatz(
    v: sqlite3.Connection,
    tabelle: str,
    zeile: Mapping[str, Any],
    kontext: zugriff.Kontext,
) -> str:
    """Eine Zeile einer Datensatztabelle; liefert den Zählwert."""
    spalten = {"id", *zugriff.TABELLEN[tabelle].spalten}
    foto = None
    if tabelle == "fahrzeug" and zeile.get("fahrzeugbild") is not None:
        foto = _foto(zeile["fahrzeugbild"])
    if tabelle == "fahrzeug":
        zeile = {k: w for k, w in zeile.items() if k != "fahrzeugbild"}
    if not zeile.keys() <= spalten:
        raise UngueltigeDaten(_UNBEKANNTE_SPALTE)
    eintrag_id = zeile.get("id")
    if not isinstance(eintrag_id, str) or not _ID.fullmatch(eintrag_id):
        raise pruefungen.ungueltig("id")
    try:
        vorhanden = zugriff.lesen(v, tabelle, eintrag_id, mit_geloeschten=True)
    except NichtGefunden:
        zugriff.anlegen(v, tabelle, zeile, kontext)
        if foto is not None:
            bild.speichern(v, eintrag_id, foto["klein"], foto["gross"], kontext)
        if (
            tabelle == "kostenposten"
            and zeile.get("status") == "offen"
            and zeile.get("regel_id") is not None
        ):
            # Offene Posten aus Regeln haben keinen Erfasser (Rechteprüfung).
            v.execute(
                "UPDATE kostenposten SET erstellt_von = NULL WHERE id = ?",
                (eintrag_id,),
            )
        return "neu"
    if vorhanden["geloescht_am"] is not None:
        return "konflikt"
    exportform = _exportzeile(v, tabelle, vorhanden)
    gleich = all(
        wert in (vorhanden[spalte], exportform[spalte])
        for spalte, wert in zeile.items()
    )
    if foto is not None and foto != exportform.get("fahrzeugbild"):
        gleich = False
    return "unveraendert" if gleich else "konflikt"


def _einstellung(
    v: sqlite3.Connection, zeile: Mapping[str, Any], kontext: zugriff.Kontext
) -> str:
    schluessel = zeile.get("schluessel")
    if zeile.keys() != {"schluessel", "wert"} or not (
        isinstance(schluessel, str) and schluessel
    ):
        raise UngueltigeDaten(_FALSCHE_ZEILE)
    if schluessel not in zugriff.EINSTELLUNG_SCHLUESSEL:
        raise UngueltigeDaten(_UNBEKANNTE_SPALTE)
    vorhanden = zugriff.einstellung_lesen(v, schluessel, _FEHLT)
    if vorhanden is _FEHLT:
        zugriff.einstellung_setzen(v, schluessel, zeile["wert"], kontext)
        return "neu"
    return "unveraendert" if vorhanden == zeile["wert"] else "konflikt"


def _berechtigung(
    v: sqlite3.Connection, zeile: Mapping[str, Any], kontext: zugriff.Kontext
) -> str:
    if zeile.keys() != {"benutzer_id", "erfassen", "finanzdetails"}:
        raise UngueltigeDaten(_FALSCHE_ZEILE)
    pruefungen.benutzer_id(zeile["benutzer_id"])
    vorhanden = zugriff.berechtigung_lesen(v, zeile["benutzer_id"])
    if vorhanden is None:
        zugriff.berechtigung_setzen(
            v,
            zeile["benutzer_id"],
            zeile["erfassen"],
            zeile["finanzdetails"],
            kontext,
        )
        return "neu"
    gleich = all(vorhanden[k] == zeile[k] for k in ("erfassen", "finanzdetails"))
    return "unveraendert" if gleich else "konflikt"


def _zeile_einspielen(
    v: sqlite3.Connection,
    tabelle: str,
    zeile: Any,
    kontext: zugriff.Kontext,
) -> str:
    if not isinstance(zeile, dict):
        raise UngueltigeDaten(_FALSCHE_ZEILE)
    if tabelle == "einstellung":
        return _einstellung(v, zeile, kontext)
    if tabelle == "berechtigung":
        return _berechtigung(v, zeile, kontext)
    return _datensatz(v, tabelle, zeile, kontext)


def _kennung(zeile: Any) -> str | None:
    """Nur eine wohlgeformte ID erscheint in einer Meldung."""
    wert = zeile.get("id") if isinstance(zeile, dict) else None
    return wert if isinstance(wert, str) and _ID.fullmatch(wert) else None


def _kopf_pruefen(
    v: sqlite3.Connection, inhalt: Mapping[str, Any], bericht: _Bericht
) -> dict | None:
    """Kopf und Aufbau; liefert die Tabellen oder `None`."""
    if inhalt.get("format") != FORMAT:
        bericht.meldung("tabellen", "Die Datei ist kein Export von Car Cost Pilot.")
    version = inhalt.get("version")
    if type(version) is not int or version != VERSION:
        bericht.meldung("tabellen", "Unbekannte Version des Formats.")
    schema = inhalt.get("schema_version")
    if type(schema) is not int or not (
        _AELTESTES_SCHEMA <= schema <= _schema_version(v)
    ):
        bericht.meldung("tabellen", "Die Schemaversion passt nicht zur Datenbank.")
    tabellen = inhalt.get("tabellen")
    if not isinstance(tabellen, dict) or not all(
        isinstance(zeilen, list) for zeilen in tabellen.values()
    ):
        bericht.meldung("tabellen", "Die Tabellen haben die falsche Form.")
        return None
    if not tabellen.keys() <= set(TABELLEN):
        bericht.meldung("tabellen", "Unbekannte Tabelle.")
    if sum(map(len, tabellen.values())) > MAX_ZEILEN:
        bericht.meldung("tabellen", f"Mehr als {MAX_ZEILEN} Zeilen.")
    return tabellen if bericht.gueltig else None


def _einspielen(
    v: sqlite3.Connection, inhalt: Mapping[str, Any], kontext: zugriff.Kontext
) -> dict:
    bericht = _Bericht(inhalt.get("synthetisch") is True)
    tabellen = _kopf_pruefen(v, inhalt, bericht)
    if tabellen is None:
        return bericht.als_dict()
    for tabelle in _EINSPIELFOLGE:
        for nummer, zeile in enumerate(tabellen.get(tabelle, ()), start=1):
            try:
                ergebnis = _zeile_einspielen(v, tabelle, zeile, kontext)
            except UngueltigeDaten as err:
                bericht.tabellen[tabelle]["fehler"] += 1
                # Feste Meldungen dieses Moduls sind genauer als die der Schicht.
                text = str(err)
                if text not in (_FALSCHE_ZEILE, _UNBEKANNTE_SPALTE):
                    text = _UNGUELTIG
                bericht.meldung(
                    tabelle,
                    text,
                    zeile=nummer,
                    id=_kennung(zeile),
                    spalte=err.spalte,
                )
                continue
            bericht.tabellen[tabelle][ergebnis] += 1
            if ergebnis == "konflikt":
                bericht.meldung(tabelle, _KONFLIKT, zeile=nummer, id=_kennung(zeile))
    return bericht.als_dict()


def vorschau(
    v: sqlite3.Connection, inhalt: Mapping[str, Any], kontext: zugriff.Kontext
) -> dict:
    """Probelauf; die Datenbank bleibt unverändert."""
    v.execute("SAVEPOINT vorschau")
    try:
        return _einspielen(v, inhalt, kontext)
    finally:
        v.execute("ROLLBACK TO vorschau")
        v.execute("RELEASE vorschau")


def ausfuehren(
    v: sqlite3.Connection, inhalt: Mapping[str, Any], kontext: zugriff.Kontext
) -> dict:
    """Einspielen und Zählwerte liefern.

    Bei jedem Fehler oder Konflikt `UngueltigeDaten`: Der Aufrufer verwirft dann die
    Transaktion.
    """
    bericht = _einspielen(v, inhalt, kontext)
    if not bericht["gueltig"]:
        raise UngueltigeDaten("Die Daten lassen sich nicht einspielen.")
    return bericht["tabellen"]
