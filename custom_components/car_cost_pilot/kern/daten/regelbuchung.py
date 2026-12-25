"""Kostenposten aus wiederkehrenden Regeln anlegen (R10).

Die Funktionen laufen über `Datenbank.ausfuehren`; jede Regel ist dabei ein eigener
Auftrag. `regel.erzeugt_bis` merkt sich den spätesten gebuchten Termin, damit
gelöschte Posten nicht erneut entstehen.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from ..rechnen.eingabe import regel_aus_zeile
from ..rechnen.feiertage import erster_werktag
from ..rechnen.wiederkehrend import faelligkeiten
from . import zugriff


def aktive_regeln(v: sqlite3.Connection) -> list[str]:
    """IDs der Regeln außerhalb des Papierkorbs, deren Fahrzeug nicht darin liegt."""
    return [regel["id"] for regel in zugriff.auflisten(v, "regel")]


def _vorhandene_termine(v: sqlite3.Connection, regel_id: str) -> set[str]:
    """Termine, zu denen es schon einen Posten gibt, auch im Papierkorb."""
    zeilen = v.execute(
        "SELECT regel_faellig_am FROM kostenposten WHERE regel_id = ?", (regel_id,)
    ).fetchall()
    return {zeile[0] for zeile in zeilen}


def _als_text(tag: date | None) -> str | None:
    return None if tag is None else tag.isoformat()


def _buchungstag(regel: dict, termin: date) -> date:
    """Fälligkeitstag 1 meint den ersten Werktag; andere Tage sind Kalendertage."""
    return erster_werktag(termin) if regel["faelligkeitstag"] == 1 else termin


def regel_buchen(
    v: sqlite3.Connection, regel_id: str, heute: date, kontext: zugriff.Kontext
) -> int:
    """Fehlende Posten einer Regel bis `heute` anlegen und ihre Anzahl liefern."""
    regel = zugriff.lesen(v, "regel", regel_id)
    # Löst `NichtGefunden` aus, wenn das Fahrzeug inzwischen im Papierkorb liegt.
    zugriff.lesen(v, "fahrzeug", regel["fahrzeug_id"])
    termine = faelligkeiten(regel_aus_zeile(regel), heute)
    bisher = regel["erzeugt_bis"]
    if bisher is not None:
        termine = [t for t in termine if t.datum > date.fromisoformat(bisher)]
    termine = [t for t in termine if _buchungstag(regel, t.datum) <= heute]
    if not termine:
        return 0

    vorhanden = _vorhandene_termine(v, regel_id)
    anzahl = 0
    for termin in termine:
        datum = termin.datum.isoformat()
        if datum in vorhanden:
            continue
        zugriff.anlegen(
            v,
            "kostenposten",
            {
                "fahrzeug_id": regel["fahrzeug_id"],
                "kategorie": regel["kategorie"],
                "unterart": regel["unterart"],
                "bezeichnung": regel["bezeichnung"],
                "datum": _buchungstag(regel, termin.datum).isoformat(),
                "betrag_cent": termin.betrag_cent,
                "leistung_von": _als_text(termin.leistung_von),
                "leistung_bis": _als_text(termin.leistung_bis),
                "status": termin.status,
                "regel_id": regel_id,
                "regel_faellig_am": datum,
            },
            kontext,
        )
        anzahl += 1
    zugriff.aendern(
        v, "regel", regel_id, {"erzeugt_bis": termine[-1].datum.isoformat()}, kontext
    )
    return anzahl
