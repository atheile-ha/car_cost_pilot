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


def _regelposten(v, regel_a: str) -> list[tuple]:
    """Posten der eben angelegten Regel (alle außer denen der Ausgangsregel)."""
    zeilen = v.execute(
        "SELECT regel_faellig_am, quelle, erstellt_von FROM kostenposten"
        " WHERE regel_id IS NOT NULL AND regel_id <> ? ORDER BY regel_faellig_am",
        (regel_a,),
    )
    return [tuple(zeile) for zeile in zeilen]


async def _ohne_sofortbuchung(umgebung, eintraege: list[dict]) -> list[dict]:
    """Eine gespeicherte Regel wird sofort gebucht (K55).

    Die Buchung kommt aus der Regel, nicht vom Benutzer: die Posten tragen keinen
    Erfasser. Zurück bleiben die Protokolleinträge des Befehls selbst.
    """
    posten = await umgebung.db(_regelposten, umgebung.ids["regel_a"])
    assert posten == [
        (termin, "regel", None) for termin in ("2025-01-28", "2025-02-28", "2025-03-28")
    ]
    buchung = (("kostenposten", "anlegen"), ("regel", "aendern"))
    admin = umgebung.benutzer["admin"].id
    for eintrag in eintraege:
        if (eintrag["tabelle"], eintrag["aktion"]) in buchung:
            assert eintrag["benutzer"] in (None, admin), eintrag
    return [e for e in eintraege if (e["tabelle"], e["aktion"]) not in buchung]


@pytest.mark.parametrize("befehl", EINTRAEGE)
async def test_protokoll_mit_benutzer_der_verbindung(umgebung, befehl):
    eingabe = await umgebung.eingabe(befehl, "admin")
    anzahl = len(await umgebung.db(protokoll.lesen))
    await umgebung.ok(befehl, **eingabe)
    eintraege = await _neue_eintraege(umgebung, anzahl)
    if befehl == "regel_speichern":
        eintraege = await _ohne_sofortbuchung(umgebung, eintraege)
    (eintrag,) = eintraege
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
