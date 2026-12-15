"""AP7a Teil B2: `dev/demodaten-einspielen.sh` mit Zeitgrenzen, `--ja` und ohne Terminal.

Ein Ersatz für `curl` zeichnet die Aufrufe auf; es gibt kein Netzwerk.
"""

from __future__ import annotations

import json
import os
import pty
import shutil
import subprocess
import time
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[2]
SKRIPT = WURZEL / "dev" / "demodaten-einspielen.sh"
TOKEN = "erfundenes-testtoken-4711"
OHNE_TERMINAL = "Keine Eingabe möglich. Im Ubuntu-Terminal starten oder --ja verwenden."


def _bericht(neu: int, gueltig: bool) -> dict:
    tabellen = {"fahrzeug": {"neu": neu, "unveraendert": 2, "konflikt": 0, "fehler": 0}}
    return {
        "gueltig": gueltig,
        "synthetisch": True,
        "tabellen": tabellen,
        "meldungen": [],
    }


@pytest.fixture
def umfeld(tmp_path):
    ordner = tmp_path / "stub"
    ordner.mkdir()
    protokoll = tmp_path / "curl-aufrufe.txt"
    antwort = tmp_path / "antwort.json"
    stub = ordner / "curl"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        'printf "AUFRUF\\n" >> "$STUB_PROTOKOLL"\n'
        'printf "%s\\n" "$@" >> "$STUB_PROTOKOLL"\n'
        "cat >/dev/null\n"
        'if [ -n "${STUB_ENDE:-}" ]; then exit "$STUB_ENDE"; fi\n'
        "while [ $# -gt 0 ]; do\n"
        '  if [ "$1" = "-o" ]; then cp "$STUB_ANTWORT" "$2"; fi\n'
        "  shift\n"
        "done\n"
        "printf 200\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)

    def vorbereiten(neu=3, gueltig=True, adresse=None, ende=None) -> dict:
        bericht = _bericht(neu, gueltig)
        antwort.write_text(
            json.dumps(
                {
                    "import_id": "x",
                    "gueltig_bis": "2030-01-01",
                    "pruefbericht": bericht,
                    "service_response": bericht["tabellen"],
                }
            ),
            encoding="utf-8",
        )
        umgebung = {
            "PATH": f"{ordner}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(tmp_path),
            "HA_TOKEN": TOKEN,
            "STUB_PROTOKOLL": str(protokoll),
            "STUB_ANTWORT": str(antwort),
        }
        if adresse:
            umgebung["HA_URL"] = adresse
        if ende is not None:
            umgebung["STUB_ENDE"] = str(ende)
        return umgebung

    def aufrufe() -> list[list[str]]:
        if not protokoll.exists():
            return []
        text = protokoll.read_text(encoding="utf-8")
        return [teil.splitlines() for teil in text.split("AUFRUF\n")[1:]]

    return vorbereiten, aufrufe, tmp_path


def _lauf_ohne_terminal(umgebung, argumente, tmp_path, frist=5.0):
    """Standardeingabe ist eine offene Röhre, die nie beschrieben oder geschlossen wird."""
    prozess = subprocess.Popen(  # noqa: S603
        [shutil.which("bash"), str(SKRIPT), *argumente],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=umgebung,
        cwd=tmp_path,
        text=True,
    )
    try:
        ausgabe, fehler = prozess.communicate(timeout=frist)
    except subprocess.TimeoutExpired:
        prozess.kill()
        prozess.communicate()
        pytest.fail("Das Skript wartet auf eine Eingabe, statt abzubrechen.")
    return prozess.returncode, ausgabe, fehler


def _lauf_mit_terminal(umgebung, argumente, tmp_path, antwort: str):
    """Skript an einem Pseudoterminal starten, die Rückfrage abwarten und beantworten."""
    master, slave = pty.openpty()
    prozess = subprocess.Popen(  # noqa: S603
        [shutil.which("bash"), str(SKRIPT), *argumente],
        stdin=slave,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=umgebung,
        cwd=tmp_path,
    )
    os.close(slave)
    try:
        os.write(master, antwort.encode())
        ausgabe, fehler = prozess.communicate(timeout=20)
    finally:
        if prozess.poll() is None:
            prozess.kill()
        os.close(master)
    return prozess.returncode, ausgabe.decode() + fehler.decode()


