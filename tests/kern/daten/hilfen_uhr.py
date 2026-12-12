"""Feste Uhr für die Tests der Datenbankschicht (ohne Abhängigkeit von der Schicht)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

ZEIT = datetime(2030, 3, 1, 9, 15, tzinfo=UTC)


class FesteUhr:
    """Einstellbare Uhr für die Schicht (liefert Zeit mit Zeitzone)."""

    def __init__(self, zeit: datetime = ZEIT) -> None:
        self.zeit = zeit

    def __call__(self) -> datetime:
        return self.zeit

    def weiter(self, **dauer) -> None:
        self.zeit = self.zeit + timedelta(**dauer)
