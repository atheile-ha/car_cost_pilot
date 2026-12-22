"""AP5: Demodatensatz, Einspielskript, Manifest und Schichtung."""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
from collections import Counter
from datetime import date, datetime
from itertools import pairwise
from pathlib import Path

import pytest
from awesomeversion import AwesomeVersion

from tests import demodaten_erzeugen

WURZEL = Path(__file__).resolve().parents[2]
INTEGRATION = WURZEL / "custom_components" / "car_cost_pilot"
DEMODATEN = WURZEL / "demodaten" / "demodaten.json"
SKRIPT = WURZEL / "dev" / "demodaten-einspielen.sh"


@pytest.fixture(scope="module")
def demo() -> dict:
    return json.loads(DEMODATEN.read_text(encoding="utf-8"))


def _je_fahrzeug(demo: dict, tabelle: str) -> dict[str, list]:
    ergebnis = {z["id"]: [] for z in demo["tabellen"]["fahrzeug"]}
    for zeile in demo["tabellen"][tabelle]:
        ergebnis[zeile["fahrzeug_id"]].append(zeile)
    return ergebnis


def test_kopf(demo):
    assert (demo["format"], demo["version"], demo["schema_version"]) == (
        "car_cost_pilot",
        1,
        5,
    )
    assert demo["synthetisch"] is True
    assert demo["tabellen"]["berechtigung"] == []


def _je_name(demo: dict, tabelle: str) -> dict[str, list]:
    namen = {z["id"]: z["name"] for z in demo["tabellen"]["fahrzeug"]}
    return {namen[k]: v for k, v in _je_fahrzeug(demo, tabelle).items()}


HAUPTFAHRZEUGE = ("Musterkombi", "Stadtflitzer")


def test_fuenf_aktive_fahrzeuge_und_ein_verkauftes(demo):
    fahrzeuge = {f["name"]: f for f in demo["tabellen"]["fahrzeug"]}
    assert set(fahrzeuge) == {
        "Musterkombi",
        "Stadtflitzer",
        "Pendlerlimousine",
        "Stromer",
        "Altwagen",
        "Erdgaskombi",
    }
    assert {n: f["antrieb"] for n, f in fahrzeuge.items()} == {
        "Musterkombi": "verbrenner",
        "Stadtflitzer": "verbrenner",
        "Pendlerlimousine": "phev",
        "Stromer": "elektro",
        "Altwagen": "verbrenner",
        "Erdgaskombi": "verbrenner",
    }
    assert fahrzeuge["Stadtflitzer"]["kraftstoffart"] == "diesel"
    assert fahrzeuge["Pendlerlimousine"]["kraftstoffart"] == "diesel"
    assert fahrzeuge["Erdgaskombi"]["kraftstoffart"] == "cng"
    assert all(f.get("fin") is None for f in fahrzeuge.values())
    besitze = _je_name(demo, "besitz")
    for name, liste in besitze.items():
        erwartet = "leasing_miete" if name == "Stromer" else "kauf"
        assert [b["art"] for b in liste] == [erwartet], name
    assert besitze["Altwagen"][0]["verkaufspreis_cent"] is not None
    assert besitze["Altwagen"][0]["ende"] is not None
    assert besitze["Stromer"][0]["rate_cent"] is not None
    for name in ("Musterkombi", "Stadtflitzer", "Pendlerlimousine", "Erdgaskombi"):
        assert besitze[name][0]["ende"] is None


def test_rund_zwei_jahre_tankungen(demo):
    tankungen = _je_name(demo, "tankung")
    for name, liste in tankungen.items():
        zeiten = sorted(datetime.fromisoformat(t["zeitpunkt"]) for t in liste)
        if zeiten:
            assert zeiten[-1].date() <= date(2026, 12, 13), name
        km = [t["km"] for t in sorted(liste, key=lambda t: t["zeitpunkt"])]
        assert km == sorted(km) and len(set(km)) == len(km), name
    for name in HAUPTFAHRZEUGE:
        assert 40 <= len(tankungen[name]) <= 60
        zeiten = sorted(datetime.fromisoformat(t["zeitpunkt"]) for t in tankungen[name])
        assert 600 <= (zeiten[-1] - zeiten[0]).days <= 800
    assert tankungen["Pendlerlimousine"]
    assert not tankungen["Stromer"]


