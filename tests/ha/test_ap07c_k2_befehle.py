"""Befehle für Ladungen, AdBlue, Sorte und Bezugsweg (AP07c-K2 A2, A3, A5)."""

import pytest

from custom_components.car_cost_pilot.kern.daten import zugriff

from .hilfen_ha import kontext
from .hilfen_ws import (
    BESITZ,
    ELEKTRO,
    FAHRZEUG,
    NAMEN,
    anlegen,
    darf,
    ladung,
    regel,
    tankung,
    umgebung_fixture,  # noqa: F401
)

ABGELEHNT = ("invalid_format", "ungueltige_daten")
DIESEL = FAHRZEUG | {"name": "Diesel Vier", "kraftstoffart": "diesel"}
DIESEL_HYBRID = DIESEL | {
    "name": "Diesel Hybrid",
    "antrieb": "phev",
    "akku_netto_wh": 12_800,
}
CZK = {
    "land": "CZ",
    "waehrung": "CZK",
    "original_betrag_cent": 150_000,
    "kurs_eur": "0.0402",
    "betrag_cent": 6_030,
}
ZUSATZ = {
    "soc_vor": 20,
    "soc_nach": 80,
    "ladeart": "dc",
    "anzeige_verbrauch": "17.4",
}


async def _fahrzeug(umgebung, werte=ELEKTRO) -> str:
    return (await umgebung.ok("fahrzeug_speichern", werte=dict(werte)))["id"]


async def _ladungen(umgebung, fz: str, profil: str = "admin") -> list[dict]:
    antwort = await umgebung.ok("ladungen", profil, fahrzeug_id=fz)
    return antwort["eintraege"]


async def _neu(umgebung, fz: str, profil: str = "admin", **abweichungen) -> dict:
    werte = ladung(fz, "2025-07-01", 12500, **abweichungen)
    antwort = await umgebung.ok("ladung_speichern", profil, werte=werte)
    return await umgebung.lesen("ladung", antwort["id"])


# ------------------------------------------------------------------- Ladungen
async def test_p4_anlegen_mit_allen_angaben_und_herkunft_vom_server(umgebung):
    fz = await _fahrzeug(umgebung)
    neu = await _neu(umgebung, fz, "erfassen", **ZUSATZ, **CZK)
    assert neu["herkunft"] == "manuell"
    for spalte, wert in (ZUSATZ | CZK).items():
        assert neu[spalte] == wert, spalte
    (eintrag,) = await _ladungen(umgebung, fz)
    assert eintrag["id"] == neu["id"]
    assert eintrag["soc_vor"] == 20
    assert eintrag["ladeart"] == "dc"


async def test_p4_liste_enthaelt_nur_das_fahrzeug(umgebung):
    eins = await _fahrzeug(umgebung)
    zwei = await _fahrzeug(umgebung, ELEKTRO | {"name": "Strom Zwei"})
    neu = await _neu(umgebung, eins)
    await _neu(umgebung, zwei)
    assert [e["id"] for e in await _ladungen(umgebung, eins)] == [neu["id"]]


async def test_p4_aendern_laesst_uebrige_werte_stehen(umgebung):
    fz = await _fahrzeug(umgebung)
    neu = await _neu(umgebung, fz, "erfassen", **ZUSATZ)
    await umgebung.ok(
        "ladung_speichern",
        "erfassen",
        eintrag_id=neu["id"],
        werte={"betrag_cent": 999},
    )
    danach = await umgebung.lesen("ladung", neu["id"])
    assert danach["betrag_cent"] == 999
    assert danach["soc_nach"] == 80
    assert danach["wh_gemessen"] == neu["wh_gemessen"]
    assert len(await _ladungen(umgebung, fz)) == 1


async def test_p4_betrag_null_ist_erlaubt(umgebung):
    fz = await _fahrzeug(umgebung)
    assert (await _neu(umgebung, fz, betrag_cent=0))["betrag_cent"] == 0


