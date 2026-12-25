"""AP7a: Import offener Posten (B3), Profil im Export/Import (B1) und echtes Backend (C).

Alle Werte sind erfunden; Sollwerte stammen aus `docs/arbeitspakete/AP07a.md`.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from .hilfen_ap05 import datei, fahrzeugzeile, hochladen, kennung
from .hilfen_ha import roh
from .hilfen_ws import (
    Umgebung,
    posten,
    regel,
    tankung,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

FREMDWAEHRUNG = json.loads(
    (Path(__file__).resolve().parents[1] / "frontend" / "fremdwaehrung.json").read_text(
        encoding="utf-8"
    )
)
PROFIL = {
    "tankung": ["anzeige_verbrauch", "tags"],
    "kostenposten": ["unterart"],
    "wartung": ["km", "material"],
}

FAHRZEUG_ID = kennung(1)
REGEL_ID = kennung(2)
OFFEN = kennung(11)
OFFEN_ZWEI = kennung(12)
GEBUCHT = kennung(13)
EINZELN = kennung(14)
TANKUNG = kennung(15)


@pytest.fixture
async def leer(hass, hass_ws_client, hass_client):
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    await umgebung.client("admin")
    yield umgebung, await hass_client(umgebung.token["admin"])
    await umgebung.schliessen()


def _importdatei(**fahrzeug) -> dict:
    regelzeile = {"id": REGEL_ID} | regel(FAHRZEUG_ID)

    def zeile(nummer: str, **abw) -> dict:
        return {"id": nummer} | posten(
            FAHRZEUG_ID, "2025-02-28", kategorie="versicherung", **abw
        )

    offen = {
        "status": "offen",
        "regel_id": REGEL_ID,
        "regel_faellig_am": "2025-02-28",
    }
    return datei(
        {
            "fahrzeug": [fahrzeugzeile(1, **fahrzeug)],
            "regel": [regelzeile],
            "kostenposten": [
                zeile(OFFEN, **offen),
                zeile(OFFEN_ZWEI, **(offen | {"regel_faellig_am": "2025-03-28"})),
                zeile(
                    GEBUCHT,
                    status="gebucht",
                    regel_id=REGEL_ID,
                    regel_faellig_am="2025-01-28",
                ),
                zeile(EINZELN),
            ],
            "tankung": [{"id": TANKUNG} | tankung(FAHRZEUG_ID, "2025-02-10", 10500)],
        }
    )


async def _einspielen(umgebung, client, inhalt) -> None:
    status, koerper = await hochladen(client, inhalt)
    assert status == 200, koerper
    assert koerper["pruefbericht"]["gueltig"], koerper
    await umgebung.ok("import_ausfuehren", import_id=koerper["import_id"])


async def _zeile(umgebung, tabelle: str, eintrag_id: str) -> tuple:
    zeilen = await roh(
        umgebung.hass,
        f"SELECT erstellt_von, quelle FROM {tabelle} WHERE id = ?",
        (eintrag_id,),
    )
    assert len(zeilen) == 1
    return zeilen[0]


# ------------------------------------------------------------------------------------ B3
async def test_b3_offener_regelposten_hat_keinen_erfasser(leer):
    umgebung, client = leer
    await _einspielen(umgebung, client, _importdatei())
    for kennung_ in (OFFEN, OFFEN_ZWEI):
        erfasser, quelle = await _zeile(umgebung, "kostenposten", kennung_)
        assert erfasser is None
        assert quelle == "import"


@pytest.mark.parametrize(
    ("tabelle", "eintrag_id"),
    [
        ("kostenposten", GEBUCHT),
        ("kostenposten", EINZELN),
        ("tankung", TANKUNG),
        ("fahrzeug", FAHRZEUG_ID),
        ("regel", REGEL_ID),
    ],
)
async def test_b3_uebrige_datensaetze_behalten_den_admin(leer, tabelle, eintrag_id):
    umgebung, client = leer
    await _einspielen(umgebung, client, _importdatei())
    erfasser, quelle = await _zeile(umgebung, tabelle, eintrag_id)
    assert erfasser == umgebung.benutzer["admin"].id
    assert quelle == "import"


async def test_b3_protokoll_nennt_den_admin(leer):
    umgebung, client = leer
    await _einspielen(umgebung, client, _importdatei())
    admin = umgebung.benutzer["admin"].id
    for kennung_ in (OFFEN, OFFEN_ZWEI, GEBUCHT):
        zeilen = await roh(
            umgebung.hass,
            "SELECT benutzer FROM protokoll WHERE tabelle = 'kostenposten'"
            " AND eintrag_id = ?",
            (kennung_,),
        )
        assert zeilen, kennung_
        assert {z[0] for z in zeilen} == {admin}


async def test_b3_mit_erfassen_und_finanzdetails_bestaetigbar(leer):
    umgebung, client = leer
    await _einspielen(umgebung, client, _importdatei())
    ergebnis = await umgebung.ok("posten_bestaetigen", "beide", eintrag_id=OFFEN)
    assert ergebnis is not None
    zeilen = await roh(
        umgebung.hass, "SELECT status FROM kostenposten WHERE id = ?", (OFFEN,)
    )
    assert zeilen == [("gebucht",)]


@pytest.mark.parametrize("profil", ["erfassen", "finanz", "ohne"])
async def test_b3_mit_nur_einem_recht_nicht_bestaetigbar(leer, profil):
    umgebung, client = leer
    await _einspielen(umgebung, client, _importdatei())
    await umgebung.fehler("posten_bestaetigen", profil, eintrag_id=OFFEN_ZWEI)
    zeilen = await roh(
        umgebung.hass, "SELECT status FROM kostenposten WHERE id = ?", (OFFEN_ZWEI,)
    )
    assert zeilen == [("offen",)]


# ------------------------------------------------------------------------------------ B1
async def test_b1_profil_laeuft_durch_import_und_export(leer):
    umgebung, client = leer
    await _einspielen(umgebung, client, _importdatei(pflichtfelder=PROFIL))
    assert (await umgebung.lesen("fahrzeug", FAHRZEUG_ID))["pflichtfelder"] == PROFIL
    url = (await umgebung.ok("export_vorbereiten"))["url"]
    antwort = await client.get(urlsplit(url).path)
    assert antwort.status == 200
    inhalt = json.loads((await antwort.read()).decode("utf-8"))
    zeilen = [z for z in inhalt["tabellen"]["fahrzeug"] if z["id"] == FAHRZEUG_ID]
    assert [z["pflichtfelder"] for z in zeilen] == [PROFIL]


async def test_b1_unzulaessiges_profil_im_import_wird_nicht_eingespielt(leer):
    umgebung, client = leer
    inhalt = _importdatei(pflichtfelder={"tankung": ["km"]})
    status, koerper = await hochladen(client, inhalt)
    gueltig = status == 200 and koerper["pruefbericht"]["gueltig"]
    if gueltig:
        await umgebung.fehler("import_ausfuehren", import_id=koerper["import_id"])
    assert await roh(umgebung.hass, "SELECT id FROM fahrzeug") == []


async def test_b1_befehl_nimmt_profil_an_und_lehnt_fehlerhaftes_ab(umgebung):
    a = umgebung.ids["a"]
    profil = {"tankung": ["anzeige_verbrauch"], "wartung": ["km"]}
    await umgebung.ok(
        "fahrzeug_speichern", eintrag_id=a, werte={"pflichtfelder": profil}
    )
    assert (await umgebung.lesen("fahrzeug", a))["pflichtfelder"] == profil
    fehler = await umgebung.fehler(
        "fahrzeug_speichern",
        eintrag_id=a,
        werte={"pflichtfelder": {"tankung": ["km"]}},
    )
    assert fehler["code"] == "ungueltige_daten"
    assert (await umgebung.lesen("fahrzeug", a))["pflichtfelder"] == profil


async def test_b1_fahrzeuge_liefert_profil_nur_mit_erfassen(umgebung):
    a = umgebung.ids["a"]
    profil = {"tankung": ["kommentar"]}
    await umgebung.ok(
        "fahrzeug_speichern", eintrag_id=a, werte={"pflichtfelder": profil}
    )
    for name, erwartet in (("erfassen", True), ("beide", True), ("finanz", False)):
        eintraege = (await umgebung.ok("fahrzeuge", name))["eintraege"]
        zeile = next(e for e in eintraege if e["id"] == a)
        assert ("pflichtfelder" in zeile) is erwartet, name
        if erwartet:
            assert zeile["pflichtfelder"] == profil


async def test_b1_beleg_ohne_pflichtfeld_wird_angenommen(umgebung):
    a = umgebung.ids["a"]
    await umgebung.ok(
        "fahrzeug_speichern",
        eintrag_id=a,
        werte={"pflichtfelder": {"tankung": ["anzeige_verbrauch", "kommentar"]}},
    )
    antwort = await umgebung.ok(
        "tankung_speichern", "erfassen", werte=tankung(a, "2025-08-01", 12600)
    )
    assert antwort["id"]


# ----------------------------------------------------------- Pflichtprüfung 5 (Backend)
async def test_p5_erfasser_aendert_eigenen_posten_nicht_fremden(umgebung):
    eigen = umgebung.ids["posten_erfassen"]
    fremd = umgebung.ids["posten_admin"]
    await umgebung.ok(
        "kostenposten_speichern",
        "erfassen",
        eintrag_id=eigen,
        werte={"bezeichnung": "Geändert Beispiel"},
    )
    assert (await umgebung.lesen("kostenposten", eigen))[
        "bezeichnung"
    ] == "Geändert Beispiel"
    await umgebung.fehler(
        "kostenposten_speichern",
        "erfassen",
        eintrag_id=fremd,
        werte={"bezeichnung": "Fremd geändert"},
    )
    assert (await umgebung.lesen("kostenposten", fremd))[
        "bezeichnung"
    ] != "Fremd geändert"


async def test_p5_erfasser_aendert_und_loescht_eigene_tankung_nicht_fremde(umgebung):
    eigen = umgebung.ids["tankung_erfassen"]
    fremd = umgebung.ids["tankung_admin"]
    await umgebung.ok(
        "tankung_speichern", "erfassen", eintrag_id=eigen, werte={"kommentar": "neu"}
    )
    assert (await umgebung.lesen("tankung", eigen))["kommentar"] == "neu"
    await umgebung.fehler(
        "tankung_speichern", "erfassen", eintrag_id=fremd, werte={"kommentar": "x"}
    )
    await umgebung.fehler("tankung_loeschen", "erfassen", eintrag_id=fremd)
    await umgebung.ok("tankung_loeschen", "erfassen", eintrag_id=eigen)


# --------------------------------------------------------- Pflichtprüfung 10 (Fremdwährung)
async def test_p10_fremdwaehrung_wird_vom_backend_angenommen(umgebung):
    a = umgebung.ids["a"]
    werte = tankung(a, "2025-08-05", 12700) | {
        key: FREMDWAEHRUNG[key]
        for key in (
            "land",
            "waehrung",
            "original_betrag_cent",
            "kurs_eur",
            "betrag_cent",
        )
    }
    antwort = await umgebung.ok("tankung_speichern", "erfassen", werte=werte)
    gespeichert = await umgebung.lesen("tankung", antwort["id"])
    assert gespeichert["betrag_cent"] == 6030
    assert gespeichert["original_betrag_cent"] == 150000
    assert gespeichert["waehrung"] == "CZK"
    assert gespeichert["kurs_eur"] == "0.0402"
    assert gespeichert["land"] == "CZ"


async def test_p10_euro_tankung_ohne_original_und_kurs(umgebung):
    a = umgebung.ids["a"]
    antwort = await umgebung.ok(
        "tankung_speichern",
        "erfassen",
        werte=tankung(a, "2025-08-06", 12800)
        | {"waehrung": "EUR", "original_betrag_cent": None, "kurs_eur": None},
    )
    gespeichert = await umgebung.lesen("tankung", antwort["id"])
    assert gespeichert["original_betrag_cent"] is None
    assert gespeichert["kurs_eur"] is None


async def test_c4_tankungsliste_liefert_zuordnung_ueber_tankung_id(umgebung):
    a = umgebung.ids["a"]
    liste = (await umgebung.ok("tankungsliste", "erfassen", fahrzeug_id=a))["eintraege"]
    schluessel = {
        "nummer",
        "tankung_id",
        "gefahren",
        "cent_je_liter",
        "l_100km",
        "abweichung",
    }
    assert liste
    assert all(schluessel <= set(zeile) for zeile in liste)
    ids = {umgebung.ids[n] for n in ("tankung_a1", "tankung_a2", "tankung_a3")}
    assert ids <= {zeile["tankung_id"] for zeile in liste}


async def test_c4_auswahllisten_form_und_rechte(umgebung):
    liste = await umgebung.ok("auswahllisten", "erfassen")
    assert set(liste) == {
        "tags",
        "unterarten",
        "kraftstoffsorten",
        "kategorien",
        "vorgaben",
    }
    assert liste["vorgaben"] == {"land": "DE", "waehrung": "EUR"}
    assert isinstance(liste["tags"], list)
    assert isinstance(liste["kraftstoffsorten"], dict)
    assert isinstance(liste["unterarten"], dict)
    assert isinstance(liste["kategorien"], list)
    assert await umgebung.ok("auswahllisten", "finanz") == liste