def test_kostenposten_mit_positionen(demo):
    posten = _je_name(demo, "kostenposten")
    for name in HAUPTFAHRZEUGE:
        assert 15 <= len(posten[name]) <= 25
    for name, liste in posten.items():
        assert liste, name
        for p in (p for p in liste if p.get("positionen")):
            assert sum(x["betrag_cent"] for x in p["positionen"]) == p["betrag_cent"]
    for name in HAUPTFAHRZEUGE:
        assert any(p.get("positionen") for p in posten[name])


def test_regeln_restwerte_listen_einstellungen(demo):
    regeln = _je_name(demo, "regel")
    for name in HAUPTFAHRZEUGE:
        assert Counter(r["modus"] for r in regeln[name]) == {
            "automatisch": 1,
            "bestaetigung": 1,
        }
    for name, liste in regeln.items():
        assert {r["modus"] for r in liste} <= {"automatisch", "bestaetigung"}, name
    restwerte = _je_name(demo, "restwert")
    for name, liste in restwerte.items():
        if name != "Stromer":
            assert liste, name
    schluessel = {e["schluessel"] for e in demo["tabellen"]["einstellung"]}
    assert {
        "auswahl_tags",
        "auswahl_unterarten",
        "auswahl_kraftstoffsorten",
        "papierkorb_tage",
        "protokoll_monate",
    } <= schluessel


def test_demodaten_entsprechen_dem_erzeuger(tmp_path):
    ziel = tmp_path / "demodaten.json"
    demodaten_erzeugen.schreiben(ziel)
    assert ziel.read_text(encoding="utf-8") == DEMODATEN.read_text(encoding="utf-8")


def test_datenpruefung_des_repositorys():
    ergebnis = subprocess.run(
        ["python3", str(WURZEL / ".github" / "scripts" / "datenpruefung.py")],
        check=False,
        capture_output=True,
        text=True,
        cwd=WURZEL,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr


# ------------------------------------------------------------------ Einspielskript
def test_einspielskript():
    text = SKRIPT.read_text(encoding="utf-8")
    for teil in (
        "demodaten/demodaten.json",
        "HA_TOKEN",
        "ha-test/token",
        "http://localhost:8123",
        "api/car_cost_pilot/import",
        "car_cost_pilot/import_ausfuehren",
        "return_response",
        "(j/n)",
        "curl",
        "python3",
    ):
        assert teil in text, teil
    assert "eyJ" not in text  # kein Token im Repository
    bash = shutil.which("bash")
    ergebnis = subprocess.run(
        [bash, "-n", str(SKRIPT)], check=False, capture_output=True, text=True
    )
    assert ergebnis.returncode == 0, ergebnis.stderr


# ----------------------------------- Sicherheitsprüfung AP5, Befund N4 (Einspielskript)
# AP05 Teil C: `dev/demodaten-einspielen.sh [Datei]` (Standard demodaten/demodaten.json),
# Hochladen an `http://localhost:8123`. Das Token darf nur dorthin gehen.
ABGESPIELT = {
    "gueltig": True,
    "synthetisch": True,
    "tabellen": {"fahrzeug": {"neu": 0, "unveraendert": 2, "konflikt": 0, "fehler": 0}},
    "meldungen": [],
}
TOKEN = "erfundenes-testtoken-4711"


@pytest.fixture
def skriptlauf(tmp_path):
    """Skript mit einem Ersatz für `curl` ausführen; kein Netzwerk."""
    stub_ordner = tmp_path / "stub"
    stub_ordner.mkdir()
    protokoll = tmp_path / "curl-aufrufe.txt"
    antwort = tmp_path / "antwort.json"
    stub = stub_ordner / "curl"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        'printf "AUFRUF\\n" >> "$STUB_PROTOKOLL"\n'
        'printf "%s\\n" "$@" >> "$STUB_PROTOKOLL"\n'
        'cat >> "$STUB_PROTOKOLL.stdin"\n'
        "while [ $# -gt 0 ]; do\n"
        '  if [ "$1" = "-o" ]; then cp "$STUB_ANTWORT" "$2"; fi\n'
        "  shift\n"
        "done\n"
        "printf 200\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)

    def starten(
        *argumente: str,
        adresse: str | None = None,
        neu: int = 0,
        eingabe: str = "n\n",
    ):
        bericht = {
            **ABGESPIELT,
            "tabellen": {
                "fahrzeug": {"neu": neu, "unveraendert": 2, "konflikt": 0, "fehler": 0}
            },
        }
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
            "PATH": f"{stub_ordner}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(tmp_path),
            "HA_TOKEN": TOKEN,
            "STUB_PROTOKOLL": str(protokoll),
            "STUB_ANTWORT": str(antwort),
            "http_proxy": "http://proxy.invalid:3128",
            "HTTP_PROXY": "http://proxy.invalid:3128",
            "ALL_PROXY": "http://proxy.invalid:3128",
        }
        if adresse:
            umgebung["HA_URL"] = adresse
        ergebnis = subprocess.run(
            [shutil.which("bash"), str(SKRIPT), *argumente],
            check=False,
            capture_output=True,
            text=True,
            env=umgebung,
            input=eingabe,
            cwd=tmp_path,
            timeout=60,
        )
        aufrufe = protokoll.read_text(encoding="utf-8") if protokoll.exists() else ""
        return ergebnis, aufrufe

    return starten


