"""AP7c-Abnahme AB-53: Ladevorgang erfassen (Befehl `ladung_speichern`).

Alle Werte sind erfunden. Sollwerte stammen aus der Beschreibung von AB-53:
Recht `erfassen`; Fahrzeug aktiv und Elektro oder Plug-in-Hybrid; Datum nicht in der
Zukunft; kWh und Betrag positiv; feste Fehlergründe; Betrag cent-genau; Protokoll
und Papierkorb wie bei Tankungen.
"""

from __future__ import annotations

import logging

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb, protokoll

from .hilfen_ha import kontext, roh, zeilen_der_integration
from .hilfen_ws import (
    BESITZ,
    ELEKTRO,
    FAHRZEUG,
    TEXTE,
    ladung,
    tankung,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)
from .test_altbestand import altbestand  # noqa: F401  (Fixture, migrierter Bestand)

PHEV = FAHRZEUG | {
    "antrieb": "phev",
    "kraftstoffart": "benzin",
    "akku_netto_wh": 12_000,
}
HEV = FAHRZEUG | {"antrieb": "hev", "kraftstoffart": "benzin"}
FREMDTEXT = "FREMDTEXT-AB53"
ABGELEHNT = ("invalid_format", "ungueltige_daten")


async def _fahrzeug(umgebung, werte: dict) -> str:
    return (await umgebung.ok("fahrzeug_speichern", werte=dict(werte)))["id"]


async def _ladungen(umgebung) -> list[tuple]:
    return (await umgebung.dump())["ladung"]


# ------------------------------------------------------------------- Rechte
@pytest.mark.parametrize(
    ("profil", "erlaubt"),
    [
        ("ohne", False),
        ("finanz", False),
        ("erfassen", True),
        ("beide", True),
        ("admin", True),
    ],
)
async def test_ab53_recht_erfassen(umgebung, profil, erlaubt):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    werte = ladung(fz, "2025-07-01", 12500)
    vorher = await umgebung.dump()
    if erlaubt:
        neu = await umgebung.ok("ladung_speichern", profil, werte=werte)
        assert neu["fahrzeug_id"] == fz
        assert neu["erstellt_von"] == umgebung.benutzer[profil].id
    else:
        await umgebung.erwarte("unauthorized", "ladung_speichern", profil, werte=werte)
        assert await umgebung.dump() == vorher


# ------------------------------------------------------------- Eingabeprüfung
@pytest.mark.parametrize(
    ("fahrzeug", "erlaubt"),
    [(ELEKTRO, True), (PHEV, True), (HEV, False), (FAHRZEUG, False)],
    ids=["elektro", "phev", "hybrid_ohne_stecker", "verbrenner"],
)
async def test_ab53_antrieb_elektro_oder_plug_in_hybrid(umgebung, fahrzeug, erlaubt):
    fz = await _fahrzeug(umgebung, fahrzeug)
    werte = ladung(fz, "2025-07-01", 12500)
    vorher = await umgebung.dump()
    if erlaubt:
        await umgebung.ok("ladung_speichern", "erfassen", werte=werte)
        assert len(await _ladungen(umgebung)) == len(vorher["ladung"]) + 1
    else:
        fehler = await umgebung.erwarte(
            "ungueltige_daten", "ladung_speichern", "erfassen", werte=werte
        )
        assert "fahrzeug_id" in fehler["message"]
        assert await umgebung.dump() == vorher


async def test_ab53_beendetes_fahrzeug_abgelehnt(umgebung):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    await umgebung.ok(
        "besitz_speichern", werte=BESITZ | {"fahrzeug_id": fz, "ende": "2025-06-30"}
    )
    vorher = await umgebung.dump()
    fehler = await umgebung.erwarte(
        "ungueltige_daten",
        "ladung_speichern",
        "erfassen",
        werte=ladung(fz, "2025-06-15", 12500),
    )
    assert "fahrzeug_id" in fehler["message"]
    assert await umgebung.dump() == vorher


async def test_ab53_geplantes_ende_in_der_zukunft_bleibt_aktiv(umgebung):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    await umgebung.ok(
        "besitz_speichern",
        werte=BESITZ | {"fahrzeug_id": fz, "ende": "2099-12-31", "ende_geplant": 1},
    )
    await umgebung.ok(
        "ladung_speichern", "erfassen", werte=ladung(fz, "2025-07-01", 12500)
    )


