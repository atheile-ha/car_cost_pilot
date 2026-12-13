"""Aktionen, nur für Admins: Import ausführen, Migration zurücksetzen und freigeben."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
from homeassistant.util import dt as dt_util

from .befehle import verwaltung
from .befehle.grundlagen import (
    Anfrage,
    EingabeFehler,
    NichtBereit,
    VorschauUngueltig,
    geladene_laufzeit,
    im_auftrag,
    pause_pruefen,
)
from .befehle.schema import IMPORT, eingabe_pruefen
from .const import DOMAIN
from .kern.daten import berechtigung, migrationen, zugriff
from .kern.daten.fehler import SicherungLaeuft, UngueltigeDaten
from .laufzeit import datenbank_pfad, lebenszyklus_sperre

_LOGGER = logging.getLogger(__name__)

# Zustände, in denen die Integration die Datei nicht geöffnet hat
_OHNE_DATENBANK = (ConfigEntryState.SETUP_ERROR, ConfigEntryState.NOT_LOADED)


def _abgelehnt(kennung: str) -> ServiceValidationError:
    return ServiceValidationError(translation_domain=DOMAIN, translation_key=kennung)


async def _admin(hass: HomeAssistant, call: ServiceCall) -> berechtigung.Benutzer:
    """Aufrufe ohne Benutzer, etwa aus einer Automation, gelten als ohne Recht."""
    user_id = call.context.user_id
    user = None if user_id is None else await hass.auth.async_get_user(user_id)
    if user is None or not user.is_admin:
        raise Unauthorized(context=call.context)
    return berechtigung.Benutzer(user.id, user.is_admin)


async def _import(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    benutzer = await _admin(hass, call)
    laufzeit = geladene_laufzeit(hass)
    pause_pruefen(laufzeit)
    jetzt = dt_util.now()
    kontext = zugriff.Kontext(benutzer=benutzer.id, zeitpunkt=dt_util.utcnow())

    def auftrag(v: Any) -> dict:
        rechte = berechtigung.rechte_laden(v, benutzer)
        berechtigung.pruefen(rechte, "export_import")
        daten = eingabe_pruefen(IMPORT, dict(call.data))
        anfrage = Anfrage(
            v, benutzer, rechte, kontext, laufzeit, jetzt.date(), jetzt.tzinfo
        )
        return verwaltung.import_ausfuehren(anfrage, daten)

    ergebnis = await im_auftrag(laufzeit, auftrag)
    return ergebnis if call.return_response else None


def _eintrag(hass: HomeAssistant) -> ConfigEntry:
    eintraege = hass.config_entries.async_entries(DOMAIN)
    if not eintraege:
        raise NichtBereit
    return eintraege[0]


def _hat_sicherungskopie(pfad: Path) -> bool:
    return pfad.parent.is_dir() and bool(migrationen.sicherungskopien(pfad))


async def _zuruecksetzen(hass: HomeAssistant) -> None:
    eintrag = _eintrag(hass)
    if eintrag.state is ConfigEntryState.LOADED:
        pause_pruefen(eintrag.runtime_data)
    elif eintrag.state not in _OHNE_DATENBANK:
        raise NichtBereit
    pfad = datenbank_pfad(hass)
    if not await hass.async_add_executor_job(_hat_sicherungskopie, pfad):
        raise _abgelehnt("keine_sicherungskopie")
    if eintrag.state is ConfigEntryState.LOADED:
        if not await hass.config_entries.async_unload(eintrag.entry_id):
            raise NichtBereit
    try:
        await hass.async_add_executor_job(
            migrationen.zuruecksetzen, pfad, dt_util.utcnow
        )
    finally:
        # Wegen der Sperre startet der Eintrag danach ohne Migration mit Hinweis.
        await hass.config_entries.async_reload(eintrag.entry_id)


async def _freigeben(hass: HomeAssistant) -> None:
    eintrag = _eintrag(hass)
    if eintrag.state is ConfigEntryState.LOADED:
        pause_pruefen(eintrag.runtime_data)
        raise _abgelehnt("nicht_noetig")
    if eintrag.state not in _OHNE_DATENBANK:
        raise NichtBereit
    await hass.async_add_executor_job(
        migrationen.migration_freigeben, datenbank_pfad(hass), dt_util.utcnow
    )
    await hass.config_entries.async_reload(eintrag.entry_id)


def _unter_sperre(
    schritt: Callable[[HomeAssistant], Awaitable[None]],
) -> Callable[[HomeAssistant, ServiceCall], Awaitable[None]]:
    """Nur ein Lebenszyklus-Schritt gleichzeitig; ein zweiter wartet nicht."""

    async def ausfuehren(hass: HomeAssistant, call: ServiceCall) -> None:
        await _admin(hass, call)
        sperre = lebenszyklus_sperre(hass)
        if sperre.locked():
            raise NichtBereit
        async with sperre:
            await schritt(hass)

    return ausfuehren


def _behandler(
    hass: HomeAssistant,
    name: str,
    aktion: Callable[[HomeAssistant, ServiceCall], Awaitable[ServiceResponse]],
) -> Callable[[ServiceCall], Awaitable[ServiceResponse]]:
    """Fehler nur als feste Texte aus den Übersetzungen melden."""

    async def behandeln(call: ServiceCall) -> ServiceResponse:
        try:
            return await aktion(hass, call)
        except HomeAssistantError:
            raise
        except NichtBereit:
            raise _abgelehnt("nicht_bereit") from None
        except SicherungLaeuft:
            raise _abgelehnt("sicherung_laeuft") from None
        except VorschauUngueltig:
            raise _abgelehnt("vorschau_ungueltig") from None
        except EingabeFehler:
            raise _abgelehnt("ungueltige_eingabe") from None
        except UngueltigeDaten:
            raise _abgelehnt("import_nicht_moeglich") from None
        except Exception as err:
            _LOGGER.error("Aktion %s fehlgeschlagen (%s)", name, type(err).__name__)
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="interner_fehler"
            ) from None

    return behandeln


@callback
def async_registrieren(hass: HomeAssistant) -> None:
    """Aktionen einmalig anmelden; die Eingabe wird erst nach den Rechten geprüft."""
    offen = vol.Schema({}, extra=vol.ALLOW_EXTRA)
    for name, aktion, antwort in (
        ("import_ausfuehren", _import, SupportsResponse.OPTIONAL),
        (
            "migration_zuruecksetzen",
            _unter_sperre(_zuruecksetzen),
            SupportsResponse.NONE,
        ),
        ("migration_freigeben", _unter_sperre(_freigeben), SupportsResponse.NONE),
    ):
        hass.services.async_register(
            DOMAIN,
            name,
            _behandler(hass, name, aktion),
            schema=offen,
            supports_response=antwort,
        )