def test_n4_standarddatei_und_adresse(skriptlauf):
    ergebnis, aufrufe = skriptlauf("--ja")
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert f"@{DEMODATEN}" in aufrufe
    assert "http://localhost:8123/api/car_cost_pilot/import" in aufrufe
    assert TOKEN not in aufrufe  # nie in den Argumenten (Prozessliste)


def test_n4_dateiargument_wird_verwendet(skriptlauf, tmp_path):
    eigene = tmp_path / "eigene.json"
    eigene.write_text("{}", encoding="utf-8")
    ergebnis, aufrufe = skriptlauf(str(eigene), "--ja")
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert f"@{eigene}" in aufrufe
    assert str(DEMODATEN) not in aufrufe


def test_n4_fehlende_datei_wird_nicht_gesendet(skriptlauf, tmp_path):
    ergebnis, aufrufe = skriptlauf(str(tmp_path / "gibt-es-nicht.json"))
    assert ergebnis.returncode != 0
    assert aufrufe == ""


@pytest.mark.parametrize(
    "adresse",
    [
        "http://example.org:8123",
        "http://192.0.2.10:8123",
        "http://localhost.example.org:8123",
        "http://localhost@example.org:8123",
        "ftp://localhost:8123",
    ],
)
def test_n4_fremde_adresse_bekommt_kein_token(skriptlauf, adresse):
    ergebnis, aufrufe = skriptlauf(adresse=adresse)
    assert ergebnis.returncode != 0
    assert aufrufe == ""


def test_n4_lokale_adresse_wird_angenommen(skriptlauf):
    ergebnis, aufrufe = skriptlauf("--ja", adresse="http://localhost:8123")
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert "http://localhost:8123/api/car_cost_pilot/import" in aufrufe


# Sicherheitsprüfung AP5, Befund N5: Der Token darf auch dann nicht an einen Proxy gehen,
# wenn Proxy-Variablen gesetzt sind. Jeder curl-Aufruf muss den Proxy ausdrücklich abschalten
# (`--noproxy '*'` bzw. `--noproxy=*`).
def _hat_noproxy(zeilen: list[str]) -> bool:
    return "--noproxy=*" in zeilen or ("--noproxy", "*") in pairwise(zeilen)