async def test_ab53_unbekanntes_fahrzeug_abgelehnt(umgebung):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "ladung_speichern",
        "erfassen",
        werte=ladung("00000000-0000-4000-8000-000000000000", "2025-07-01", 1),
    )
    assert fehler["code"] in (*ABGELEHNT, "not_found")
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    "start",
    ["2099-01-01T12:00:00+01:00", "2999-12-31T23:59:59+00:00"],
)
async def test_ab53_datum_in_der_zukunft_abgelehnt(umgebung, start):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    vorher = await umgebung.dump()
    fehler = await umgebung.erwarte(
        "ungueltige_daten",
        "ladung_speichern",
        "erfassen",
        werte=ladung(fz, "2025-07-01", 12500, start=start),
    )
    assert "start" in fehler["message"]
    assert await umgebung.dump() == vorher


async def test_ab53_datum_in_der_vergangenheit_gueltig(umgebung):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    neu = await umgebung.ok(
        "ladung_speichern", "erfassen", werte=ladung(fz, "2020-01-02", 100)
    )
    assert neu["start"].startswith("2020-01-02")


@pytest.mark.parametrize(
    ("spalte", "wert"),
    [
        ("wh_gemessen", 0),
        ("wh_gemessen", -1),
        ("betrag_cent", 0),
        ("betrag_cent", -1),
    ],
)
async def test_ab53_kwh_und_betrag_positiv(umgebung, spalte, wert):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "ladung_speichern",
        "erfassen",
        werte=ladung(fz, "2025-07-01", 12500, **{spalte: wert}),
    )
    assert fehler["code"] in ABGELEHNT, fehler
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("spalte", ["wh_gemessen", "betrag_cent"])
@pytest.mark.parametrize("wert", [12.5, "12,34", FREMDTEXT])
async def test_ab53_nur_ganze_zahlen_ohne_fremdtext(umgebung, spalte, wert):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "ladung_speichern",
        "erfassen",
        werte=ladung(fz, "2025-07-01", 12500, **{spalte: wert}),
    )
    assert fehler["code"] in ABGELEHNT, fehler
    assert FREMDTEXT not in fehler["message"]
    assert "12,34" not in fehler["message"]
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("km", [-1, 12.5, FREMDTEXT])
async def test_ab53_kilometerstand_ungueltig(umgebung, km):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "ladung_speichern", "erfassen", werte=ladung(fz, "2025-07-01", km)
    )
    assert fehler["code"] in ABGELEHNT, fehler
    assert FREMDTEXT not in fehler["message"]
    assert await umgebung.dump() == vorher


async def test_ab53_kilometerstand_wie_bei_tankungen_nur_hinweis(umgebung):
    """Ein Kilometerstand unter dem vorherigen Eintrag wird wie bei Tankungen
    gespeichert; die Warnung zeigt die Oberfläche."""
    fz = await _fahrzeug(umgebung, PHEV)
    await umgebung.ok("tankung_speichern", werte=tankung(fz, "2025-06-01", 20000))
    await umgebung.ok("ladung_speichern", werte=ladung(fz, "2025-07-01", 20100))
    neu = await umgebung.ok("ladung_speichern", werte=ladung(fz, "2025-07-02", 19000))
    assert neu["km"] == 19000


@pytest.mark.parametrize(
    ("spalte", "wert"),
    [
        ("id", "00000000-0000-4000-8000-000000000000"),
        ("erstellt_von", "ab" * 16),
        ("geloescht_am", "2025-01-01T00:00:00+00:00"),
        ("quelle", "sync"),
        ("herkunft", "integration"),
        ("session_id", "x1"),
        ("unbekannte_spalte", 1),
    ],
)
async def test_ab53_nur_freigegebene_spalten(umgebung, spalte, wert):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "ladung_speichern",
        "erfassen",
        werte=ladung(fz, "2025-07-01", 12500) | {spalte: wert},
    )
    assert fehler["code"] in ABGELEHNT, fehler
    assert await umgebung.dump() == vorher


# ---------------------------------------------------------- feste Fehlergründe
@pytest.mark.parametrize(
    "abweichung",
    [
        {"start": FREMDTEXT},
        {"start": "2025-07-01T12:00:00"},
        {"kommentar": "x" * 2001},
        {"tags": FREMDTEXT},
    ],
    ids=["start_text", "start_ohne_zone", "kommentar_zu_lang", "tags_text"],
)
async def test_ab53_fehlermeldung_ohne_fremdtext(umgebung, abweichung):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "ladung_speichern",
        "erfassen",
        werte=ladung(fz, "2025-07-01", 12500) | abweichung,
    )
    assert fehler["code"] in ABGELEHNT, fehler
    assert FREMDTEXT not in fehler["message"]
    assert "xxx" not in fehler["message"]
    assert "SELECT" not in fehler["message"]
    assert await umgebung.dump() == vorher


