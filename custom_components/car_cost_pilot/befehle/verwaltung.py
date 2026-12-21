"""Befehle der Verwaltung: Rechte, Einstellungen, Protokoll, Papierkorb, Transfer."""

from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any

from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from ..const import DOMAIN, EXPORT_GUELTIG_SEKUNDEN
from ..kern.daten import (
    berechtigung,
    export_import,
    papierkorb,
    protokoll,
    zugriff,
)
from ..kern.daten.fehler import NICHT_VORHANDEN, NichtGefunden, UngueltigeDaten
from ..laufzeit import Export, Laufzeit
from . import schema
from .grundlagen import Anfrage, Befehl, VorschauUngueltig
from .stammdaten import (
    STANDARD_LAND,
    STANDARD_WAEHRUNG,
    einstellung_speichern,
    liste,
    pruefen_aenderung,
)

# Stand des Abgleichs mit der Lade-Integration; bis dahin leer
_SYNC = ("last_sequence", "api_generation")


# ------------------------------------------------------------------------- Rechte
def rechte_antwort(rechte: berechtigung.Rechte, admin: bool) -> dict:
    return {
        "verwalten": rechte.verwalten,
        "erfassen": rechte.erfassen,
        "finanzdetails": rechte.finanzdetails,
        "admin": admin,
    }


def _rechte(a: Anfrage, daten: dict) -> dict:
    return rechte_antwort(a.rechte, a.benutzer.admin)


async def _personen(hass: HomeAssistant) -> list[dict]:
    return [
        {
            "id": benutzer.id,
            "name": benutzer.name,
            "admin": benutzer.is_admin,
            "aktiv": benutzer.is_active,
        }
        for benutzer in await hass.auth.async_get_users()
        if not benutzer.system_generated
    ]


def _berechtigungen(a: Anfrage, daten: dict) -> dict:
    ergebnis = liste(a, "berechtigung", zugriff.berechtigungen_auflisten(a.v))
    ergebnis["benutzer"] = a.zusatz
    return ergebnis


def _keine_admins(a: Anfrage, benutzer_id: str) -> None:
    """Admins haben immer alle Rechte; Einträge für sie wären wirkungslos."""
    if any(p["admin"] and p["id"] == benutzer_id for p in a.zusatz):
        raise UngueltigeDaten(
            "Admins haben immer alle Rechte; Einträge für Admins sind nicht möglich."
        )


def _berechtigung_speichern(a: Anfrage, daten: dict) -> dict:
    _keine_admins(a, daten["benutzer_id"])
    vorher = zugriff.berechtigung_lesen(a.v, daten["benutzer_id"])
    art = "anlegen" if vorher is None else "aendern"
    pruefen_aenderung(a, "berechtigung", art, vorher, daten)
    zugriff.berechtigung_setzen(
        a.v,
        daten["benutzer_id"],
        daten["erfassen"],
        daten["finanzdetails"],
        a.kontext,
    )
    return {}


def _berechtigung_entfernen(a: Anfrage, daten: dict) -> dict:
    _keine_admins(a, daten["benutzer_id"])
    vorher = zugriff.berechtigung_lesen(a.v, daten["benutzer_id"])
    if vorher is None:
        raise NichtGefunden(NICHT_VORHANDEN)
    pruefen_aenderung(a, "berechtigung", "loeschen", vorher, {})
    zugriff.berechtigung_entfernen(a.v, daten["benutzer_id"], a.kontext)
    return {}


# ------------------------------------------------------------------ Einstellungen
def _einstellungen(a: Anfrage, daten: dict) -> dict:
    fehlt = object()
    sync = {name: zugriff.einstellung_lesen(a.v, name, fehlt) for name in _SYNC}
    return {
        "papierkorb_tage": zugriff.einstellung_lesen(
            a.v, "papierkorb_tage", papierkorb.STANDARD_TAGE
        ),
        "protokoll_monate": zugriff.einstellung_lesen(
            a.v, "protokoll_monate", protokoll.STANDARD_MONATE
        ),
        "standard_land": zugriff.einstellung_lesen(a.v, "standard_land", STANDARD_LAND),
        "standard_waehrung": zugriff.einstellung_lesen(
            a.v, "standard_waehrung", STANDARD_WAEHRUNG
        ),
        "sync": {name: wert for name, wert in sync.items() if wert is not fehlt},
    }


def _einstellungen_speichern(a: Anfrage, daten: dict) -> dict:
    for schluessel, wert in daten.items():
        einstellung_speichern(a, schluessel, wert)
    return _einstellungen(a, {})