@pytest.mark.parametrize(
    ("zeilen", "erwartet"),
    [
        (["-sS", "--noproxy", "*", "-X"], True),
        (["-sS", "--noproxy=*"], True),
        (["-sS", "--noproxy", "localhost"], False),
        (["-sS", "--noproxy"], False),
        (["-sS", "-X", "POST"], False),
    ],
)
def test_n5_hilfe_erkennt_noproxy(zeilen, erwartet):
    assert _hat_noproxy(zeilen) is erwartet


def _curl_aufrufe(protokoll: str) -> list[list[str]]:
    return [teil.splitlines() for teil in protokoll.split("AUFRUF\n")[1:]]


def test_n5_hochladen_ohne_proxy(skriptlauf):
    ergebnis, aufrufe = skriptlauf("--ja")
    assert ergebnis.returncode == 0, ergebnis.stderr
    liste = _curl_aufrufe(aufrufe)
    assert len(liste) == 1
    assert _hat_noproxy(liste[0]), liste[0]


def test_n5_ausfuehren_ohne_proxy(skriptlauf):
    ergebnis, aufrufe = skriptlauf("--ja", neu=3)
    assert ergebnis.returncode == 0, ergebnis.stderr
    liste = _curl_aufrufe(aufrufe)
    assert len(liste) == 2
    assert any("import_ausfuehren" in zeile for zeile in liste[1])
    for zeilen in liste:
        assert _hat_noproxy(zeilen), zeilen


# AP6 B2.3: `~/.curlrc` darf nicht gelesen werden; `-q` muss das erste Argument sein.
@pytest.mark.parametrize(
    ("zeilen", "erwartet"),
    [
        (["-q", "-sS"], True),
        (["-sS", "-q"], False),
        (["-sS"], False),
        ([], False),
        (["-qs"], False),
    ],
)
def test_b23_hilfe_erkennt_q_als_erstes_argument(zeilen, erwartet):
    assert _q_zuerst(zeilen) is erwartet


def _q_zuerst(zeilen: list[str]) -> bool:
    return bool(zeilen) and zeilen[0] == "-q"


def test_b23_hochladen_mit_q_als_erstem_argument(skriptlauf):
    ergebnis, aufrufe = skriptlauf("--ja")
    assert ergebnis.returncode == 0, ergebnis.stderr
    liste = _curl_aufrufe(aufrufe)
    assert len(liste) == 1
    assert _q_zuerst(liste[0]), liste[0]


def test_b23_ausfuehren_mit_q_als_erstem_argument(skriptlauf):
    ergebnis, aufrufe = skriptlauf("--ja", neu=3)
    assert ergebnis.returncode == 0, ergebnis.stderr
    liste = _curl_aufrufe(aufrufe)
    assert len(liste) == 2
    for zeilen in liste:
        assert _q_zuerst(zeilen), zeilen


# ------------------------------------------------------------ Manifest, Schichtung
def test_manifest():
    manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["dependencies"] == ["http", "websocket_api"]
    assert AwesomeVersion(manifest["version"]) >= AwesomeVersion("0.5.0")


def test_export_import_ohne_home_assistant():
    pfad = INTEGRATION / "kern" / "daten" / "export_import.py"
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    namen = [
        alias.name
        for knoten in ast.walk(baum)
        if isinstance(knoten, ast.Import)
        for alias in knoten.names
    ] + [
        knoten.module or ""
        for knoten in ast.walk(baum)
        if isinstance(knoten, ast.ImportFrom)
    ]
    assert [n for n in namen if n.startswith("homeassistant")] == []


@pytest.mark.parametrize(
    "pfad",
    sorted(
        p
        for p in INTEGRATION.rglob("*.py")
        if "kern" not in p.relative_to(INTEGRATION).parts
    ),
    ids=lambda p: p.relative_to(INTEGRATION).as_posix(),
)
def test_adapter_ohne_sqlite3(pfad):
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    namen = [
        alias.name
        for knoten in ast.walk(baum)
        if isinstance(knoten, ast.Import)
        for alias in knoten.names
    ]
    assert "sqlite3" not in namen