@pytest.mark.parametrize(
    "soc",
    [{"soc_vor": 0, "soc_nach": 100}, {"soc_nach": 100}, {"soc_vor": 35}],
    ids=["grenzen", "nur_nachher", "nur_vorher"],
)
async def test_p4_ladestand_gueltig(umgebung, soc):
    fz = await _fahrzeug(umgebung)
    neu = await _neu(umgebung, fz, **soc)
    for spalte in ("soc_vor", "soc_nach"):
        assert neu[spalte] == soc.get(spalte)


@pytest.mark.parametrize(
    "abweichung",
    [
        {"soc_vor": 50, "soc_nach": 50},
        {"soc_vor": 60, "soc_nach": 40},
        {"soc_vor": -1, "soc_nach": 40},
        {"soc_vor": 10, "soc_nach": 101},
        {"ladeart": "schnell"},
        {"betrag_cent": -1},
    ],
    ids=["gleich", "verkehrt", "unter_null", "ueber_hundert", "ladeart", "betrag"],
)
async def test_p4_ungueltige_angaben_speichern_nichts(umgebung, abweichung):
    fz = await _fahrzeug(umgebung)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "ladung_speichern",
        werte=ladung(fz, "2025-07-01", 12500, **abweichung),
    )
    assert fehler["code"] in ABGELEHNT, fehler
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    "feld", ["fahrzeug_id", "start", "km", "wh_gemessen", "betrag_cent"]
)
async def test_p4_anlegen_ohne_pflichtfeld_nennt_das_feld(umgebung, feld):
    fz = await _fahrzeug(umgebung)
    werte = ladung(fz, "2025-07-01", 12500)
    del werte[feld]
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("ladung_speichern", werte=werte)
    assert fehler["code"] == "ungueltige_daten", fehler
    assert feld in fehler["message"], fehler
    assert await umgebung.dump() == vorher


async def test_p4_ladestand_gilt_fuer_den_stand_nach_der_aenderung(umgebung):
    fz = await _fahrzeug(umgebung)
    neu = await _neu(umgebung, fz, soc_vor=20, soc_nach=80)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "ladung_speichern", eintrag_id=neu["id"], werte={"soc_vor": 90}
    )
    assert fehler["code"] in ABGELEHNT, fehler
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("fremd", [False, True], ids=["eigene", "fremde"])
@pytest.mark.parametrize("profil", NAMEN)
async def test_p4_loeschen_hat_die_rechte_der_tankungen(umgebung, profil, fremd):
    benzin = await _fahrzeug(umgebung, FAHRZEUG | {"name": "Benzin Vier"})
    elektrisch = await _fahrzeug(umgebung)
    darf_erfassen = darf(profil, "ladung_loeschen")
    anleger = profil if darf_erfassen and not fremd else "admin"
    if profil == "admin" and fremd:
        anleger = "erfassen"
    geladen = await _neu(umgebung, elektrisch, anleger)
    getankt = await umgebung.ok(
        "tankung_speichern", anleger, werte=tankung(benzin, "2025-07-01", 500)
    )
    wie_tanken = await umgebung.ws(profil, "tankung_loeschen", eintrag_id=getankt["id"])
    antwort = await umgebung.ws(profil, "ladung_loeschen", eintrag_id=geladen["id"])
    assert antwort["success"] == wie_tanken["success"], antwort
    if not darf_erfassen:
        assert antwort["error"]["code"] == "unauthorized"
    if not fremd:
        assert antwort["success"] == darf_erfassen
    geloescht = (await umgebung.lesen("ladung", geladen["id"]))["geloescht_am"]
    assert (geloescht is not None) == antwort["success"]


@pytest.mark.parametrize(
    "werte",
    [
        {"soc_vor": 90},
        {"start": "2099-01-01T12:00:00+01:00"},
        {"betrag_cent": 1},
    ],
    ids=["ladestand", "zukunft", "gueltig"],
)
async def test_p4_n1_fremde_ladung_prueft_zuerst_die_berechtigung(umgebung, werte):
    """N1: kein fachlicher Fehler, bevor die Berechtigung feststeht."""
    fz = await _fahrzeug(umgebung)
    fremd = await _neu(umgebung, fz, soc_vor=20, soc_nach=80)
    vorher = await umgebung.dump()
    await umgebung.erwarte(
        "unauthorized",
        "ladung_speichern",
        "erfassen",
        eintrag_id=fremd["id"],
        werte=werte,
    )
    assert await umgebung.dump() == vorher


