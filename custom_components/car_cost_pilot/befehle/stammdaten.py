"""Lesen, Speichern und Löschen von Datensätzen und Auswahllisten."""

from __future__ import annotations

from datetime import date, datetime

from ..kern.daten import berechtigung, papierkorb, zugriff
from ..kern.daten.fehler import NICHT_VORHANDEN, NichtGefunden
from . import schema
from .grundlagen import Anfrage, Befehl

_LISTEN = ("tags", "unterarten", "kraftstoffsorten")


def vorhanden(a: Anfrage, tabelle: str, eintrag_id: str) -> dict:
    """Datensatz außerhalb des Papierkorbs, auch nicht über sein Fahrzeug darin."""
    datensatz = zugriff.lesen(a.v, tabelle, eintrag_id)
    if "fahrzeug_id" in datensatz:
        try:
            zugriff.lesen(a.v, "fahrzeug", datensatz["fahrzeug_id"])
        except NichtGefunden:
            raise NichtGefunden(NICHT_VORHANDEN) from None
    return datensatz


def gefiltert(a: Anfrage, tabelle: str, datensatz: dict) -> dict | None:
    return berechtigung.datensatz_filtern(a.benutzer, a.rechte, tabelle, datensatz)


def liste(a: Anfrage, tabelle: str, datensaetze: list[dict]) -> dict:
    return {
        "eintraege": berechtigung.liste_filtern(
            a.benutzer, a.rechte, tabelle, datensaetze
        )
    }


def pruefen_aenderung(
    a: Anfrage, tabelle: str, art: str, vorher: dict | None, werte: dict
) -> None:
    berechtigung.aenderung_pruefen(a.benutzer, a.rechte, tabelle, art, vorher, werte)


def _speichern(tabelle: str) -> Befehl:
    def ausfuehren(a: Anfrage, daten: dict) -> dict | None:
        werte = dict(daten["werte"])
        eintrag_id = daten.get("eintrag_id")
        if eintrag_id is None:
            pruefen_aenderung(a, tabelle, "anlegen", None, werte)
            eintrag_id = zugriff.anlegen(a.v, tabelle, werte, a.kontext)
        else:
            vorher = vorhanden(a, tabelle, eintrag_id)
            # Jedes Speichern eines offenen Postens bestätigt ihn.
            if tabelle == "kostenposten" and vorher["status"] == "offen":
                werte["status"] = "gebucht"
            pruefen_aenderung(a, tabelle, "aendern", vorher, werte)
            zugriff.aendern(a.v, tabelle, eintrag_id, werte, a.kontext)
        return gefiltert(a, tabelle, zugriff.lesen(a.v, tabelle, eintrag_id))

    vorgang = {
        "tankung": "belege_schreiben",
        "kostenposten": "kostenposten_schreiben",
    }.get(tabelle, "stammdaten_schreiben")
    return Befehl(vorgang, schema.speichern(tabelle), ausfuehren)


def _loeschen(tabelle: str, vorgang: str) -> Befehl:
    def ausfuehren(a: Anfrage, daten: dict) -> dict:
        vorher = vorhanden(a, tabelle, daten["eintrag_id"])
        pruefen_aenderung(a, tabelle, "loeschen", vorher, {})
        papierkorb.loeschen(a.v, tabelle, daten["eintrag_id"], a.kontext)
        return {}

    return Befehl(vorgang, schema.EINTRAG, ausfuehren)


def _beendet(besitz: dict | None, heute: date) -> bool:
    """Das Ende ist eingetreten und nicht nur geplant."""
    return (
        besitz is not None
        and besitz["ende"] is not None
        and not besitz["ende_geplant"]
        and date.fromisoformat(besitz["ende"]) <= heute
    )


def _fahrzeuge(a: Anfrage, daten: dict) -> dict:
    # Sortiert nach Beginn: je Fahrzeug bleibt der späteste Besitz stehen.
    besitze = {b["fahrzeug_id"]: b for b in zugriff.auflisten(a.v, "besitz")}
    eintraege = []
    for fahrzeug in zugriff.auflisten(a.v, "fahrzeug"):
        besitz = besitze.get(fahrzeug["id"])
        if not daten["mit_beendeten"] and _beendet(besitz, a.heute):
            continue
        eintrag = gefiltert(a, "fahrzeug", fahrzeug)
        eintrag["besitz"] = None if besitz is None else gefiltert(a, "besitz", besitz)
        eintraege.append(eintrag)
    return {"eintraege": eintraege}


def _restwerte(a: Anfrage, daten: dict) -> dict:
    return liste(
        a, "restwert", zugriff.auflisten(a.v, "restwert", daten["fahrzeug_id"])
    )


