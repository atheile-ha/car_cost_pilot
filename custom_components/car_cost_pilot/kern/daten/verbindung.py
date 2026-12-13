"""Eine Verbindung in einem eigenen Thread, Startprüfung und Pause für Sicherungen."""

from __future__ import annotations

import logging
import sqlite3
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from . import migrationen
from .fehler import DatenbankFehler, StartpruefungFehler, UngueltigeDaten

_LOG = logging.getLogger(__name__)
_MINDESTVERSION = (3, 37, 0)


class Datenbank:
    """Zugang zur Datenbank; nur der eigene Thread benutzt die Verbindung."""

    def __init__(self, pfad: Path, uhr: Callable[[], datetime] | None = None) -> None:
        self._pfad = Path(pfad)
        self._uhr = uhr or migrationen.jetzt
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="car_cost_pilot_db"
        )
        self._verbindung: sqlite3.Connection | None = None
        self._offen = False
        self._schloss = threading.Lock()
        self._weiter = threading.Event()

    # ------------------------------------------------------------ im Aufrufer
    def oeffnen(self) -> None:
        """Prüfen, migrieren und verbinden (blockierend)."""
        try:
            self._executor.submit(self._starten).result()
        except (OSError, sqlite3.Error) as err:
            self._executor.shutdown()
            fehler = StartpruefungFehler("Die Datenbank kann nicht geöffnet werden.")
            raise fehler from err
        except BaseException:
            self._executor.shutdown()
            raise
        self._offen = True

    def ausfuehren(self, funktion: Callable[[sqlite3.Connection], Any]) -> Future:
        """`funktion(verbindung)` als eine Transaktion im Datenbank-Thread."""
        with self._schloss:
            if self._offen:
                return self._executor.submit(self._auftrag, funktion)
        abgelehnt: Future = Future()
        abgelehnt.set_exception(DatenbankFehler("Die Datenbank ist nicht geöffnet."))
        return abgelehnt

    def sicherung_vorbereiten(
        self, hoechstdauer: timedelta = timedelta(minutes=30)
    ) -> None:
        """WAL leeren und neue Aufträge anhalten (blockierend).

        Endet mit `sicherung_beenden` oder nach `hoechstdauer`; nicht schachtelbar.
        """
        self._weiter.clear()
        with self._schloss:
            if not self._offen:
                raise DatenbankFehler("Die Datenbank ist nicht geöffnet.")
            pruefpunkt = self._executor.submit(self._checkpoint)
            self._executor.submit(self._weiter.wait, hoechstdauer.total_seconds())
        try:
            pruefpunkt.result()
        except sqlite3.Error as err:
            # Ohne Prüfpunkt findet keine Sicherung statt: nicht angehalten lassen.
            self._weiter.set()
            raise DatenbankFehler(
                "Die Datenbank konnte nicht für die Sicherung vorbereitet werden."
            ) from err

    def sicherung_beenden(self) -> None:
        """Angehaltene Aufträge weiterlaufen lassen."""
        self._weiter.set()

    def schliessen(self) -> None:
        """Auf laufende Aufträge warten und schließen (blockierend)."""
        with self._schloss:
            if not self._offen:
                return
            self._offen = False
        self._weiter.set()
        try:
            self._executor.submit(self._beenden).result()
        except sqlite3.Error as err:
            raise DatenbankFehler(
                "Die Datenbank konnte nicht sauber geschlossen werden."
            ) from err
        finally:
            self._executor.shutdown()

    # ------------------------------------------------------ im Datenbank-Thread
    def _starten(self) -> None:
        if sqlite3.sqlite_version_info < _MINDESTVERSION:
            raise StartpruefungFehler("Die SQLite-Version ist zu alt.")
        self._pfad.parent.mkdir(parents=True, exist_ok=True)
        if self._pfad.exists():
            self._pruefen()
        migrationen.migrieren(self._pfad, uhr=self._uhr)
        verbindung = sqlite3.connect(self._pfad, isolation_level=None)
        try:
            verbindung.execute("PRAGMA foreign_keys = ON")
            verbindung.execute("PRAGMA journal_mode = WAL").fetchall()
        except BaseException:
            verbindung.close()
            raise
        self._verbindung = verbindung

    def _pruefen(self) -> None:
        ergebnis: list = []
        ursache: sqlite3.DatabaseError | None = None
        adresse = f"{self._pfad.resolve().as_uri()}?mode=rw"
        try:
            with closing(sqlite3.connect(adresse, uri=True)) as verbindung:
                ergebnis = verbindung.execute("PRAGMA quick_check").fetchall()
        except sqlite3.DatabaseError as err:
            ursache = err
        if ergebnis != [("ok",)]:
            _LOG.error("Die Prüfung der Datenbank beim Start ist fehlgeschlagen")
            raise StartpruefungFehler("Die Datenbank ist beschädigt.") from ursache

    def _auftrag(self, funktion: Callable[[sqlite3.Connection], Any]) -> Any:
        verbindung = self._verbindung
        verbindung.execute("BEGIN IMMEDIATE")
        try:
            ergebnis = funktion(verbindung)
            verbindung.commit()
        except sqlite3.IntegrityError as err:
            verbindung.rollback()
            raise UngueltigeDaten("Die Daten verletzen eine Regel.") from err
        except BaseException:
            verbindung.rollback()
            raise
        return ergebnis

    def _checkpoint(self) -> None:
        self._verbindung.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()

    def _beenden(self) -> None:
        try:
            self._checkpoint()
        finally:
            self._verbindung.close()
