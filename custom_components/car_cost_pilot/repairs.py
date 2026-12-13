"""Reparaturhinweise und Freigabe einer angehaltenen Migration."""

from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.components.repairs import RepairsFlow
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .kern.daten import migrationen
from .kern.daten.fehler import MigrationsFehler
from .laufzeit import datenbank_pfad, lebenszyklus_sperre

_LOGGER = logging.getLogger(__name__)

_ZUSTAENDE_OHNE_DATENBANK = (
    ConfigEntryState.SETUP_ERROR,
    ConfigEntryState.NOT_LOADED,
)


@callback
def hinweis_anlegen(
    hass: HomeAssistant,
    kennung: str,
    schwere: ir.IssueSeverity,
    *,
    behebbar: bool = False,
    platzhalter: dict[str, str] | None = None,
) -> None:
    """Hinweis anlegen oder auffrischen; die Kennung ist zugleich der Textschlüssel."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        kennung,
        is_fixable=behebbar,
        severity=schwere,
        translation_key=kennung,
        translation_placeholders=platzhalter,
    )


@callback
def hinweis_entfernen(hass: HomeAssistant, kennung: str) -> None:
    """Hinweis löschen, falls vorhanden."""
    ir.async_delete_issue(hass, DOMAIN, kennung)


@callback
def offene_hinweise(hass: HomeAssistant) -> list[str]:
    """Kennungen der offenen Hinweise dieser Integration."""
    return sorted(
        hinweis.issue_id
        for hinweis in ir.async_get(hass).issues.values()
        if hinweis.domain == DOMAIN and hinweis.active
    )


class MigrationFreigebenFlow(RepairsFlow):
    """Sperre nach einem Zurücksetzen auf Bestätigung aufheben."""

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> FlowResult:
        """Direkt zur Bestätigung."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ) -> FlowResult:
        """Freigeben und den Eintrag neu laden."""
        sperre = lebenszyklus_sperre(self.hass)
        if sperre.locked():
            return self.async_abort(reason="nicht_bereit")
        eintraege = self.hass.config_entries.async_entries(DOMAIN)
        # In jedem anderen Zustand kann die Integration die Datei geöffnet haben
        # oder gerade öffnen; eine zweite Verbindung darf nicht entstehen.
        if any(e.state not in _ZUSTAENDE_OHNE_DATENBANK for e in eintraege):
            return self.async_abort(reason="nicht_noetig")
        if user_input is None:
            return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))
        async with sperre:
            try:
                # Die Datenbank ist in diesem Zustand geschlossen.
                await self.hass.async_add_executor_job(
                    migrationen.migration_freigeben,
                    datenbank_pfad(self.hass),
                    dt_util.utcnow,
                )
            except MigrationsFehler as err:
                _LOGGER.error(
                    "Die Migration konnte nicht freigegeben werden (%s)",
                    type(err).__name__,
                )
                return self.async_abort(reason="freigabe_fehlgeschlagen")
            for eintrag in eintraege:
                await self.hass.config_entries.async_reload(eintrag.entry_id)
        return self.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Behebbar ist nur die angehaltene Migration."""
    return MigrationFreigebenFlow()