async def test_p4_geloeschte_ladung_kommt_aus_dem_papierkorb_zurueck(umgebung):
    fz = await _fahrzeug(umgebung)
    neu = await _neu(umgebung, fz)
    await umgebung.ok("ladung_loeschen", eintrag_id=neu["id"])
    assert await _ladungen(umgebung, fz) == []
    await umgebung.ok(
        "papierkorb_wiederherstellen", tabelle="ladung", eintrag_id=neu["id"]
    )
    assert [e["id"] for e in await _ladungen(umgebung, fz)] == [neu["id"]]


async def _aus_integration(umgebung, fz: str) -> str:
    werte = ladung(fz, "2025-07-01", 12500) | {
        "herkunft": "integration",
        "quelle_domain": "beispiel_lader",
        "session_id": "vorgang-1",
        "revision": 1,
    }
    return await umgebung.db(anlegen, "ladung", werte, None, "sync")


async def test_p4_ladung_aus_integration_ist_nicht_loeschbar(umgebung):
    fz = await _fahrzeug(umgebung)
    kennung = await _aus_integration(umgebung, fz)
    vorher = await umgebung.dump()
    await umgebung.fehler("ladung_loeschen", eintrag_id=kennung)
    assert await umgebung.dump() == vorher
    (eintrag,) = await _ladungen(umgebung, fz)
    assert eintrag["herkunft"] == "integration"


async def test_p4_ladung_aus_integration_nur_ergaenzungen_aenderbar(umgebung):
    fz = await _fahrzeug(umgebung)
    kennung = await _aus_integration(umgebung, fz)
    await umgebung.ok(
        "ladung_speichern",
        eintrag_id=kennung,
        werte={"kommentar": "Beleg abgelegt", "tags": ["urlaub"]},
    )
    assert (await umgebung.lesen("ladung", kennung))["kommentar"] == "Beleg abgelegt"
    vorher = await umgebung.dump()
    await umgebung.fehler(
        "ladung_speichern", eintrag_id=kennung, werte={"betrag_cent": 1}
    )
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("profil", NAMEN)
async def test_p4_lesen_mit_feldfilter_wie_bei_tankungen(umgebung, profil):
    benzin = await _fahrzeug(umgebung, FAHRZEUG | {"name": "Benzin Vier"})
    elektrisch = await _fahrzeug(umgebung)
    await umgebung.ok("tankung_speichern", werte=tankung(benzin, "2025-07-01", 500))
    await _neu(umgebung, elektrisch)
    if not darf(profil, "ladungen"):
        await umgebung.erwarte(
            "unauthorized", "ladungen", profil, fahrzeug_id=elektrisch
        )
        return
    (geladen,) = await _ladungen(umgebung, elektrisch, profil)
    (getankt,) = (await umgebung.ok("tankungen", profil, fahrzeug_id=benzin))[
        "eintraege"
    ]
    for feld in ("betrag_cent", "kommentar", "erstellt_von"):
        assert (feld in geladen) == (feld in getankt), feld


# --------------------------------------------------------------------- AdBlue
def _adblue(fz: str, **abweichungen) -> dict:
    return {
        "fahrzeug_id": fz,
        "zeitpunkt": "2025-07-01T12:00:00+02:00",
        "km": 40_000,
        "menge_ml": 10_200,
        "betrag_cent": 1_850,
    } | abweichungen


def _belege(dump: dict) -> tuple:
    return dump["kostenposten"], dump["tankung"]


@pytest.mark.parametrize(
    "werte", [DIESEL, DIESEL_HYBRID], ids=["diesel", "diesel_hybrid"]
)
async def test_p4_adblue_legt_genau_einen_kostenposten_an(umgebung, werte):
    fz = await _fahrzeug(umgebung, werte)
    await umgebung.ok("adblue_speichern", "erfassen", **_adblue(fz))
    (posten,) = (await umgebung.ok("kostenposten", fahrzeug_id=fz))["eintraege"]
    assert posten["kategorie"] == "wartung"
    assert posten["unterart"] == "AdBlue"
    assert posten["bezeichnung"] == "AdBlue"
    assert posten["material"] == "10,20 L"
    assert posten["betrag_cent"] == 1_850
    assert posten["datum"] == "2025-07-01"
    assert posten["km"] == 40_000
    assert (await umgebung.ok("tankungen", fahrzeug_id=fz))["eintraege"] == []


