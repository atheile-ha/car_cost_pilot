"""AP7c-K2, Nachtrag aus der Abnahme: Material je Position, erste Fälligkeit.

Sollwerte: Arbeitspaket AP7c-K2, Punkte N-C und N-D. Alle Werte sind erfunden.
"""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb

from .hilfen_ap05 import vorschau
from .hilfen_ha import kontext
from .hilfen_ws import (
    PROFILE,
    Umgebung,
    anlegen,
    posten,
    regel,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)
from .test_import import _export, _neue_datenbank


def _positionen(erste: str | None = None, zweite: str | None = None) -> list[dict]:
    zeilen = [
        {"bezeichnung": "Teile", "betrag_cent": 10_000},
        {"bezeichnung": "Arbeit", "betrag_cent": 15_000},
    ]
    for zeile, wert in zip(zeilen, (erste, zweite), strict=True):
        if wert is not None:
            zeile["material"] = wert
    return zeilen


async def _eintrag(umgebung: Umgebung, fz: str, bezeichnung: str) -> dict:
    liste = await umgebung.ok("kostenposten", fahrzeug_id=fz)
    treffer = [z for z in liste["eintraege"] if z["bezeichnung"] == bezeichnung]
    assert len(treffer) == 1, treffer
    return treffer[0]


def _material(eintrag: dict) -> list:
    return [p.get("material") for p in eintrag["positionen"]]


async def _vorschlaege(umgebung: Umgebung, profil: str, fz: str) -> list[str]:
    antwort = await umgebung.ok(
        "kostenposten_vorschlaege", profil, feld="material", fahrzeug_id=fz
    )
    return antwort["werte"]


# ------------------------------------------------------ N-C: Material je Position
async def test_N_C_material_je_position_wird_gespeichert(umgebung):
    fz = umgebung.ids["a"]
    werte = posten(
        fz,
        "2025-07-01",
        bezeichnung="Mit Teilen",
        positionen=_positionen("Filter XY-1"),
    )
    await umgebung.ok("kostenposten_speichern", werte=werte)
    eintrag = await _eintrag(umgebung, fz, "Mit Teilen")
    assert _material(eintrag) == ["Filter XY-1", None]
    assert not eintrag.get("material")


@pytest.mark.parametrize(
    "wert",
    ["Öl 5W30 / Teil-Nr. 12-34", "x" * 10_000, "a\x00b", 5, "", "  "],
    ids=["normal", "sehr_lang", "nullzeichen", "zahl", "leer", "leerzeichen"],
)
async def test_N_C_pruefung_wie_beim_feld_des_postens(umgebung, wert):
    fz = umgebung.ids["a"]
    am_posten = posten(fz, "2025-07-01", bezeichnung="Am Posten", material=wert)
    in_position = posten(
        fz, "2025-07-02", bezeichnung="In Position", positionen=_positionen(wert)
    )
    a = await umgebung.ws("admin", "kostenposten_speichern", werte=am_posten)
    b = await umgebung.ws("admin", "kostenposten_speichern", werte=in_position)
    assert b["success"] == a["success"], (a, b)
    if a["success"]:
        erster = (await _eintrag(umgebung, fz, "Am Posten")).get("material")
        zweiter = _material(await _eintrag(umgebung, fz, "In Position"))[0]
        assert (zweiter or None) == (erster or None)


async def test_N_C_vorschlaege_enthalten_werte_aus_positionen(umgebung):
    a, b = umgebung.ids["a"], umgebung.ids["b"]
    admin = umgebung.benutzer["admin"].id
    for fz, datum, abweichung in (
        (a, "2025-07-01", {"material": "Kerze Alt-7"}),
        (a, "2025-07-02", {"positionen": _positionen("Filter XY-1", "kerze alt-7")}),
        (b, "2025-07-03", {"positionen": _positionen("Fremdteil B-9")}),
    ):
        await umgebung.db(
            anlegen, "kostenposten", posten(fz, datum, **abweichung), admin
        )
    geloescht = await umgebung.db(
        anlegen,
        "kostenposten",
        posten(a, "2025-07-04", positionen=_positionen("Papierkorbteil")),
        admin,
    )
    await umgebung.db(papierkorb.loeschen, "kostenposten", geloescht, kontext())

    werte = await _vorschlaege(umgebung, "admin", a)
    assert "Filter XY-1" in werte
    assert [w.lower() for w in werte].count("kerze alt-7") == 1
    assert "Fremdteil B-9" not in werte
    assert "Papierkorbteil" not in werte


@pytest.mark.parametrize("profil", PROFILE)
async def test_N_C_vorschlaege_mit_den_bisherigen_rechten(umgebung, profil):
    a = umgebung.ids["a"]
    for benutzer, kurz in (("admin", "fremd"), ("erfassen", "eigen")):
        ident = umgebung.benutzer[benutzer].id
        for datum, abweichung in (
            ("2025-07-01", {"material": f"Posten {kurz}"}),
            ("2025-07-02", {"positionen": _positionen(f"Position {kurz}")}),
        ):
            await umgebung.db(
                anlegen, "kostenposten", posten(a, datum, **abweichung), ident
            )
    antwort = await umgebung.ws(
        profil, "kostenposten_vorschlaege", feld="material", fahrzeug_id=a
    )
    if not antwort["success"]:
        return
    werte = antwort["result"]["werte"]
    for kurz in ("fremd", "eigen"):
        assert (f"Position {kurz}" in werte) == (f"Posten {kurz}" in werte), werte


async def test_N_C_export_und_import_behalten_den_wert(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    fz = umgebung.ids["a"]
    werte = posten(
        fz,
        "2025-07-01",
        bezeichnung="Mit Teilen",
        positionen=_positionen("Filter XY-1", "Dichtung Q-2"),
    )
    await umgebung.ok("kostenposten_speichern", werte=werte)
    original = await _export(umgebung, client)

    await _neue_datenbank(umgebung)
    ergebnis = await vorschau(client, original)
    bericht = ergebnis["pruefbericht"]
    assert bericht["gueltig"] is True, bericht["meldungen"]
    await umgebung.ok("import_ausfuehren", import_id=ergebnis["import_id"])

    eintrag = await _eintrag(umgebung, fz, "Mit Teilen")
    assert _material(eintrag) == ["Filter XY-1", "Dichtung Q-2"]


# ---------------------------------------------------------- N-D: erste Fälligkeit
@pytest.mark.parametrize(
    ("start", "ende", "termine"),
    [
        ("2099-05-07", None, []),
        ("2025-03-15", "2025-06-30", ["2025-04-07", "2025-05-07", "2025-06-07"]),
    ],
    ids=["zukunft", "nach_dem_faelligkeitstag"],
)
async def test_N_D_vor_der_ersten_faelligkeit_wird_nichts_gebucht(
    umgebung, start, ende, termine
):
    fz = umgebung.ids["a"]
    werte = regel(
        fz,
        bezeichnung="Regel ab Termin",
        faelligkeitstag=7,
        start=start,
        ende=ende,
        erzeugt_bis=None,
    )
    ergebnis = await umgebung.ok("regel_speichern", werte=werte)
    assert ergebnis["gebucht"] == len(termine)
    liste = await umgebung.ok("kostenposten", fahrzeug_id=fz)
    gebucht = sorted(
        z["datum"] for z in liste["eintraege"] if z["bezeichnung"] == "Regel ab Termin"
    )
    assert gebucht == termine