def _lauf(umgebung, argumente, tmp_path):
    return subprocess.run(  # noqa: S603
        [shutil.which("bash"), str(SKRIPT), *argumente],
        check=False,
        capture_output=True,
        text=True,
        env=umgebung,
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        timeout=30,
    )


# --------------------------------------------------------------------- Zeitgrenzen für curl
def test_b2_jeder_curl_aufruf_hat_beide_zeitgrenzen(umfeld):
    vorbereiten, aufrufe, tmp_path = umfeld
    ergebnis = _lauf(vorbereiten(neu=3), ("--ja",), tmp_path)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert len(aufrufe()) == 2
    for zeilen in aufrufe():
        assert "--connect-timeout" in zeilen
        assert zeilen[zeilen.index("--connect-timeout") + 1] == "5"
        assert "--max-time" in zeilen
        assert zeilen[zeilen.index("--max-time") + 1] == "60"


@pytest.mark.parametrize(
    "adresse", [None, "http://127.0.0.1:8124", "http://localhost:9000"]
)
def test_b2_zeitueberschreitung_wird_benannt(umfeld, adresse):
    vorbereiten, _aufrufe, tmp_path = umfeld
    umgebung = vorbereiten(adresse=adresse, ende=28)
    ergebnis = _lauf(umgebung, ("--ja",), tmp_path)
    ziel = adresse or "http://localhost:8123"
    assert ergebnis.returncode != 0
    assert f"Keine Antwort von {ziel} innerhalb von 60 Sekunden." in ergebnis.stderr
    assert "Keine Verbindung" not in ergebnis.stderr


def test_b2_anderer_curl_fehler_bleibt_verbindungsfehler(umfeld):
    vorbereiten, _aufrufe, tmp_path = umfeld
    ergebnis = _lauf(vorbereiten(ende=7), ("--ja",), tmp_path)
    assert ergebnis.returncode != 0
    assert "Keine Verbindung zu http://localhost:8123." in ergebnis.stderr
    assert "innerhalb von 60 Sekunden" not in ergebnis.stderr


# ------------------------------------------------------------------------------------ --ja
@pytest.mark.parametrize("ort", ["vor", "nach"])
def test_b2_ja_spielt_ohne_rueckfrage_ein(umfeld, ort):
    vorbereiten, aufrufe, tmp_path = umfeld
    datei = tmp_path / "eigene.json"
    datei.write_text("{}", encoding="utf-8")
    argumente = ("--ja", str(datei)) if ort == "vor" else (str(datei), "--ja")
    # Standardeingabe ist ein Terminal-loser Strom ohne Daten; eine Rückfrage wäre ein Fehler.
    ergebnis = _lauf(vorbereiten(neu=3), argumente, tmp_path)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert OHNE_TERMINAL not in ergebnis.stderr
    liste = aufrufe()
    assert len(liste) == 2
    assert any("import_ausfuehren" in zeile for zeile in liste[1])
    assert any(zeile.endswith(f"@{datei}") for zeile in liste[0])
    assert "Eingespielt:" in ergebnis.stdout


def test_b2_ja_ohne_datei_nimmt_die_demodaten(umfeld):
    vorbereiten, aufrufe, tmp_path = umfeld
    ergebnis = _lauf(vorbereiten(neu=3), ("--ja",), tmp_path)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert any(zeile.endswith("demodaten/demodaten.json") for zeile in aufrufe()[0]), (
        aufrufe()[0]
    )


def test_b2_ja_mit_ungueltiger_vorschau_spielt_nichts_ein(umfeld):
    vorbereiten, aufrufe, tmp_path = umfeld
    ergebnis = _lauf(vorbereiten(neu=3, gueltig=False), ("--ja",), tmp_path)
    assert ergebnis.returncode != 0
    assert "Die Datei lässt sich nicht einspielen." in ergebnis.stderr
    liste = aufrufe()
    assert len(liste) == 1
    assert not any("import_ausfuehren" in zeile for zeile in liste[0])


