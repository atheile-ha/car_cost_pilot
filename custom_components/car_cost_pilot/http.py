"""HTTP-Ansichten: Importdatei hochladen und Export einmalig abholen."""

from __future__ import annotations

import logging
import secrets
from datetime import timedelta
from typing import Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.http import KEY_HASS
from homeassistant.util import dt as dt_util

from .befehle.grundlagen import (
    TEXT_INTERN,
    TEXT_KEIN_ZUGRIFF,
    TEXT_NICHT_GEFUNDEN,
    NichtBereit,
    fehlerantwort,
    geladene_laufzeit,
    im_auftrag,
    pause_pruefen,
)
from .const import DOMAIN, IMPORT_MAX_BYTES, VORSCHAU_GUELTIG_MINUTEN
from .kern.daten import berechtigung, export_import, zugriff
from .kern.daten.fehler import UngueltigeDaten
from .laufzeit import Laufzeit, Vorschau

_LOGGER = logging.getLogger(__name__)


def _fehler(ansicht: HomeAssistantView, status: int, code: str, text: str) -> Any:
    return ansicht.json({"code": code, "message": text}, status_code=status)


async def _lesen(request: web.Request) -> bytes | None:
    """Anfragekörper stückweise lesen; `None` bei Überschreitung der Grenze."""
    teile = []
    groesse = 0
    async for teil in request.content.iter_chunked(65536):
        groesse += len(teil)
        if groesse > IMPORT_MAX_BYTES:
            return None
        teile.append(teil)
    return b"".join(teile)


async def _vorschau(
    hass: HomeAssistant,
    laufzeit: Laufzeit,
    benutzer: berechtigung.Benutzer,
    rohdaten: bytes,
) -> dict:
    """Probelauf; die Datei bleibt nur im Speicher, je Eintrag höchstens eine."""
    inhalt = await hass.async_add_executor_job(export_import.einlesen, rohdaten)
    jetzt = dt_util.utcnow()
    kontext = zugriff.Kontext(benutzer.id, jetzt, "import")

    def auftrag(v: Any) -> dict:
        rechte = berechtigung.rechte_laden(v, benutzer)
        berechtigung.pruefen(rechte, "export_import")
        return export_import.vorschau(v, inhalt, kontext)

    bericht = await im_auftrag(laufzeit, auftrag)
    vorschau = Vorschau(
        import_id=secrets.token_urlsafe(16),
        benutzer_id=benutzer.id,
        inhalt=inhalt,
        gueltig=bericht["gueltig"],
        gueltig_bis=jetzt + timedelta(minutes=VORSCHAU_GUELTIG_MINUTEN),
    )
    laufzeit.vorschau = vorschau
    return {
        "import_id": vorschau.import_id,
        "gueltig_bis": vorschau.gueltig_bis.isoformat(),
        "pruefbericht": bericht,
    }


class ImportAnsicht(HomeAssistantView):
    """Importdatei als Anfragekörper; Antwort ist der Prüfbericht."""

    url = f"/api/{DOMAIN}/import"
    name = f"api:{DOMAIN}:import"

    async def post(self, request: web.Request) -> web.Response:
        user = request["hass_user"]
        if not user.is_admin:
            return _fehler(self, 403, "unauthorized", TEXT_KEIN_ZUGRIFF)
        hass = request.app[KEY_HASS]
        try:
            laufzeit = geladene_laufzeit(hass)
            pause_pruefen(laufzeit)
            rohdaten = await _lesen(request)
            if rohdaten is None:
                return _fehler(
                    self, 413, "zu_gross", "Die Datei ist größer als 20 MiB."
                )
            benutzer = berechtigung.Benutzer(user.id, user.is_admin)
            return self.json(await _vorschau(hass, laufzeit, benutzer, rohdaten))
        except UngueltigeDaten as err:
            return _fehler(self, 400, *fehlerantwort(err))
        except Exception as err:
            antwort = fehlerantwort(err)
            if antwort is None:
                _LOGGER.error("Import fehlgeschlagen (%s)", type(err).__name__)
                return _fehler(self, 500, "unknown_error", TEXT_INTERN)
            return _fehler(self, 503, *antwort)


class ExportAnsicht(HomeAssistantView):
    """Einmaliger Abruf eines vorbereiteten Exports."""

    url = f"/api/{DOMAIN}/export/{{schluessel}}"
    name = f"api:{DOMAIN}:export"

    async def get(self, request: web.Request, schluessel: str) -> web.Response:
        if not request["hass_user"].is_admin:
            return _fehler(self, 403, "unauthorized", TEXT_KEIN_ZUGRIFF)
        try:
            laufzeit = geladene_laufzeit(request.app[KEY_HASS])
        except NichtBereit:
            return _fehler(self, 404, "not_found", TEXT_NICHT_GEFUNDEN)
        export = laufzeit.export
        if (
            export is None
            or not secrets.compare_digest(
                schluessel.encode(), export.schluessel.encode()
            )
            or export.gueltig_bis <= dt_util.utcnow()
        ):
            return _fehler(self, 404, "not_found", TEXT_NICHT_GEFUNDEN)
        laufzeit.export = None
        return web.Response(
            body=export.daten,
            content_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="{export.dateiname}"',
                "Cache-Control": "no-store",
            },
        )


@callback
def async_registrieren(hass: HomeAssistant) -> None:
    """Ansichten einmalig anmelden."""
    hass.http.register_view(ImportAnsicht())
    hass.http.register_view(ExportAnsicht())
