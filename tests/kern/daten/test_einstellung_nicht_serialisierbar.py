"""Einstellungen ohne Auswahllisten-Prüfung: nicht serialisierbare Werte werden abgelehnt (AP5 D1)."""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.daten import zugriff
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten

from .hilfen import kontext, rufe


def _ringschluss() -> list:
    ring: list = []
    ring.append(ring)
    return ring


@pytest.mark.parametrize(
    "wert",
    [{1, 2}, object(), _ringschluss()],
    ids=["menge", "objekt", "ringschluss"],
)
def test_einstellung_ohne_auswahlliste_nicht_serialisierbar(db, wert):
    with pytest.raises(UngueltigeDaten):
        rufe(db, zugriff.einstellung_setzen, "kraftstoffsorten_probe", wert, kontext())
    assert rufe(db, zugriff.einstellung_lesen, "kraftstoffsorten_probe") is None
