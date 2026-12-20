"""WebSocket-Befehle: Registrierung und feste Reihenfolge.

Eintrag geladen und keine Sicherungspause, dann in einem Auftrag an den
Datenbank-Thread: Rechte laden, Vorgang prüfen, Eingabe prüfen, ausführen.
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .befehle import auswertung, stammdaten, verwaltung
from .befehle.grundlagen import (
    TEXT_INTERN,
    Anfrage,
    Befehl,
    fehlerantwort,
    geladene_laufzeit,
    im_auftrag,
    pause_pruefen,
)
from .befehle.schema import eingabe_pruefen
from .const import DOMAIN
from .kern.daten import berechtigung, zugriff
from .kern.daten.fehler import sqlite_meldung

_LOGGER = logging.getLogger(__name__)

BEFEHLE: dict[str, Befehl] = (
    stammdaten.BEFEHLE | auswertung.BEFEHLE | verwaltung.BEFEHLE
)


async def _ausfuehren(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    befehl: Befehl,
    nachricht: dict,
) -> Any:
    laufzeit = geladene_laufzeit(hass)
    benutzer = berechtigung.Benutzer(connection.user.id, connection.user.is_admin)
    # Die eigenen Rechte eines Admins stehen ohne Datenbank fest.
    if befehl.vorgang == "rechte_eigene" and benutzer.admin:
        eingabe_pruefen(befehl.schema, nachricht)
        return verwaltung.rechte_antwort(
            berechtigung.rechte_ermitteln(benutzer, None), admin=True
        )
    pause_pruefen(laufzeit)
    # Nur Admins: Für alle anderen endet die Rechteprüfung ohne Abruf der Benutzerliste.
    zusatz = None
    if befehl.vorbereiten is not None and benutzer.admin:
        zusatz = await befehl.vorbereiten(hass)
    jetzt = dt_util.now()
    kontext = zugriff.Kontext(benutzer=benutzer.id, zeitpunkt=dt_util.utcnow())

    def auftrag(v: Any) -> Any:
        rechte = berechtigung.rechte_laden(v, benutzer)
        berechtigung.pruefen(rechte, befehl.vorgang)
        daten = eingabe_pruefen(befehl.schema, nachricht)
        anfrage = Anfrage(
            v,
            benutzer,
            rechte,
            kontext,
            laufzeit,
            jetzt.date(),
            jetzt.tzinfo,
            zusatz,
        )
        return befehl.ausfuehren(anfrage, daten)

    ergebnis = await im_auftrag(laufzeit, auftrag)
    if befehl.nachbereiten is not None:
        ergebnis = befehl.nachbereiten(hass, connection, laufzeit, ergebnis)
    return ergebnis


def _behandler(name: str, befehl: Befehl) -> websocket_api.WebSocketCommandHandler:
    @websocket_api.async_response
    async def behandeln(
        hass: HomeAssistant,
        connection: websocket_api.ActiveConnection,
        nachricht: dict,
    ) -> None:
        try:
            ergebnis = await _ausfuehren(hass, connection, befehl, nachricht)
        except Exception as err:
            # Nichts darf zu Home Assistant durchdringen: Dort würde die Ausnahme
            # mit Meldung und Traceback protokolliert.
            antwort = fehlerantwort(err)
            if antwort is None:
                art = type(err).__name__
                if (meldung := sqlite_meldung(err)) is not None:
                    _LOGGER.error(
                        "Befehl %s fehlgeschlagen (%s: %s)", name, art, meldung
                    )
                else:
                    _LOGGER.error("Befehl %s fehlgeschlagen (%s)", name, art)
                antwort = "unknown_error", TEXT_INTERN
            elif antwort[0] == "unauthorized":
                _LOGGER.debug("Zugriff abgelehnt (%s)", befehl.vorgang)
            _LOGGER.debug("Befehl %s: Einzelheiten", name, exc_info=True)
            connection.send_error(nachricht["id"], *antwort)
            return
        connection.send_result(nachricht["id"], ergebnis)

    return behandeln


@callback
def async_registrieren(hass: HomeAssistant) -> None:
    """Alle Befehle einmalig anmelden.

    Das Schema prüft nur Art und Nummer der Nachricht und lässt alles Weitere zu,
    damit die Rechteprüfung vor der Eingabeprüfung steht.
    """
    for name, befehl in BEFEHLE.items():
        art = f"{DOMAIN}/{name}"
        websocket_api.async_register_command(
            hass,
            art,
            _behandler(name, befehl),
            vol.Schema(
                {vol.Required("type"): art, vol.Required("id"): int},
                extra=vol.ALLOW_EXTRA,
            ),
        )