# --------------------------------------------------------- Protokoll, Papierkorb
def _protokoll(a: Anfrage, daten: dict) -> dict:
    tabelle, eintrag_id = daten.get("tabelle"), daten.get("eintrag_id")
    je_seite = daten["je_seite"]
    ab = (daten["seite"] - 1) * je_seite
    return {
        "eintraege": protokoll.lesen(a.v, tabelle, eintrag_id, je_seite, ab),
        "gesamt": protokoll.zaehlen(a.v, tabelle, eintrag_id),
    }


def _papierkorb(a: Anfrage, daten: dict) -> dict:
    return {
        "eintraege": [
            eintrag
            for eintrag in papierkorb.auflisten(a.v)
            if eintrag["tabelle"] in schema.PAPIERKORB_TABELLEN
        ]
    }


def _wiederherstellen(a: Anfrage, daten: dict) -> dict:
    papierkorb.wiederherstellen(a.v, daten["tabelle"], daten["eintrag_id"], a.kontext)
    return {}


def _endgueltig_loeschen(a: Anfrage, daten: dict) -> dict:
    papierkorb.endgueltig_loeschen(
        a.v, daten["tabelle"], daten["eintrag_id"], a.kontext
    )
    return {}


# ----------------------------------------------------------------------- Transfer
def _export_erzeugen(a: Anfrage, daten: dict) -> bytes:
    return export_import.exportieren(a.v, a.kontext.zeitpunkt)


def _export_ablegen(
    hass: HomeAssistant, connection: Any, laufzeit: Laufzeit, daten: bytes
) -> dict:
    """Export unter Zufallsschlüssel ablegen und den signierten Pfad liefern."""
    dauer = timedelta(seconds=EXPORT_GUELTIG_SEKUNDEN)
    export = Export(
        schluessel=secrets.token_urlsafe(32),
        daten=daten,
        dateiname=f"{DOMAIN}_export_{dt_util.now().date().isoformat()}.json",
        gueltig_bis=dt_util.utcnow() + dauer,
    )
    laufzeit.export = export
    url = async_sign_path(
        hass,
        f"/api/{DOMAIN}/export/{export.schluessel}",
        dauer,
        refresh_token_id=connection.refresh_token_id,
    )
    return {"url": url, "gueltig_bis": export.gueltig_bis.isoformat()}


def import_ausfuehren(a: Anfrage, daten: dict) -> dict:
    """Die hochgeladene Datei desselben Benutzers in dieser Transaktion einspielen."""
    vorschau = a.laufzeit.vorschau
    if (
        vorschau is None
        or vorschau.import_id != daten["import_id"]
        or vorschau.benutzer_id != a.benutzer.id
        or vorschau.gueltig_bis <= a.kontext.zeitpunkt
        or not vorschau.gueltig
    ):
        raise VorschauUngueltig
    kontext = zugriff.Kontext(a.benutzer.id, a.kontext.zeitpunkt, "import")
    ergebnis = export_import.ausfuehren(a.v, vorschau.inhalt, kontext)
    a.laufzeit.vorschau = None
    return ergebnis


BEFEHLE = {
    "rechte": Befehl("rechte_eigene", schema.LEER, _rechte),
    "berechtigungen": Befehl(
        "berechtigungen_verwalten",
        schema.LEER,
        _berechtigungen,
        vorbereiten=_personen,
    ),
    "berechtigung_speichern": Befehl(
        "berechtigungen_verwalten",
        schema.BERECHTIGUNG,
        _berechtigung_speichern,
        vorbereiten=_personen,
    ),
    "berechtigung_entfernen": Befehl(
        "berechtigungen_verwalten",
        schema.BENUTZER_WAHL,
        _berechtigung_entfernen,
        vorbereiten=_personen,
    ),
    "einstellungen": Befehl("einstellungen_verwalten", schema.LEER, _einstellungen),
    "einstellungen_speichern": Befehl(
        "einstellungen_verwalten", schema.EINSTELLUNGEN, _einstellungen_speichern
    ),
    "protokoll": Befehl("protokoll_lesen", schema.PROTOKOLL, _protokoll),
    "papierkorb": Befehl("papierkorb_verwalten", schema.LEER, _papierkorb),
    "papierkorb_wiederherstellen": Befehl(
        "papierkorb_verwalten", schema.PAPIERKORB_EINTRAG, _wiederherstellen
    ),
    "papierkorb_endgueltig_loeschen": Befehl(
        "papierkorb_verwalten", schema.ENDGUELTIG, _endgueltig_loeschen
    ),
    "export_vorbereiten": Befehl(
        "export_import",
        schema.LEER,
        _export_erzeugen,
        nachbereiten=_export_ablegen,
    ),
    "import_ausfuehren": Befehl("export_import", schema.IMPORT, import_ausfuehren),
}