def test_b2_ja_mit_fremder_adresse_wird_abgelehnt(umfeld):
    vorbereiten, aufrufe, tmp_path = umfeld
    umgebung = vorbereiten(adresse="http://example.invalid:8123")
    ergebnis = _lauf(umgebung, ("--ja",), tmp_path)
    assert ergebnis.returncode != 0
    assert "eigenen Rechner" in ergebnis.stderr
    assert aufrufe() == []


def test_b2_ja_ohne_neue_zeilen_meldet_unveraendert(umfeld):
    vorbereiten, aufrufe, tmp_path = umfeld
    ergebnis = _lauf(vorbereiten(neu=0), ("--ja",), tmp_path)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert len(aufrufe()) == 1


# ------------------------------------------------------------------------ ohne Terminal
def test_b2_ohne_terminal_und_ohne_ja_bricht_sofort_ab(umfeld):
    vorbereiten, aufrufe, tmp_path = umfeld
    start = time.monotonic()
    code, _ausgabe, fehler = _lauf_ohne_terminal(vorbereiten(neu=3), (), tmp_path)
    assert time.monotonic() - start < 5
    assert code != 0
    assert OHNE_TERMINAL in fehler
    assert not any("import_ausfuehren" in zeile for a in aufrufe() for zeile in a)


def test_b2_ohne_terminal_wird_nichts_hochgeladen(umfeld):
    """Die Prüfung kommt vor dem ersten Netzaufruf: kein Token geht hinaus."""
    vorbereiten, aufrufe, tmp_path = umfeld
    _lauf_ohne_terminal(vorbereiten(neu=3), (), tmp_path)
    assert aufrufe() == []


# ------------------------------------------------------------------------- mit Terminal
def test_b2_rueckfrage_am_terminal_nein(umfeld):
    vorbereiten, aufrufe, tmp_path = umfeld
    code, text = _lauf_mit_terminal(vorbereiten(neu=3), (), tmp_path, "n\n")
    assert code == 0, text
    assert "3 neue Zeilen einspielen? (j/n)" in text
    assert "Nichts eingespielt." in text
    assert len(aufrufe()) == 1


def test_b2_rueckfrage_am_terminal_ja(umfeld):
    vorbereiten, aufrufe, tmp_path = umfeld
    code, text = _lauf_mit_terminal(vorbereiten(neu=3), (), tmp_path, "j\n")
    assert code == 0, text
    assert "Eingespielt:" in text
    assert len(aufrufe()) == 2


def test_b2_rueckfrage_wartet_hoechstens_60_sekunden():
    """Die Wartezeit der Rückfrage ist im Skript auf 60 Sekunden begrenzt.

    Ein Lauf in Echtzeit wäre eine Minute lang; geprüft wird die Zeile mit `read`.
    """
    zeilen = [
        z for z in SKRIPT.read_text(encoding="utf-8").splitlines() if "read " in z
    ]
    rueckfrage = [z for z in zeilen if "WAHL" in z]
    assert len(rueckfrage) == 1
    assert " -t 60" in rueckfrage[0]
    assert "Nichts eingespielt." in SKRIPT.read_text(encoding="utf-8")


# ------------------------------------------------------------------------- Aufrufhinweis
@pytest.mark.parametrize("option", ["--unbekannt", "-x", "--ja=1", "--JA"])
def test_b2_unbekannte_option_zeigt_aufrufhinweis(umfeld, option):
    vorbereiten, aufrufe, tmp_path = umfeld
    ergebnis = _lauf(vorbereiten(neu=3), (option,), tmp_path)
    assert ergebnis.returncode != 0
    assert "Aufruf:" in ergebnis.stderr
    assert "--ja" in ergebnis.stderr
    assert aufrufe() == []


def test_b2_zwei_dateien_zeigen_den_aufrufhinweis(umfeld):
    vorbereiten, aufrufe, tmp_path = umfeld
    ergebnis = _lauf(vorbereiten(neu=3), ("a.json", "b.json"), tmp_path)
    assert ergebnis.returncode != 0
    assert "Aufruf:" in ergebnis.stderr
    assert aufrufe() == []
