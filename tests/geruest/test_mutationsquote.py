"""Auswertung der Mutationstests (Umsetzungsplan §3.9).

Ziel sind mindestens 95 % erkannte Mutanten. Nicht erkannte oder nicht geprüfte
Mutanten dürfen die Quote nicht verbessern; ohne ausgewertete Mutanten darf die
Prüfung nicht bestehen.
"""

from __future__ import annotations

import importlib.util
import io
import runpy
import sys
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[2]
SKRIPT = WURZEL / ".github" / "scripts" / "mutationsquote.py"


def _lade_modul():
    spec = importlib.util.spec_from_file_location("mutationsquote_unter_test", SKRIPT)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _zeilen(status: str, anzahl: int, start: int = 0) -> list[str]:
    return [
        f"    paket.rechnen.x_summe__mutmut_{start + nummer}: {status}"
        for nummer in range(1, anzahl + 1)
    ]


def _aufruf(monkeypatch, eingabe: str, *argumente: str) -> int:
    monkeypatch.setattr(sys, "argv", ["mutationsquote.py", *argumente])
    monkeypatch.setattr(sys, "stdin", io.StringIO(eingabe))
    with pytest.raises(SystemExit) as ende:
        runpy.run_path(str(SKRIPT), run_name="__main__")
    return ende.value.code


def test_erkannte_und_nicht_erkannte_mutanten():
    modul = _lade_modul()
    zeilen = [
        "Kopfzeile ohne Status",
        "",
        *_zeilen("killed", 2, 0),
        *_zeilen("timeout", 1, 10),
        *_zeilen("segfault", 1, 20),
        *_zeilen("survived", 3, 30),
        *_zeilen("suspicious", 1, 40),
        *_zeilen("no tests", 1, 50),
        *_zeilen("not checked", 1, 60),
        *_zeilen("skipped", 5, 70),
    ]
    assert modul.berechne(zeilen) == (4, 6)


def test_status_ohne_beachtung_der_schreibweise():
    modul = _lade_modul()
    assert modul.berechne(["a__mutmut_1: Killed", "a__mutmut_2: SURVIVED"]) == (1, 1)


def test_quote_genau_an_der_schwelle_besteht(monkeypatch, capsys):
    eingabe = "\n".join([*_zeilen("killed", 19), *_zeilen("survived", 1, 100)])
    assert _aufruf(monkeypatch, eingabe) == 0
    assert "95.00 %" in capsys.readouterr().out


def test_quote_unter_der_schwelle_scheitert(monkeypatch, capsys):
    eingabe = "\n".join([*_zeilen("killed", 94), *_zeilen("survived", 6, 100)])
    assert _aufruf(monkeypatch, eingabe) == 1
    assert "94.00 %" in capsys.readouterr().out


def test_nicht_gepruefte_mutanten_senken_die_quote(monkeypatch):
    eingabe = "\n".join([*_zeilen("killed", 19), *_zeilen("not checked", 2, 100)])
    assert _aufruf(monkeypatch, eingabe) == 1


def test_mindestquote_als_argument(monkeypatch):
    eingabe = "\n".join([*_zeilen("killed", 94), *_zeilen("survived", 6, 100)])
    assert _aufruf(monkeypatch, eingabe, "--min", "90") == 0


def test_ohne_ausgewertete_mutanten_scheitert(monkeypatch, capsys):
    eingabe = "\n".join(["keine passende Zeile", *_zeilen("skipped", 3)])
    assert _aufruf(monkeypatch, eingabe) not in (0, None)
    assert capsys.readouterr().err != ""
