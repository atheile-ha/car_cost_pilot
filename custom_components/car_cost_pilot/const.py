"""Feste Werte der Integration."""

from typing import Final

DOMAIN: Final = "car_cost_pilot"
TITEL: Final = "Car Cost Pilot"

# Täglicher Lauf in der Ortszeit von Home Assistant
TAGESLAUF_STUNDE: Final = 3
TAGESLAUF_MINUTE: Final = 23

# Schlüssel, die in der Diagnose nie im Klartext erscheinen
SCHWAERZEN: Final = frozenset(
    {
        "fin",
        "kennzeichen",
        "name",
        "hersteller",
        "modell",
        "notiz",
        "kommentar",
        "bemerkung",
        "bezeichnung",
        "ort_name",
        "adresse",
        "durchgefuehrt_von",
        "material",
        "benutzer_id",
        "erstellt_von",
        "geaendert_von",
        "pfad",
    }
)