async def test_p4_adblue_uebernimmt_den_kommentar(umgebung):
    fz = await _fahrzeug(umgebung, DIESEL)
    await umgebung.ok("adblue_speichern", **_adblue(fz, kommentar="Kanister"))
    (posten,) = (await umgebung.ok("kostenposten", fahrzeug_id=fz))["eintraege"]
    assert posten["bemerkung"] == "Kanister"


@pytest.mark.parametrize(
    ("werte", "abweichung"),
    [
        (FAHRZEUG | {"name": "Benzin Vier"}, {}),
        (ELEKTRO, {}),
        (DIESEL, {"menge_ml": 0}),
        (DIESEL, {"betrag_cent": -1}),
    ],
    ids=["benzin", "strom", "menge_null", "betrag_negativ"],
)
async def test_p4_adblue_abgelehnt_speichert_nichts(umgebung, werte, abweichung):
    fz = await _fahrzeug(umgebung, werte)
    vorher = _belege(await umgebung.dump())
    fehler = await umgebung.fehler("adblue_speichern", **_adblue(fz, **abweichung))
    assert fehler["code"] in ABGELEHNT, fehler
    assert _belege(await umgebung.dump()) == vorher


@pytest.mark.parametrize("befehl", ["adblue_speichern", "ladungen", "ladung_speichern"])
@pytest.mark.parametrize("profil", NAMEN)
async def test_p4_rechtematrix(umgebung, profil, befehl):
    daten = await umgebung.eingabe(befehl, profil)
    antwort = await umgebung.ws(profil, befehl, **daten)
    assert antwort["success"] == darf(profil, befehl), antwort.get("error")
    if not antwort["success"]:
        assert antwort["error"]["code"] == "unauthorized"


# ---------------------------------------------------------------------- Sorte
def _sorte(art: str, sorte: str | None) -> dict:
    return FAHRZEUG | {
        "name": "Sorte",
        "kraftstoffart": art,
        "kraftstoffsorte_standard": sorte,
    }


@pytest.mark.parametrize(
    ("art", "sorte"),
    [("cng", "Super E10"), ("diesel", "Autogas (LPG)"), ("benzin", "Unbekannt")],
)
async def test_p4_sorte_ausserhalb_der_liste_wird_abgelehnt(umgebung, art, sorte):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("fahrzeug_speichern", werte=_sorte(art, sorte))
    assert fehler["code"] == "ungueltige_daten"
    assert fehler["message"] == "Ungültige Angabe: sorte_passt_nicht."
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    ("art", "sorte"),
    [("cng", "Erdgas (CNG)"), ("cng", None), ("diesel", "HVO100")],
)
async def test_p4_passende_oder_leere_sorte_ist_gueltig(umgebung, art, sorte):
    await umgebung.ok("fahrzeug_speichern", werte=_sorte(art, sorte))


async def test_p4_selbst_angelegte_sorte_ist_gueltig(umgebung):
    await umgebung.ok(
        "auswahlliste_speichern",
        liste="kraftstoffsorten",
        werte={"cng": ["Biogas"]},
    )
    await umgebung.ok("fahrzeug_speichern", werte=_sorte("cng", "Biogas"))


async def test_p4_wechsel_der_kraftstoffart_prueft_die_gespeicherte_sorte(umgebung):
    neu = await umgebung.ok("fahrzeug_speichern", werte=_sorte("benzin", "Super E10"))
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "fahrzeug_speichern", eintrag_id=neu["id"], werte={"kraftstoffart": "cng"}
    )
    assert fehler["message"] == "Ungültige Angabe: sorte_passt_nicht."
    assert await umgebung.dump() == vorher


