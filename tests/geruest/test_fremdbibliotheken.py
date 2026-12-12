"""Eingebettete Fremdbibliotheken Lit und uPlot (Architektur §4, §6.5; S12).

Feste Versionen, Lizenzdateien, SHA-256-Prüfsummen mit automatischem Test, kein CDN.
Die Prüfsummen stehen in `frontend/vendor/SHA256SUMS` im Format von `sha256sum`
(`<prüfsumme>  <pfad relativ zu vendor/>`) und decken jede Datei unter `vendor/` ab.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[2]
FRONTEND = WURZEL / "custom_components" / "car_cost_pilot" / "frontend"
VENDOR = FRONTEND / "vendor"
PRUEFSUMMENDATEI = "SHA256SUMS"
ZEILE = re.compile(r"([0-9a-f]{64}) [ *]([^\s/][^\r\n]*)")
# Statische und dynamische Modulangaben sowie CSS-Importe (nicht Fließtext in Kommentaren).
MODULANGABE = re.compile(
    r"""(?:\b(?:import|export)\s*(?:[\w$*{}\s,]+?\s*\bfrom\s*)?"""
    r"""|\bimport\s*\(\s*|@import\s+(?:url\()?\s*)["']([^"']*)["']"""
)
EXTERNE_QUELLE = re.compile(r"""\bsrc\s*=\s*["']?(?:https?:)?//""", re.IGNORECASE)


def _sha256(datei: Path) -> str:
    return hashlib.sha256(datei.read_bytes()).hexdigest()


def lies_pruefsummen(verzeichnis: Path) -> dict[str, str]:
    """Einträge der Prüfsummendatei (Pfad -> Prüfsumme)."""
    eintraege: dict[str, str] = {}
    text = (verzeichnis / PRUEFSUMMENDATEI).read_text(encoding="utf-8")
    for zeile in text.splitlines():
        treffer = ZEILE.fullmatch(zeile)
        assert treffer, f"Zeile nicht im Format von sha256sum: {zeile!r}"
        pfad = treffer.group(2)
        assert ".." not in Path(pfad).parts, pfad
        assert pfad not in eintraege, f"doppelt: {pfad}"
        eintraege[pfad] = treffer.group(1)
    return eintraege


def dateien(verzeichnis: Path) -> set[str]:
    """Alle Dateien unter dem Verzeichnis außer der Prüfsummendatei."""
    return {
        pfad.relative_to(verzeichnis).as_posix()
        for pfad in verzeichnis.rglob("*")
        if pfad.is_file()
        and pfad.relative_to(verzeichnis).as_posix() != PRUEFSUMMENDATEI
    }


def abweichungen(verzeichnis: Path) -> list[str]:
    """Abweichungen zwischen Prüfsummendatei und Dateien."""
    eintraege = lies_pruefsummen(verzeichnis)
    vorhanden = dateien(verzeichnis)
    return [
        *(f"ohne Prüfsumme: {p}" for p in sorted(vorhanden - eintraege.keys())),
        *(f"fehlt: {p}" for p in sorted(eintraege.keys() - vorhanden)),
        *(
            f"geändert: {p}"
            for p in sorted(eintraege.keys() & vorhanden)
            if _sha256(verzeichnis / p) != eintraege[p]
        ),
    ]


# Prüfsummentest der eingebetteten Bibliotheken


@pytest.mark.parametrize("bibliothek", ["lit", "uplot"])
def test_bibliothek_mit_lizenzdatei_eingebettet(bibliothek):
    ordner = VENDOR / bibliothek
    namen = [pfad.name.upper() for pfad in ordner.rglob("*") if pfad.is_file()]
    assert any(name.endswith((".JS", ".MJS")) for name in namen), namen
    assert any(name.startswith(("LICENSE", "LICENCE")) for name in namen), namen


def test_pruefsummen_der_fremdbibliotheken_stimmen():
    assert lies_pruefsummen(VENDOR), "Prüfsummendatei ist leer"
    assert abweichungen(VENDOR) == []


def test_keine_externen_quellen_in_der_oberflaeche():
    """Kein CDN: alle Modulangaben verweisen relativ auf eingebettete Dateien."""
    dateien_der_oberflaeche = [
        pfad
        for pfad in FRONTEND.rglob("*")
        if pfad.suffix.lower() in {".js", ".mjs", ".css", ".html"}
    ]
    assert dateien_der_oberflaeche
    verstoesse = [
        f"{pfad.relative_to(FRONTEND).as_posix()}: {angabe}"
        for pfad in dateien_der_oberflaeche
        for angabe in MODULANGABE.findall(pfad.read_text(encoding="utf-8"))
        if not angabe.startswith(("./", "../"))
    ]
    verstoesse += [
        pfad.relative_to(FRONTEND).as_posix()
        for pfad in dateien_der_oberflaeche
        if EXTERNE_QUELLE.search(pfad.read_text(encoding="utf-8"))
    ]
    assert verstoesse == []


@pytest.mark.parametrize(
    ("quelltext", "angaben"),
    [
        (
            'import{html as a}from"https://cdn.example/lit.js";',
            ["https://cdn.example/lit.js"],
        ),
        ("import { html } from './lit.js';", ["./lit.js"]),
        ('import "//cdn.example/a.js";', ["//cdn.example/a.js"]),
        ('const m = import("https://cdn.example/b.js");', ["https://cdn.example/b.js"]),
        ('export * from "lit-html";', ["lit-html"]),
        ('@import url("https://cdn.example/a.css");', ["https://cdn.example/a.css"]),
        ("// Werte from 'Quelle' übernehmen", []),
        ("export { a as b };\nconst c = 'd';", []),
    ],
)
def test_erkennung_von_modulangaben(quelltext, angaben):
    assert MODULANGABE.findall(quelltext) == angaben


# Der Prüfsummentest erkennt Veränderungen (erfundene Dateien)


@pytest.fixture
def vendor_kopie(tmp_path: Path) -> Path:
    (tmp_path / "lit").mkdir()
    (tmp_path / "lit" / "lit.js").write_text("export const a = 1;\n", encoding="utf-8")
    (tmp_path / "lit" / "LICENSE").write_text("Lizenztext\n", encoding="utf-8")
    zeilen = [
        f"{_sha256(tmp_path / pfad)}  {pfad}" for pfad in ("lit/LICENSE", "lit/lit.js")
    ]
    (tmp_path / PRUEFSUMMENDATEI).write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    return tmp_path


def test_unveraenderte_kopie_ohne_abweichung(vendor_kopie):
    assert abweichungen(vendor_kopie) == []


def test_veraenderte_datei_wird_erkannt(vendor_kopie):
    (vendor_kopie / "lit" / "lit.js").write_text(
        "export const a = 2;\n", encoding="utf-8"
    )
    assert abweichungen(vendor_kopie) == ["geändert: lit/lit.js"]


def test_neue_datei_ohne_pruefsumme_wird_erkannt(vendor_kopie):
    (vendor_kopie / "lit" / "neu.js").write_text("export {};\n", encoding="utf-8")
    assert abweichungen(vendor_kopie) == ["ohne Prüfsumme: lit/neu.js"]


def test_fehlende_datei_wird_erkannt(vendor_kopie):
    (vendor_kopie / "lit" / "LICENSE").unlink()
    assert abweichungen(vendor_kopie) == ["fehlt: lit/LICENSE"]


@pytest.mark.parametrize(
    "zeile",
    [
        "abc  lit/lit.js",
        "0" * 64 + "  ../ausserhalb.js",
        "0" * 64 + "  /absolut.js",
    ],
)
def test_ungueltige_pruefsummenzeile_wird_abgelehnt(vendor_kopie, zeile):
    (vendor_kopie / PRUEFSUMMENDATEI).write_text(zeile + "\n", encoding="utf-8")
    with pytest.raises(AssertionError):
        lies_pruefsummen(vendor_kopie)


def test_doppelter_eintrag_wird_abgelehnt(vendor_kopie):
    datei = vendor_kopie / PRUEFSUMMENDATEI
    erste = datei.read_text(encoding="utf-8").splitlines()[0]
    datei.write_text(f"{erste}\n{erste}\n", encoding="utf-8")
    with pytest.raises(AssertionError):
        lies_pruefsummen(vendor_kopie)
