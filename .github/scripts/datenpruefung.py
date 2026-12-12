#!/usr/bin/env python3
"""Datenprüfung des Repositorys (lokal und in der CI).

Bricht mit Fehlercode 1 ab, wenn
  1. Excel-, CSV-, Datenbank-, Import- oder Exportdateien verfolgt werden,
  2. Pfade verfolgt werden, die nur lokal liegen dürfen,
  3. eine Textdatei eine FIN-ähnliche Zeichenkette enthält,
  4. eine Textdatei oder die letzte Commit-Nachricht Hinweise auf den
     KI-Assistenten enthält,
  5. der Demodatensatz nicht als synthetisch gekennzeichnet ist.

Geprüft werden verfolgte und noch nicht verfolgte, nicht ignorierte Dateien.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]

VERBOTENE_ENDUNGEN = {
    ".xlsx",
    ".xlsm",
    ".xls",
    ".csv",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".db-wal",
    ".db-shm",
}
# Import- und Exportdateien (Muster wie in .gitignore, in allen Ordnern).
VERBOTENE_NAMEN = re.compile(
    r"(?:(?:import|export)_.*|.*_(?:import|export))\.json", re.IGNORECASE
)

# Begriffe werden aus Teilen zusammengesetzt, damit dieses Skript sie nicht selbst enthält.
_A = "clau" + "de"
_B = "anthro" + "pic"
KI_BEGRIFFE = re.compile(rf"{_A}|{_B}", re.IGNORECASE)

LOKALE_PFADE = ("docs/", "." + _A + "/", "tests/steuerung/")
LOKALE_DATEIEN = {_A.upper() + ".md", ".mcp.json", "." + _A + "ignore"}

# Kein Inhaltsscan für eingebettete Fremdbibliotheken, Sperrdateien und dieses Skript.
OHNE_INHALTSPRUEFUNG_PRAEFIX = (
    "custom_components/car_cost_pilot/frontend/vendor/",
    "node_modules/",
)
OHNE_INHALTSPRUEFUNG_NAMEN = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}
DIESES_SKRIPT = ".github/scripts/datenpruefung.py"
MAX_GROESSE = 2_000_000

# FIN: 17 Zeichen, ohne I, O, Q; mindestens eine Ziffer und ein Buchstabe.
FIN = re.compile(
    r"\b(?=[A-HJ-NPR-Z0-9]*\d)(?=[A-HJ-NPR-Z0-9]*[A-HJ-NPR-Z])[A-HJ-NPR-Z0-9]{17}\b"
)


def dateien() -> list[str]:
    """Verfolgte und neue, nicht ignorierte Dateien (Pfade mit /)."""
    ausgabe = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=WURZEL,
        check=True,
        capture_output=True,
    ).stdout.decode("utf-8")
    return sorted({p for p in ausgabe.split("\0") if p})


def letzte_commit_nachricht() -> str:
    ergebnis = subprocess.run(
        ["git", "log", "-1", "--format=%B"],
        cwd=WURZEL,
        capture_output=True,
    )
    return (
        ergebnis.stdout.decode("utf-8", errors="replace")
        if ergebnis.returncode == 0
        else ""
    )


def pruefe() -> list[str]:
    fehler: list[str] = []
    for pfad in dateien():
        datei = WURZEL / pfad
        if not datei.is_file():
            continue
        name = datei.name
        if datei.suffix.lower() in VERBOTENE_ENDUNGEN:
            fehler.append(f"{pfad}: Dateityp darf nicht im Repository liegen")
        if VERBOTENE_NAMEN.fullmatch(name):
            fehler.append(f"{pfad}: Import- und Exportdateien dürfen nicht hinein")
        if pfad.startswith(LOKALE_PFADE) or pfad in LOKALE_DATEIEN:
            fehler.append(f"{pfad}: Pfad darf nur lokal liegen (nicht verfolgen)")
        if (
            pfad == DIESES_SKRIPT
            or pfad.startswith(OHNE_INHALTSPRUEFUNG_PRAEFIX)
            or name in OHNE_INHALTSPRUEFUNG_NAMEN
            or datei.stat().st_size > MAX_GROESSE
        ):
            continue
        try:
            text = datei.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if FIN.search(text):
            fehler.append(f"{pfad}: enthält eine FIN-ähnliche Zeichenkette")
        if KI_BEGRIFFE.search(text):
            fehler.append(f"{pfad}: enthält einen Hinweis auf den KI-Assistenten")

    if KI_BEGRIFFE.search(letzte_commit_nachricht()):
        fehler.append(
            "letzte Commit-Nachricht: enthält einen Hinweis auf den KI-Assistenten"
        )

    demo = WURZEL / "demodaten" / "demodaten.json"
    if demo.is_file():
        try:
            inhalt = json.loads(demo.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            fehler.append("demodaten/demodaten.json: kein gültiges JSON")
        else:
            if not (isinstance(inhalt, dict) and inhalt.get("synthetisch") is True):
                fehler.append(
                    'demodaten/demodaten.json: Kennzeichnung "synthetisch": true fehlt'
                )
    return fehler


def main() -> int:
    fehler = pruefe()
    if fehler:
        print("Datenprüfung fehlgeschlagen:", file=sys.stderr)
        for zeile in fehler:
            print(f"  - {zeile}", file=sys.stderr)
        return 1
    print("Datenprüfung bestanden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
