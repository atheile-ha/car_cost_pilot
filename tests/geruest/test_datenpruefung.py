"""Datenprüfung des Repositorys (Umsetzungsplan §4.7 und §4.9).

Die Prüfung muss abbrechen bei Excel-, CSV-, Datenbank-, Import- und Exportdateien,
bei verfolgten Pfaden, die nur lokal liegen dürfen, bei FIN-ähnlichen Zeichenketten,
bei gesperrten Begriffen in Textdateien und Commit-Nachrichten sowie bei einem
Demodatensatz ohne Kennzeichnung "synthetisch": true.

Gesperrte Begriffe und FIN-Beispiele werden aus Teilen zusammengesetzt, damit diese
Datei die Prüfung des Repositorys nicht selbst auslöst.
"""

from __future__ import annotations

import importlib.util
import json
import os
import runpy
import subprocess
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[2]
SKRIPT = WURZEL / ".github" / "scripts" / "datenpruefung.py"

BEGRIFF_A = "clau" + "de"
BEGRIFF_B = "anthro" + "pic"
# Erfundene, FIN-ähnliche Zeichenkette (17 Zeichen, ohne I, O, Q).
FIN_BEISPIEL = "ZFA" + "31200" + "000" + "123456"

GIT_UMGEBUNG = {
    **os.environ,
    "GIT_AUTHOR_NAME": "Testperson",
    "GIT_AUTHOR_EMAIL": "testperson@example.invalid",
    "GIT_COMMITTER_NAME": "Testperson",
    "GIT_COMMITTER_EMAIL": "testperson@example.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}


def _lade_modul():
    spec = importlib.util.spec_from_file_location("datenpruefung_unter_test", SKRIPT)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


@pytest.fixture
def pruefung():
    """Frisch geladenes Prüfskript."""
    return _lade_modul()


def _git(verzeichnis: Path, *argumente: str) -> None:
    subprocess.run(
        ["git", *argumente],
        cwd=verzeichnis,
        check=True,
        capture_output=True,
        env=GIT_UMGEBUNG,
    )


def _schreibe(wurzel: Path, pfad: str, inhalt: str | bytes) -> Path:
    datei = wurzel / pfad
    datei.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(inhalt, bytes):
        datei.write_bytes(inhalt)
    else:
        datei.write_text(inhalt, encoding="utf-8")
    return datei


@pytest.fixture
def repo(tmp_path: Path, pruefung, monkeypatch) -> Path:
    """Leeres Git-Repository als Prüfgegenstand."""
    _git(tmp_path, "init", "-q")
    monkeypatch.setattr(pruefung, "WURZEL", tmp_path)
    return tmp_path


def _fehler_zu(fehler: list[str], pfad: str) -> list[str]:
    return [eintrag for eintrag in fehler if eintrag.startswith(f"{pfad}:")]


def test_sauberes_repository_ohne_commit_besteht(repo, pruefung):
    _schreibe(repo, "README.md", "Car Cost Pilot\n")
    _schreibe(repo, "custom_components/car_cost_pilot/manifest.json", "{}\n")
    _schreibe(repo, "custom_components/car_cost_pilot/__init__.py", "X = 1\n")
    _schreibe(repo, "tests/test_beispiel.py", "def test_x():\n    pass\n")
    _schreibe(repo, "demodaten/demodaten.json", '{"synthetisch": true}\n')
    assert pruefung.pruefe() == []


@pytest.mark.parametrize(
    "pfad",
    [
        "tabelle.xlsx",
        "makro.xlsm",
        "alt.xls",
        "daten/fahrten.csv",
        "fahrten.db",
        "fahrten.db-wal",
        "fahrten.db-shm",
        "daten.sqlite",
        "daten.sqlite3",
        "unterordner/GROSS.XLSX",
    ],
)
def test_verbotene_dateitypen_brechen_ab(repo, pruefung, pfad):
    _schreibe(repo, pfad, "a;b\n")
    assert len(_fehler_zu(pruefung.pruefe(), pfad)) == 1


@pytest.mark.parametrize(
    "pfad",
    [
        "import_fahrzeuge.json",
        "export_2030.json",
        "daten/fahrzeuge_import.json",
        "daten/fahrzeuge_export.json",
    ],
)
def test_import_und_exportdateien_brechen_ab(repo, pruefung, pfad):
    _schreibe(repo, pfad, '{"fahrzeuge": []}\n')
    assert len(_fehler_zu(pruefung.pruefe(), pfad)) == 1


@pytest.mark.parametrize(
    "pfad",
    [
        "docs/stand.md",
        "docs/arbeitspakete/AP00.md",
        BEGRIFF_A.upper() + ".md",
        "." + BEGRIFF_A + "/settings.json",
        "tests/steuerung/test_lokal.py",
    ],
)
def test_lokale_pfade_brechen_ab(repo, pruefung, pfad):
    _schreibe(repo, pfad, "Inhalt\n")
    assert len(_fehler_zu(pruefung.pruefe(), pfad)) == 1


def test_lokale_pfade_brechen_auch_verfolgt_ab(repo, pruefung):
    pfad = "docs/stand.md"
    _schreibe(repo, pfad, "Inhalt\n")
    _git(repo, "add", "-f", pfad)
    _git(repo, "commit", "-q", "-m", "Stand")
    assert len(_fehler_zu(pruefung.pruefe(), pfad)) == 1


def test_fin_in_textdatei_bricht_ab(repo, pruefung):
    _schreibe(repo, "notizen.md", f"Fahrzeug {FIN_BEISPIEL} gekauft\n")
    assert len(_fehler_zu(pruefung.pruefe(), "notizen.md")) == 1


@pytest.mark.parametrize(
    "inhalt",
    [
        # SHA-256-Prüfsumme (64 Hexadezimalzeichen, klein)
        "0123456789abcdef" * 4,
        # Commit-Kennung in Großbuchstaben (40 Zeichen)
        "0123456789ABCDEF" * 2 + "01234567",
        # 16 und 18 Zeichen sind keine FIN
        FIN_BEISPIEL[:16],
        FIN_BEISPIEL + "7",
        # I, O und Q kommen in einer FIN nicht vor
        "ZFO" + FIN_BEISPIEL[3:],
        # nur Ziffern bzw. nur Buchstaben
        "1" * 17,
        "ABCDEFGHJKLMNPRST",
    ],
)
def test_keine_fin_kein_fehlalarm(repo, pruefung, inhalt):
    _schreibe(repo, "werte.txt", f"wert {inhalt} ende\n")
    assert pruefung.pruefe() == []


@pytest.mark.parametrize(
    "pfad",
    [
        "custom_components/car_cost_pilot/frontend/vendor/lit/lit.js",
        "package-lock.json",
    ],
)
def test_fremdbibliotheken_und_sperrdatei_ohne_inhaltspruefung(repo, pruefung, pfad):
    _schreibe(repo, pfad, f"// {FIN_BEISPIEL} {BEGRIFF_B}\n")
    assert pruefung.pruefe() == []


def test_fremdbibliothek_mit_verbotenem_dateityp_bricht_ab(repo, pruefung):
    pfad = "custom_components/car_cost_pilot/frontend/vendor/daten.csv"
    _schreibe(repo, pfad, "a;b\n")
    assert len(_fehler_zu(pruefung.pruefe(), pfad)) == 1


@pytest.mark.parametrize(
    "text",
    [
        f"Erstellt mit {BEGRIFF_A}\n",
        f"Erstellt mit {BEGRIFF_A.upper()}\n",
        f"Modell von {BEGRIFF_B.capitalize()}\n",
    ],
)
def test_gesperrter_begriff_in_textdatei_bricht_ab(repo, pruefung, text):
    pfad = "custom_components/car_cost_pilot/const.py"
    _schreibe(repo, pfad, f"# {text}")
    fehler = pruefung.pruefe()
    assert _fehler_zu(fehler, pfad) == [f"{pfad}: enthält einen gesperrten Begriff"]


def test_gesperrter_begriff_in_commit_nachricht_bricht_ab(repo, pruefung):
    _schreibe(repo, "README.md", "Car Cost Pilot\n")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-q", "-m", f"Gerüst\n\nCo-Authored-By: {BEGRIFF_A}")
    fehler = pruefung.pruefe()
    assert fehler == ["letzte Commit-Nachricht: enthält einen gesperrten Begriff"]


def test_meldungen_nennen_den_zweck_nicht(repo, pruefung):
    """AP3 H3: Meldungen und Beschreibung verraten nicht, worauf die Prüfung zielt."""
    _schreibe(repo, "notiz.md", f"{BEGRIFF_B}\n")
    _git(repo, "add", "notiz.md")
    _git(repo, "commit", "-q", "-m", f"Notiz {BEGRIFF_A}")
    for zeile in [*pruefung.pruefe(), pruefung.__doc__]:
        for wort in ("K" + "I", "Assis" + "tent", "künst" + "lich"):
            assert wort not in zeile
    assert (
        "bei gesperrten Begriffen in Textdateien und Commit-Nachrichten"
        in pruefung.__doc__
    )


def test_sachliche_commit_nachricht_besteht(repo, pruefung):
    _schreibe(repo, "README.md", "Car Cost Pilot\n")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-q", "-m", "Projektgerüst")
    assert pruefung.pruefe() == []


@pytest.mark.parametrize(
    "inhalt",
    [
        "{}",
        '{"synthetisch": false}',
        '{"synthetisch": "true"}',
        '{"synthetisch": 1}',
        '[{"synthetisch": true}]',
        "{kein json",
        b"\xff\xfe\x00\x01",
    ],
)
def test_demodaten_ohne_kennzeichnung_brechen_ab(repo, pruefung, inhalt):
    _schreibe(repo, "demodaten/demodaten.json", inhalt)
    assert len(_fehler_zu(pruefung.pruefe(), "demodaten/demodaten.json")) == 1


def test_geloeschte_verfolgte_datei_wird_uebergangen(repo, pruefung):
    datei = _schreibe(repo, "entfernt.md", "Inhalt\n")
    _git(repo, "add", "entfernt.md")
    _git(repo, "commit", "-q", "-m", "Datei")
    datei.unlink()
    assert pruefung.pruefe() == []


def test_binaerdatei_wird_ohne_abbruch_uebergangen(repo, pruefung):
    _schreibe(repo, "bild.png", b"\x89PNG\r\n\x1a\n\xff\xfe\xfd")
    assert pruefung.pruefe() == []


def test_ignorierte_dateien_werden_nicht_geprueft(repo, pruefung):
    _schreibe(repo, ".gitignore", "/lokal/\n")
    _schreibe(repo, "lokal/tabelle.xlsx", "x")
    assert pruefung.pruefe() == []


def test_hauptprogramm_meldet_fehler(repo, pruefung, capsys):
    _schreibe(repo, "tabelle.xlsx", "x")
    assert pruefung.main() == 1
    ausgabe = capsys.readouterr()
    assert "tabelle.xlsx" in ausgabe.err
    assert ausgabe.out == ""


def test_hauptprogramm_meldet_erfolg(repo, pruefung, capsys):
    _schreibe(repo, "README.md", "Car Cost Pilot\n")
    assert pruefung.main() == 0
    ausgabe = capsys.readouterr()
    assert "bestanden" in ausgabe.out
    assert ausgabe.err == ""


def test_repository_besteht_die_datenpruefung(capsys):
    """Das echte Repository (verfolgte und neue Dateien) besteht die Prüfung."""
    with pytest.raises(SystemExit) as ende:
        runpy.run_path(str(SKRIPT), run_name="__main__")
    assert ende.value.code == 0, capsys.readouterr().err


def test_demodaten_im_repository_sind_gekennzeichnet():
    demo = WURZEL / "demodaten" / "demodaten.json"
    inhalt = json.loads(demo.read_text(encoding="utf-8")) if demo.exists() else None
    assert inhalt is None or inhalt.get("synthetisch") is True