async def test_ab53_fehler_von_sqlite_ohne_einzelheiten(umgebung, caplog):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    await roh(umgebung.hass, "DROP TABLE ladung")
    caplog.clear()
    fehler = await umgebung.erwarte(
        "unknown_error",
        "ladung_speichern",
        "erfassen",
        werte=ladung(fz, "2025-07-01", 12500, kommentar=FREMDTEXT),
    )
    assert fehler["message"] == TEXTE["unknown_error"]
    meldungen = "\n".join(
        s.getMessage()
        for s in zeilen_der_integration(caplog)
        if s.levelno >= logging.INFO
    )
    assert FREMDTEXT not in meldungen
    assert fz not in meldungen


# --------------------------------------------------------- Betrag cent-genau
async def test_ab53_betrag_und_energie_genau_gespeichert(umgebung):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    werte = ladung(
        fz,
        "2025-07-01",
        12500,
        wh_gemessen=30_125,
        betrag_cent=1_234,
        kommentar="Schnelllader Beispiel",
    )
    neu = await umgebung.ok("ladung_speichern", "erfassen", werte=werte)
    gespeichert = await umgebung.lesen("ladung", neu["id"])
    assert gespeichert["wh_gemessen"] == 30_125
    assert gespeichert["betrag_cent"] == 1_234
    assert gespeichert["km"] == 12500
    assert gespeichert["kommentar"] == "Schnelllader Beispiel"
    assert gespeichert["herkunft"] == "manuell"
    assert gespeichert["waehrung"] == "EUR"
    assert gespeichert["geloescht_am"] is None


# ---------------------------------------------------- Protokoll und Papierkorb
async def test_ab53_protokoll_nennt_den_erfasser(umgebung):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    anzahl = len(await umgebung.db(protokoll.lesen))
    neu = await umgebung.ok(
        "ladung_speichern", "erfassen", werte=ladung(fz, "2025-07-01", 12500)
    )
    (eintrag,) = (await umgebung.db(protokoll.lesen))[anzahl:]
    assert (eintrag["tabelle"], eintrag["aktion"]) == ("ladung", "anlegen")
    assert eintrag["benutzer"] == umgebung.benutzer["erfassen"].id
    assert neu["id"]


async def test_ab53_fehler_beim_protokollieren_aendert_nichts(umgebung, monkeypatch):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    await umgebung.client("admin")
    vorher = await umgebung.dump()

    def scheitern(*args, **kwargs):
        raise RuntimeError("Abbruch")

    with monkeypatch.context() as m:
        m.setattr(protokoll, "eintragen", scheitern)
        await umgebung.erwarte(
            "unknown_error",
            "ladung_speichern",
            werte=ladung(fz, "2025-07-01", 12500),
        )
    assert await umgebung.dump() == vorher


async def test_ab53_papierkorb_und_wiederherstellen(umgebung):
    fz = await _fahrzeug(umgebung, ELEKTRO)
    neu = await umgebung.ok(
        "ladung_speichern", "erfassen", werte=ladung(fz, "2025-07-01", 12500)
    )
    await umgebung.db(papierkorb.loeschen, "ladung", neu["id"], kontext())
    assert (await umgebung.lesen("ladung", neu["id"]))["geloescht_am"]
    liste = await umgebung.ok("papierkorb")
    eintraege = liste["eintraege"] if isinstance(liste, dict) else liste
    zeile = [z for z in eintraege if z["id"] == neu["id"]]
    assert [z["tabelle"] for z in zeile] == ["ladung"]

    await umgebung.ok(
        "papierkorb_wiederherstellen", tabelle="ladung", eintrag_id=neu["id"]
    )
    assert (await umgebung.lesen("ladung", neu["id"]))["geloescht_am"] is None


# ------------------------------------------------------ migrierter Bestand (v4)
async def test_ab53_befehl_auf_migriertem_bestand(altbestand):  # noqa: F811
    assert await roh(altbestand.hass, "PRAGMA user_version") == [(4,)]
    fz = await _fahrzeug(altbestand, ELEKTRO)
    neu = await altbestand.ok(
        "ladung_speichern", "erfassen", werte=ladung(fz, "2025-07-01", 12500)
    )
    gespeichert = await altbestand.lesen("ladung", neu["id"])
    assert (gespeichert["wh_gemessen"], gespeichert["betrag_cent"]) == (30_125, 1_234)
    verbrenner = await _fahrzeug(altbestand, FAHRZEUG)
    await altbestand.erwarte(
        "ungueltige_daten",
        "ladung_speichern",
        "erfassen",
        werte=ladung(verbrenner, "2025-07-01", 12500),
    )