def _regeln(a: Anfrage, daten: dict) -> dict:
    return liste(a, "regel", zugriff.auflisten(a.v, "regel", daten.get("fahrzeug_id")))


def _tankungen(a: Anfrage, daten: dict) -> dict:
    von = date.fromisoformat(daten["von"]) if "von" in daten else date.min
    bis = date.fromisoformat(daten["bis"]) if "bis" in daten else date.max
    tankungen = [
        tankung
        for tankung in zugriff.auflisten(a.v, "tankung", daten["fahrzeug_id"])
        # Der Tag gilt in der Zeitzone von Home Assistant.
        if von
        <= datetime.fromisoformat(tankung["zeitpunkt"]).astimezone(a.zeitzone).date()
        <= bis
    ]
    return liste(a, "tankung", tankungen)


def _kostenposten(a: Anfrage, daten: dict) -> dict:
    posten = zugriff.auflisten(a.v, "kostenposten", daten["fahrzeug_id"])
    if "status" in daten:
        posten = [p for p in posten if p["status"] == daten["status"]]
    return liste(a, "kostenposten", posten)


def _bestaetigen(a: Anfrage, daten: dict) -> dict | None:
    eintrag_id = daten["eintrag_id"]
    vorher = vorhanden(a, "kostenposten", eintrag_id)
    werte = {k: w for k, w in daten.items() if k != "eintrag_id"}
    werte["status"] = "gebucht"
    pruefen_aenderung(a, "kostenposten", "aendern", vorher, werte)
    zugriff.aendern(a.v, "kostenposten", eintrag_id, werte, a.kontext)
    return gefiltert(a, "kostenposten", zugriff.lesen(a.v, "kostenposten", eintrag_id))


def _auswahllisten(a: Anfrage, daten: dict) -> dict:
    return {
        name: zugriff.einstellung_lesen(a.v, f"auswahl_{name}", []) for name in _LISTEN
    }


def einstellung_speichern(a: Anfrage, schluessel: str, wert: object) -> None:
    """Eine Einstellung nach der Rechteprüfung setzen."""
    alt = zugriff.einstellung_lesen(a.v, schluessel)
    vorher = None if alt is None else {"schluessel": schluessel, "wert": alt}
    art = "anlegen" if vorher is None else "aendern"
    pruefen_aenderung(a, "einstellung", art, vorher, {"wert": wert})
    zugriff.einstellung_setzen(a.v, schluessel, wert, a.kontext)


def _auswahlliste_speichern(a: Anfrage, daten: dict) -> dict:
    einstellung_speichern(a, f"auswahl_{daten['liste']}", daten["werte"])
    return {}


BEFEHLE = {
    "fahrzeuge": Befehl("fahrzeuge_lesen", schema.FAHRZEUGE, _fahrzeuge),
    "fahrzeug_speichern": _speichern("fahrzeug"),
    "fahrzeug_loeschen": _loeschen("fahrzeug", "stammdaten_schreiben"),
    "besitz_speichern": _speichern("besitz"),
    "besitz_loeschen": _loeschen("besitz", "stammdaten_schreiben"),
    "restwerte": Befehl("finanzstammdaten_lesen", schema.FAHRZEUG_PFLICHT, _restwerte),
    "restwert_speichern": _speichern("restwert"),
    "restwert_loeschen": _loeschen("restwert", "stammdaten_schreiben"),
    "regeln": Befehl("finanzstammdaten_lesen", schema.FAHRZEUG_WAHL, _regeln),
    "regel_speichern": _speichern("regel"),
    "regel_loeschen": _loeschen("regel", "stammdaten_schreiben"),
    "auswahllisten": Befehl("auswahllisten_lesen", schema.LEER, _auswahllisten),
    "auswahlliste_speichern": Befehl(
        "stammdaten_schreiben", schema.AUSWAHLLISTE, _auswahlliste_speichern
    ),
    "tankungen": Befehl("belege_lesen", schema.TANKUNGEN, _tankungen),
    "tankung_speichern": _speichern("tankung"),
    "tankung_loeschen": _loeschen("tankung", "belege_schreiben"),
    "kostenposten": Befehl("kostenposten_lesen", schema.KOSTENPOSTEN, _kostenposten),
    "kostenposten_speichern": _speichern("kostenposten"),
    "kostenposten_loeschen": _loeschen("kostenposten", "kostenposten_schreiben"),
    "posten_bestaetigen": Befehl(
        "offene_posten_bestaetigen", schema.BESTAETIGEN, _bestaetigen
    ),
}