async def test_p4_andere_aenderung_prueft_die_sorte_nicht(umgebung):
    """Ein Altbestand mit unpassender Sorte bleibt änderbar."""
    neu = await umgebung.ok("fahrzeug_speichern", werte=_sorte("cng", None))
    await umgebung.db(
        zugriff.aendern,
        "fahrzeug",
        neu["id"],
        {"kraftstoffsorte_standard": "Super E10"},
        kontext(),
    )
    await umgebung.ok(
        "fahrzeug_speichern", eintrag_id=neu["id"], werte={"name": "Umbenannt"}
    )


# ------------------------------------------------------------------ Bezugsweg
@pytest.mark.parametrize("bezugsweg", ["haendlerkauf", "privatkauf", "freier_markt"])
async def test_p4_bezugsweg_beim_kauf(umgebung, bezugsweg):
    fz = await _fahrzeug(umgebung, FAHRZEUG | {"name": "Kauf"})
    await umgebung.ok(
        "besitz_speichern",
        werte=BESITZ | {"fahrzeug_id": fz, "bezugsweg": bezugsweg},
    )


@pytest.mark.parametrize("bezugsweg", ["haendlerkauf", "privatkauf"])
@pytest.mark.parametrize("art", ["leasing", "miete"])
async def test_p4_kaufwege_nur_beim_kauf(umgebung, art, bezugsweg):
    fz = await _fahrzeug(umgebung, FAHRZEUG | {"name": "Kein Kauf"})
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "besitz_speichern",
        werte={
            "fahrzeug_id": fz,
            "art": art,
            "bezugsweg": bezugsweg,
            "beginn": "2025-01-10",
            "km_beginn": 10_000,
        },
    )
    assert fehler["code"] == "ungueltige_daten"
    assert fehler["message"] == "Ungültige Angabe: bezugsweg_passt_nicht."
    assert await umgebung.dump() == vorher


# ---------------------------------------------------------------------- Regeln
def _einnahme(fz: str, betrag_cent: int, kategorie: str = "einnahme") -> dict:
    return regel(
        fz,
        kategorie=kategorie,
        bezeichnung="Zuschuss",
        betraege=[{"ab": "2025-01-01", "betrag_cent": betrag_cent}],
        erzeugt_bis=None,
    )


async def _posten(umgebung, fz: str) -> list[dict]:
    return (await umgebung.ok("kostenposten", fahrzeug_id=fz))["eintraege"]


async def test_p4_neue_regel_bucht_sofort_und_nur_einmal(umgebung):
    fz = await _fahrzeug(umgebung, FAHRZEUG | {"name": "Regelwagen"})
    antwort = await umgebung.ok("regel_speichern", werte=regel(fz, erzeugt_bis=None))
    assert antwort["gebucht"] == 3
    posten = await _posten(umgebung, fz)
    assert len(posten) == 3
    for p in posten:
        roh = await umgebung.lesen("kostenposten", p["id"])
        assert roh["quelle"] == "regel"
        assert roh["erstellt_von"] is None
    # Die tägliche Aufgabe läuft beim nächsten Start erneut
    await umgebung.hass.config_entries.async_reload(umgebung.eintrag.entry_id)
    await umgebung.hass.async_block_till_done(wait_background_tasks=True)
    assert len(await _posten(umgebung, fz)) == 3


@pytest.mark.parametrize("kategorie", ["einnahme", "einnahme_energie"])
async def test_p4_regel_mit_negativer_einnahme(umgebung, kategorie):
    fz = await _fahrzeug(umgebung, FAHRZEUG | {"name": "Regelwagen"})
    await umgebung.ok("regel_speichern", werte=_einnahme(fz, -5_000, kategorie))
    assert [p["betrag_cent"] for p in await _posten(umgebung, fz)] == [-5_000] * 3


@pytest.mark.parametrize("kategorie", ["einnahme", "einnahme_energie"])
async def test_p4_positive_einnahme_wird_abgelehnt(umgebung, kategorie):
    fz = await _fahrzeug(umgebung, FAHRZEUG | {"name": "Regelwagen"})
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "regel_speichern", werte=_einnahme(fz, 5_000, kategorie)
    )
    assert fehler["code"] == "ungueltige_daten", fehler
    assert await umgebung.dump() == vorher
