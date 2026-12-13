"""AP5: Protokoll mit Benutzer der Verbindung und Transaktion (Pflicht 6)."""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.daten import protokoll, zugriff

from .hilfen_ws import umgebung_fixture  # noqa: F401  (Fixture `umgebung`)

# Befehl -> (Tabelle, Aktion) des Protokolleintrags
EINTRAEGE = {
    "fahrzeug_speichern": ("fahrzeug", "anlegen"),
    "fahrzeug_loeschen": ("fahrzeug", "loeschen"),
    "besitz_speichern": ("besitz", "anlegen"),
    "besitz_loeschen": ("besitz", "loeschen"),
    "restwert_speichern": ("restwert", "anlegen"),
    "restwert_loeschen": ("restwert", "loeschen"),
    "regel_speichern": ("regel", "anlegen"),
    "regel_loeschen": ("regel", "loeschen"),
    "auswahlliste_speichern": ("einstellung", "anlegen"),
    "tankung_speichern": ("tankung", "anlegen"),
    "tankung_loeschen": ("tankung", "loeschen"),
    "kostenposten_speichern": ("kostenposten", "anlegen"),
    "kostenposten_loeschen": ("kostenposten", "loeschen"),
    "posten_bestaetigen": ("kostenposten", "aendern"),
    "einstellungen_speichern": ("einstellung", "anlegen"),
    "berechtigung_speichern": ("berechtigung", "anlegen"),
    "berechtigung_entfernen": ("berechtigung", "loeschen"),
    "papierkorb_wiederherstellen": ("kostenposten", "wiederherstellen"),
    "papierkorb_endgueltig_loeschen": ("kostenposten", "loeschen"),
}


async def _neue_eintraege(umgebung, ab: int) -> list[dict]:
    return (await umgebung.db(protokoll.lesen))[ab:]


@pytest.mark.parametrize("befehl", EINTRAEGE)
async def test_protokoll_mit_benutzer_der_verbindung(umgebung, befehl):
    eingabe = await umgebung.eingabe(befehl, "admin")
    anzahl = len(await umgebung.db(protokoll.lesen))
    await umgebung.ok(befehl, **eingabe)
    (eintrag,) = await _neue_eintraege(umgebung, anzahl)
    assert (eintrag["tabelle"], eintrag["aktion"]) == EINTRAEGE[befehl]
    assert eintrag["benutzer"] == umgebung.benutzer["admin"].id


@pytest.mark.parametrize(
    "befehl",
    ["tankung_speichern", "tankung_loeschen", "kostenposten_speichern"],
)
async def test_protokoll_nennt_den_erfasser(umgebung, befehl):
    eingabe = await umgebung.eingabe(befehl, "erfassen")
    anzahl = len(await umgebung.db(protokoll.lesen))
    await umgebung.ok(befehl, "erfassen", **eingabe)
    (eintrag,) = await _neue_eintraege(umgebung, anzahl)
    assert eintrag["benutzer"] == umgebung.benutzer["erfassen"].id


@pytest.mark.parametrize("befehl", EINTRAEGE)
async def test_fehler_beim_protokollieren_aendert_nichts(umgebung, monkeypatch, befehl):
    eingabe = await umgebung.eingabe(befehl, "admin")
    await umgebung.client("admin")
    vorher = await umgebung.dump()

    def scheitern(*args, **kwargs):
        raise RuntimeError("Abbruch")

    with monkeypatch.context() as m:
        m.setattr(protokoll, "eintragen", scheitern)
        await umgebung.erwarte("unknown_error", befehl, **eingabe)
    assert await umgebung.dump() == vorher


async def test_beide_einstellungen_in_einer_transaktion(umgebung, monkeypatch):
    await umgebung.client("admin")
    vorher = await umgebung.dump()
    original = protokoll.eintragen
    aufrufe = []

    def beim_zweiten_scheitern(*args, **kwargs):
        aufrufe.append(1)
        if len(aufrufe) == 2:
            raise RuntimeError("Abbruch")
        return original(*args, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(protokoll, "eintragen", beim_zweiten_scheitern)
        await umgebung.erwarte(
            "unknown_error",
            "einstellungen_speichern",
            papierkorb_tage=10,
            protokoll_monate=12,
        )
    assert len(aufrufe) == 2
    assert await umgebung.dump() == vorher


async def test_ungueltiger_zweiter_wert_speichert_keinen(umgebung):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "einstellungen_speichern", papierkorb_tage=10, protokoll_monate=-5
    )
    assert fehler["code"] in ("invalid_format", "ungueltige_daten")
    assert await umgebung.db(zugriff.einstellung_lesen, "papierkorb_tage") is None
    assert await umgebung.dump() == vorher
