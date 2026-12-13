"""Feste Werte der Integration."""

from typing import Final

DOMAIN: Final = "car_cost_pilot"
TITEL: Final = "Car Cost Pilot"

# Täglicher Lauf in der Ortszeit von Home Assistant
TAGESLAUF_STUNDE: Final = 3
TAGESLAUF_MINUTE: Final = 23
# Neuer Versuch, wenn der Lauf in eine Sicherungspause fällt
TAGESLAUF_WIEDERHOLUNG_MINUTEN: Final = 60

# Import und Export
IMPORT_MAX_BYTES: Final = 20 * 1024 * 1024
VORSCHAU_GUELTIG_MINUTEN: Final = 15
EXPORT_GUELTIG_SEKUNDEN: Final = 60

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
