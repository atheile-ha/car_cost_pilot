"""AP4 Teil D: Lock-Datei, CI-Festlegungen und Texte im Repository (AP0 N1/N2, D1–D5)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
import yaml

WURZEL = Path(__file__).resolve().parents[2]
CI = WURZEL / ".github" / "workflows" / "ci.yml"
LOCK = WURZEL / "requirements_test.lock"
MUTATIONSBEDINGUNG = (
    "(startsWith(github.ref, 'refs/tags/v') || github.event_name == "
    "'workflow_dispatch') && needs.erkennung.outputs.python == 'true'"
)


def _name(text: str) -> str:
    """Paketname nach PEP 503 vereinheitlichen."""
    return re.sub(r"[-_.]+", "-", text).lower()


def _festlegungen() -> dict[str, str]:
    ergebnis = {}
    for zeile in (WURZEL / "requirements_test.txt").read_text("utf-8").splitlines():
        eintrag = zeile.split("#", 1)[0].strip()
        if eintrag:
            name, version = eintrag.split("==")
            ergebnis[_name(name)] = version
    return ergebnis


def _lock_eintraege(text: str) -> dict[str, tuple[str, list[str]]]:
    """Pakete der Lock-Datei: Name → (Version, Prüfsummen)."""
    eintraege: dict[str, tuple[str, list[str]]] = {}
    aktuell = None
    for zeile in text.replace("\\\n", " ").splitlines():
        # Prüfsummen enthalten kein "#"; alles danach ist Kommentar.
        inhalt = zeile.split("#", 1)[0]
        treffer = re.match(r"^([A-Za-z0-9][A-Za-z0-9._\-\[\],]*)==(\S+)", inhalt)
        if treffer:
            name = _name(re.sub(r"\[.*\]", "", treffer.group(1)))
            aktuell = name
            eintraege[name] = (treffer.group(2), [])
        if aktuell is not None:
            eintraege[aktuell][1].extend(
                re.findall(r"--hash=sha256:[0-9a-f]{64}", inhalt)
            )
    return eintraege


def test_selbsttest_lock_eintraege():
    text = (
        "# Kopfzeile\n"
        "paket-a==1.2.3 \\\n"
        "    --hash=sha256:" + "a" * 64 + " \\\n"
        "    --hash=sha256:" + "b" * 64 + "\n"
        "    # via paket-b\n"
        "Paket_B[extra]==0.1 \\\n"
        "    --hash=sha256:" + "c" * 64 + "\n"
    )
    assert _lock_eintraege(text) == {
        "paket-a": (
            "1.2.3",
            ["--hash=sha256:" + "a" * 64, "--hash=sha256:" + "b" * 64],
        ),
        "paket-b": ("0.1", ["--hash=sha256:" + "c" * 64]),
    }


# --------------------------------------------------------------- Lock-Datei (D2)
def test_lock_datei_vorhanden():
    assert LOCK.is_file()


def test_lock_datei_enthaelt_jede_festlegung_mit_gleicher_version():
    eintraege = _lock_eintraege(LOCK.read_text(encoding="utf-8"))
    for name, version in _festlegungen().items():
        assert name in eintraege, name
        assert eintraege[name][0] == version, name


def test_jedes_paket_der_lock_datei_hat_eine_pruefsumme():
    eintraege = _lock_eintraege(LOCK.read_text(encoding="utf-8"))
    assert len(eintraege) > len(_festlegungen())
    ohne = [name for name, (_, summen) in eintraege.items() if not summen]
    assert ohne == []


# ----------------------------------------------------------------------- CI (D3)
def _ci() -> dict:
    return yaml.safe_load(CI.read_text(encoding="utf-8"))


def _ausloeser(ci: dict) -> dict:
    # YAML 1.1 liest den Schlüssel `on` als Wahrheitswert.
    return ci.get("on", ci.get(True))


def _schritte(ci: dict) -> list[tuple[str, dict]]:
    return [
        (job, schritt)
        for job, inhalt in ci["jobs"].items()
        for schritt in inhalt.get("steps", [])
    ]


def test_ci_aktionen_auf_commit_sha_mit_versionskommentar():
    zeilen = [z for z in CI.read_text("utf-8").splitlines() if "uses:" in z]
    assert zeilen
    for zeile in zeilen:
        assert re.fullmatch(r"\s*-?\s*uses: [\w.\-/]+@[0-9a-f]{40} # \S.*", zeile), (
            zeile
        )
    for _, schritt in _schritte(_ci()):
        if "uses" in schritt:
            assert re.fullmatch(r"[\w.\-/]+@[0-9a-f]{40}", schritt["uses"])


def test_ci_feste_node_version():
    versionen = [
        schritt["with"]["node-version"]
        for _, schritt in _schritte(_ci())
        if schritt.get("uses", "").startswith("actions/setup-node@")
    ]
    assert versionen
    assert all(re.fullmatch(r"\d+\.\d+\.\d+", str(v)) for v in versionen)


def test_ci_manueller_start():
    assert "workflow_dispatch" in _ausloeser(_ci())


@pytest.mark.parametrize("job", ["python", "mutationstests"])
def test_ci_installiert_nur_aus_der_lock_datei(job):
    befehle = [
        schritt["run"]
        for name, schritt in _schritte(_ci())
        if name == job and "run" in schritt
    ]
    installation = [b for b in befehle if "pip install" in b]
    assert installation == ["pip install --require-hashes -r requirements_test.lock"]


def test_ci_keine_installation_aus_der_paketliste():
    assert "-r requirements_test.txt" not in CI.read_text(encoding="utf-8")


def test_ci_bedingung_der_mutationstests():
    bedingung = " ".join(_ci()["jobs"]["mutationstests"]["if"].split())
    assert bedingung == MUTATIONSBEDINGUNG


def test_ci_nur_leserechte():
    ci = _ci()
    assert ci["permissions"] == {"contents": "read"}
    assert all("permissions" not in inhalt for inhalt in ci["jobs"].values())


def test_ci_python_job_mit_voller_pruefung():
    befehle = [
        s["run"] for name, s in _schritte(_ci()) if name == "python" and "run" in s
    ]
    assert "ruff check ." in befehle
    assert "ruff format --check ." in befehle
    pytest_befehl = [b for b in befehle if b.startswith("pytest")]
    assert len(pytest_befehl) == 1
    assert "--cov-branch" in pytest_befehl[0]
    assert "--cov-fail-under=100" in pytest_befehl[0]


# ------------------------------------------------------- Datenprüfung (D4)
def test_keine_verfolgte_datei_mit_den_formulierungen():
    muster = "|".join(["K" + "I-", "assis" + "tent", "künst" + "lich"])
    ergebnis = subprocess.run(
        ["git", "grep", "-i", "-n", "-E", muster],
        cwd=WURZEL,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ergebnis.returncode == 1, ergebnis.stdout


# ----------------------------------------------------------------- Texte (D5)
def test_security_abschnitt_sicherungskopien():
    text = (WURZEL / "SECURITY.md").read_text(encoding="utf-8")
    abschnitt = (
        "## Database copies\n\n"
        "Before each database migration, Car Cost Pilot keeps a copy of the database "
        "(`car_cost_pilot.vor_v<N>.db`, at most two) in the same folder. These copies "
        "also contain records that were permanently deleted later. Delete them "
        "manually once the new version works as expected if this matters to you; "
        "without a copy, a migration cannot be reset."
    )
    assert abschnitt in text
    assert text.index("Recommendations for operation") < text.index(
        "## Database copies"
    )


def test_readme_datenort_und_entfernen():
    text = (WURZEL / "README.md").read_text(encoding="utf-8")
    satz = (
        "The database is stored in `<config>/car_cost_pilot/`. Removing the "
        "integration does not delete it; adding the integration again reuses the "
        "existing data. To remove all data, delete this folder after removing the "
        "integration."
    )
    assert satz in " ".join(text.split())
    assert text.index("Data and privacy") < text.index("The database is stored in")
