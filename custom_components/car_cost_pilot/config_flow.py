"""Einrichtung über die Oberfläche.

Es gibt nur eine Instanz; die Begrenzung übernimmt `single_config_entry` im Manifest.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN, TITEL


class CarCostPilotConfigFlow(ConfigFlow, domain=DOMAIN):
    """Dialog zum Hinzufügen der Integration."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Einrichtung bestätigen lassen und den Eintrag anlegen."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title=TITEL, data={})
