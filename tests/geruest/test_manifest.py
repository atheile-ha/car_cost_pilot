"""Manifest, HACS-Angaben und Übersetzungen der Integration (AP0, Architektur §5)."""

from __future__ import annotations

import json
from pathlib import Path

from awesomeversion import AwesomeVersion, AwesomeVersionStrategy

WURZEL = Path(__file__).resolve().parents[2]
INTEGRATION = WURZEL / "custom_components" / "car_cost_pilot"
REPOSITORY = "https://github.com/atheile-ha/car_cost_pilot"


def _json(pfad: Path):
    return json.loads(pfad.read_text(encoding="utf-8"))


def _manifest() -> dict:
    return _json(INTEGRATION / "manifest.json")


def test_domain_und_anzeigename():
    manifest = _manifest()
    assert manifest["domain"] == "car_cost_pilot"
    assert manifest["domain"] == INTEGRATION.name
    assert manifest["name"] == "Car Cost Pilot"


def test_einrichtung_ueber_config_flow():
    assert _manifest()["config_flow"] is True


def test_version_ist_gueltig():
    version = AwesomeVersion(_manifest()["version"])
    assert version.strategy is not AwesomeVersionStrategy.UNKNOWN


def test_version_mindestens_stand_ap03():
    """Umsetzungsplan §5.2: AP3 bis AP11 tragen die Versionen 0.3.0 bis 0.11.0."""
    version = AwesomeVersion(_manifest()["version"])
    assert version >= AwesomeVersion("0.3.0")


def test_version_mindestens_stand_ap06():
    assert AwesomeVersion(_manifest()["version"]) >= AwesomeVersion("0.6.0")


def test_nur_abhaengigkeiten_zu_webserver_und_websocket():
    """AP05 Teil D: `http` für die Ansichten, `websocket_api` für die Befehle, sonst nichts."""
    manifest = _manifest()
    assert manifest.get("dependencies", []) == ["http", "websocket_api"]
    # AP6 B1/I2: `panel_custom` nur als nachrangige Abhängigkeit, nie `frontend`.
    assert manifest.get("after_dependencies", []) == ["panel_custom"]
    assert manifest.get("requirements", []) == []


def test_angaben_fuer_hacs_und_eigenes_repository():
    manifest = _manifest()
    assert manifest["documentation"].startswith(REPOSITORY)
    assert manifest["issue_tracker"].startswith(REPOSITORY)
    assert isinstance(manifest["codeowners"], list)


def test_schluessel_in_der_von_hassfest_verlangten_reihenfolge():
    schluessel = list(_manifest())
    assert schluessel[:2] == ["domain", "name"]
    assert schluessel[2:] == sorted(schluessel[2:])


def test_pflichtdateien_der_integration():
    for name in ("__init__.py", "const.py", "config_flow.py", "manifest.json"):
        assert (INTEGRATION / name).is_file(), name


def test_hacs_json_im_repository_stamm():
    hacs = _json(WURZEL / "hacs.json")
    assert hacs["name"] == "Car Cost Pilot"
    assert hacs.get("content_in_root", False) is False


def _schluesselpfade(wert, praefix: str = "") -> set[str]:
    if not isinstance(wert, dict):
        return {praefix}
    pfade = {f"{praefix}{schluessel}" for schluessel in wert}
    for schluessel, inhalt in wert.items():
        pfade |= _schluesselpfade(inhalt, f"{praefix}{schluessel}.")
    return pfade


def test_uebersetzungen_deutsch_und_englisch_gleich_aufgebaut():
    deutsch = _json(INTEGRATION / "translations" / "de.json")
    englisch = _json(INTEGRATION / "translations" / "en.json")
    assert "config" in deutsch
    assert _schluesselpfade(deutsch) == _schluesselpfade(englisch)
