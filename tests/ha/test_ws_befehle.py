"""AP5 Teil B und D: Verhalten der Befehle (Antwortformat, D4, D7, D9)."""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb, zugriff

from .hilfen_ha import kontext
from .hilfen_ws import (
    BESITZ,
    FAHRZEUG,
    anlegen,
    posten,
    regel,
    tankung,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

DEZIMAL = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")


def _kennungen(liste: list[dict]) -> list[str]:
    return [eintrag["id"] for eintrag in liste]


# ------------------------------------------------------------------------ Lesen
async def test_fahrzeuge_mit_besitz_sortiert(umgebung):
    eintraege = (await umgebung.ok("fahrzeuge"))["eintraege"]
    assert [e["name"] for e in eintraege] == ["Testwagen Alpha", "Testwagen Beta"]
    assert eintraege[0]["besitz"]["id"] == umgebung.ids["besitz_a"]
    assert eintraege[0]["besitz"]["kaufpreis_cent"] == 1_500_000
    assert datetime.fromisoformat(eintraege[0]["erstellt_am"]).tzinfo is not None


@pytest.mark.parametrize(
    ("eingabe", "erwartet"),
    [
        ({}, ["a", "b"]),
        ({"mit_beendeten": True}, ["a", "b"]),
        ({"mit_beendeten": False}, ["a"]),
    ],
)
async def test_fahrzeuge_mit_beendeten(umgebung, eingabe, erwartet):
    eintraege = (await umgebung.ok("fahrzeuge", **eingabe))["eintraege"]
    assert _kennungen(eintraege) == [umgebung.ids[n] for n in erwartet]


async def test_geplantes_ende_gilt_nicht_als_beendet(umgebung):
    await umgebung.ok(
        "besitz_speichern",
        eintrag_id=umgebung.ids["besitz_b"],
        werte={"ende": "2099-12-31", "ende_geplant": 1},
    )
    eintraege = (await umgebung.ok("fahrzeuge", mit_beendeten=False))["eintraege"]
    assert len(eintraege) == 2


async def test_finanzstammdaten_als_listen(umgebung):
    a, b = umgebung.ids["a"], umgebung.ids["b"]
    restwerte = await umgebung.ok("restwerte", "finanz", fahrzeug_id=a)
    assert _kennungen(restwerte["eintraege"]) == [umgebung.ids["restwert_a"]]
    assert (await umgebung.ok("restwerte", fahrzeug_id=b)) == {"eintraege": []}
    alle = await umgebung.ok("regeln", "finanz")
    assert _kennungen(alle["eintraege"]) == [umgebung.ids["regel_a"]]
    assert alle["eintraege"][0]["betraege"] == [
        {"ab": "2025-01-01", "betrag_cent": 40_000}
    ]
    assert (await umgebung.ok("regeln", fahrzeug_id=b)) == {"eintraege": []}


@pytest.mark.parametrize(
    ("eingabe", "erwartet"),
    [
        ({}, ["a1", "a2", "a3"]),
        ({"von": "2025-03-10"}, ["a2", "a3"]),
        ({"bis": "2025-03-10"}, ["a1", "a2"]),
        ({"von": "2025-03-10", "bis": "2025-03-10"}, ["a2"]),
        ({"von": "2025-05-01", "bis": "2025-05-31"}, []),
    ],
)
async def test_tankungen_von_bis_und_sortierung(umgebung, eingabe, erwartet):
    ergebnis = await umgebung.ok("tankungen", fahrzeug_id=umgebung.ids["a"], **eingabe)
    assert _kennungen(ergebnis["eintraege"]) == [
        umgebung.ids[f"tankung_{n}"] for n in erwartet
    ]


async def test_kostenposten_nach_status(umgebung):
    a = umgebung.ids["a"]
    offen = await umgebung.ok("kostenposten", fahrzeug_id=a, status="offen")
    assert set(_kennungen(offen["eintraege"])) == {
        umgebung.ids["offen_admin"],
        umgebung.ids["offen_beide"],
    }
    gebucht = await umgebung.ok("kostenposten", fahrzeug_id=a, status="gebucht")
    assert {p["status"] for p in gebucht["eintraege"]} == {"gebucht"}
    alle = await umgebung.ok("kostenposten", fahrzeug_id=a)
    assert len(alle["eintraege"]) == len(offen["eintraege"]) + len(gebucht["eintraege"])
    daten = [p["datum"] for p in alle["eintraege"]]
    assert daten == sorted(daten)


async def test_ohne_finanzdetails_nur_eigene_kostenposten(umgebung):
    ergebnis = await umgebung.ok(
        "kostenposten", "erfassen", fahrzeug_id=umgebung.ids["a"]
    )
    assert _kennungen(ergebnis["eintraege"]) == [umgebung.ids["posten_erfassen"]]


# -------------------------------------------------------------------- Auswertungen
async def test_kennzahlen_format(umgebung):
    ergebnis = await umgebung.ok("kennzahlen", fahrzeug_id=umgebung.ids["a"])
    assert set(ergebnis) == {
        "fahrzeug_id",
        "besitz_id",
        "stichtag",
        "beendet",
        "zeit",
        "km",
        "kosten",
        "verbrauch",
        "hinweise",
    }
    assert ergebnis["fahrzeug_id"] == umgebung.ids["a"]
    assert ergebnis["besitz_id"] == umgebung.ids["besitz_a"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", ergebnis["stichtag"])
    assert type(ergebnis["kosten"]["gesamt_cent"]) is int
    for wert in ergebnis["kosten"]["je_monat"].values():
        assert isinstance(wert, str) and DEZIMAL.match(wert)
    assert DEZIMAL.match(ergebnis["verbrauch"]["real_l_100km"])
    segment = ergebnis["verbrauch"]["segmente"][0]
    assert type(segment["betrag_cent"]) is int
    assert DEZIMAL.match(segment["l_100km"])


async def test_tankungsliste_mit_verbrauch(umgebung):
    ergebnis = await umgebung.ok("tankungsliste", fahrzeug_id=umgebung.ids["a"])
    zeilen = ergebnis["eintraege"]
    assert [z["tankung_id"] for z in zeilen] == [
        umgebung.ids[f"tankung_a{n}"] for n in (1, 2, 3)
    ]
    assert [z["nummer"] for z in zeilen] == [1, 2, 3]
    assert [z["gefahren"] for z in zeilen] == [500, 600, 600]
    # R5: 40 l auf 600 km sind 6,667 l/100 km
    assert zeilen[1]["l_100km"].startswith("6.66")
    assert DEZIMAL.match(zeilen[0]["cent_je_liter"])


async def test_vergleich_alle_und_in_gewuenschter_reihenfolge(umgebung):
    a, b = umgebung.ids["a"], umgebung.ids["b"]
    alle = (await umgebung.ok("vergleich"))["eintraege"]
    assert {e["fahrzeug_id"] for e in alle} == {a, b}
    gewaehlt = (await umgebung.ok("vergleich", fahrzeug_ids=[b, a]))["eintraege"]
    assert [e["fahrzeug_id"] for e in gewaehlt] == [b, a]


async def test_kalenderjahre(umgebung):
    ergebnis = await umgebung.ok("kalenderjahre", fahrzeug_id=umgebung.ids["a"])
    erstes = ergebnis["eintraege"][0]
    assert erstes["jahr"] == 2025
    assert erstes["von"] == "2025-01-10"
    assert erstes["bis"] == "2025-12-31"
    assert type(erstes["gesamt_cent"]) is int


@pytest.mark.parametrize("befehl", ["kennzahlen", "tankungsliste", "kalenderjahre"])
async def test_fahrzeug_im_papierkorb_ist_nicht_vorhanden(umgebung, befehl):
    await umgebung.ok("fahrzeug_loeschen", eintrag_id=umgebung.ids["a"])
    await umgebung.erwarte("not_found", befehl, fahrzeug_id=umgebung.ids["a"])


# ---------------------------------------------------------------------- Schreiben
async def test_anlegen_und_aendern_liefern_den_datensatz(umgebung):
    neu = await umgebung.ok("fahrzeug_speichern", werte=dict(FAHRZEUG))
    admin = umgebung.benutzer["admin"].id
    assert neu["name"] == FAHRZEUG["name"]
    assert neu["erstellt_von"] == admin
    assert neu["quelle"] == "manuell"
    geaendert = await umgebung.ok(
        "fahrzeug_speichern", eintrag_id=neu["id"], werte={"notiz": "Notiz Beispiel"}
    )
    assert geaendert["id"] == neu["id"]
    assert geaendert["notiz"] == "Notiz Beispiel"
    assert geaendert["name"] == FAHRZEUG["name"]
    assert geaendert["geaendert_von"] == admin
    assert (await umgebung.lesen("fahrzeug", neu["id"]))["notiz"] == "Notiz Beispiel"


@pytest.mark.parametrize(
    ("befehl", "tabelle", "name"),
    [
        ("fahrzeug_loeschen", "fahrzeug", "b"),
        ("besitz_loeschen", "besitz", "besitz_b"),
        ("restwert_loeschen", "restwert", "restwert_a"),
        ("regel_loeschen", "regel", "regel_a"),
        ("tankung_loeschen", "tankung", "tankung_a1"),
        ("kostenposten_loeschen", "kostenposten", "posten_positionen"),
    ],
)
async def test_loeschen_legt_in_den_papierkorb(umgebung, befehl, tabelle, name):
    kennung = umgebung.ids[name]
    assert await umgebung.ok(befehl, eintrag_id=kennung) == {}
    assert (await umgebung.lesen(tabelle, kennung))["geloescht_am"] is not None
    await umgebung.erwarte("not_found", befehl, eintrag_id=kennung)


async def test_positionen_muessen_den_betrag_ergeben(umgebung):
    werte = posten(
        umgebung.ids["a"],
        "2025-07-02",
        positionen=[{"bezeichnung": "Material", "betrag_cent": 1}],
    )
    vorher = await umgebung.dump()
    fehler = await umgebung.erwarte(
        "ungueltige_daten", "kostenposten_speichern", werte=werte
    )
    assert fehler["message"] == "Ungültige Angabe: positionen."
    assert await umgebung.dump() == vorher


async def test_zweiter_besitz_wird_abgelehnt(umgebung):
    """D6 über den Befehl."""
    werte = BESITZ | {"fahrzeug_id": umgebung.ids["b"], "beginn": "2025-08-01"}
    fehler = await umgebung.erwarte("ungueltige_daten", "besitz_speichern", werte=werte)
    assert fehler["message"] in (
        "Ungültige Angabe: besitz_vorhanden.",
        "Ungültige Angabe: besitz_ueberlappt.",
    )


LEASING = {
    "art": "leasing_miete",
    "bezugsweg": "freier_markt",
    "beginn": "2025-01-10",
    "km_beginn": 100,
}


def _ohne(werte: dict, feld: str) -> dict:
    return {k: v for k, v in werte.items() if k != feld}


@pytest.mark.parametrize(
    ("werte", "grund"),
    [
        (_ohne(BESITZ, "kaufpreis_cent"), "kaufpreis_fehlt"),
        (LEASING, "rate_fehlt"),
        (LEASING | {"rate_cent": 30_000, "km_modell": "staffel"}, "staffel_fehlt"),
    ],
)
async def test_p27_fehlender_pflichtwert_nennt_festen_grund(umgebung, werte, grund):
    """AP07c D3."""
    werte = werte | {"fahrzeug_id": await umgebung.leeres_fahrzeug()}
    vorher = await umgebung.dump()
    fehler = await umgebung.erwarte("ungueltige_daten", "besitz_speichern", werte=werte)
    assert fehler["message"] == f"Ungültige Angabe: {grund}."
    assert await umgebung.dump() == vorher


async def test_p27_frueherer_zweiter_besitz_ist_vorhanden(umgebung):
    """AP07c D3: ohne Überlappung bleibt nur „mehr als ein Besitz“."""
    werte = BESITZ | {
        "fahrzeug_id": umgebung.ids["b"],
        "beginn": "2000-01-01",
        "ende": "2000-12-31",
    }
    fehler = await umgebung.erwarte("ungueltige_daten", "besitz_speichern", werte=werte)
    assert fehler["message"] == "Ungültige Angabe: besitz_vorhanden."


@pytest.mark.parametrize("bezug", ["tankung", "reset"])
async def test_p16_a8_server_setzt_keine_merker(umgebung, bezug):
    fz = await umgebung.ok(
        "fahrzeug_speichern", werte=FAHRZEUG | {"anzeige_bezug": bezug}
    )
    werte = tankung(fz["id"], "2025-03-01", 1000, anzeige_verbrauch="6.5")
    neu = await umgebung.ok("tankung_speichern", werte=werte)
    assert neu["merker"] == []
    geaendert = await umgebung.ok(
        "tankung_speichern",
        eintrag_id=neu["id"],
        werte={"anzeige_verbrauch": "6.6"},
    )
    assert geaendert["merker"] == []


async def test_p16_a8_gespeicherte_merker_bleiben_erhalten(umgebung):
    werte = tankung(
        umgebung.ids["a"], "2025-08-01", 40_000, merker=["reset", "km_geschaetzt"]
    )
    neu = await umgebung.ok("tankung_speichern", werte=werte)
    geaendert = await umgebung.ok(
        "tankung_speichern", eintrag_id=neu["id"], werte={"km": 40_001}
    )
    assert sorted(geaendert["merker"]) == ["km_geschaetzt", "reset"]


async def test_erfasser_aendert_eigene_eingaben(umgebung):
    kennung = umgebung.ids["tankung_erfassen"]
    ergebnis = await umgebung.ok(
        "tankung_speichern", "erfassen", eintrag_id=kennung, werte={"km": 23000}
    )
    assert ergebnis["km"] == 23000
    neu = await umgebung.ok(
        "kostenposten_speichern",
        "erfassen",
        werte=posten(umgebung.ids["a"], "2025-07-03"),
    )
    assert neu["erstellt_von"] == umgebung.benutzer["erfassen"].id
    assert neu["betrag_cent"] == 25_000


@pytest.mark.parametrize(
    ("profil", "code"),
    [("erfassen", "not_found"), ("beide", "unauthorized")],
)
@pytest.mark.parametrize("befehl", ["kostenposten_speichern", "kostenposten_loeschen"])
async def test_fremder_kostenposten(umgebung, profil, code, befehl):
    eingabe = {"eintrag_id": umgebung.ids["posten_positionen"]}
    if befehl == "kostenposten_speichern":
        eingabe["werte"] = {"bemerkung": "fremd"}
    vorher = await umgebung.dump()
    await umgebung.erwarte(code, befehl, profil, **eingabe)
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("profil", ["erfassen", "beide"])
async def test_fremde_tankung(umgebung, profil):
    kennung = umgebung.ids["tankung_a1"]
    vorher = await umgebung.dump()
    await umgebung.erwarte(
        "unauthorized",
        "tankung_speichern",
        profil,
        eintrag_id=kennung,
        werte={"km": 1},
    )
    await umgebung.erwarte(
        "unauthorized", "tankung_loeschen", profil, eintrag_id=kennung
    )
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    "werte",
    [{"status": "offen"}, {"regel_id": None}, {"regel_faellig_am": "2025-01-01"}],
)
async def test_erfasser_setzt_keine_systemfelder(umgebung, werte):
    vorher = await umgebung.dump()
    await umgebung.erwarte(
        "unauthorized",
        "kostenposten_speichern",
        "erfassen",
        werte=posten(umgebung.ids["a"], "2025-07-03") | werte,
    )
    assert await umgebung.dump() == vorher


# ------------------------------------------------------------- Offene Posten (D4, D8)
@pytest.mark.parametrize("profil", ["beide", "admin"])
async def test_posten_bestaetigen(umgebung, profil):
    kennung = umgebung.ids["offen_beide"]
    ergebnis = await umgebung.ok("posten_bestaetigen", profil, eintrag_id=kennung)
    assert ergebnis["id"] == kennung
    assert ergebnis["status"] == "gebucht"
    assert ergebnis["betrag_cent"] == 40_000
    gespeichert = await umgebung.lesen("kostenposten", kennung)
    assert gespeichert["status"] == "gebucht"
    assert gespeichert["geaendert_von"] == umgebung.benutzer[profil].id


async def test_posten_bestaetigen_mit_angaben(umgebung):
    ergebnis = await umgebung.ok(
        "posten_bestaetigen",
        "beide",
        eintrag_id=umgebung.ids["offen_beide"],
        betrag_cent=41_234,
        datum="2025-03-02",
        bemerkung="laut Bescheid",
    )
    assert (ergebnis["betrag_cent"], ergebnis["datum"], ergebnis["bemerkung"]) == (
        41_234,
        "2025-03-02",
        "laut Bescheid",
    )
    assert ergebnis["status"] == "gebucht"


@pytest.mark.parametrize("profil", ["beide", "admin"])
async def test_bestaetigen_trotz_regel_im_papierkorb(umgebung, profil):
    """D4: Die Verweisprüfung prüft nur geänderte Verweise."""
    await umgebung.ok("regel_loeschen", eintrag_id=umgebung.ids["regel_a"])
    ergebnis = await umgebung.ok(
        "posten_bestaetigen", profil, eintrag_id=umgebung.ids["offen_beide"]
    )
    assert ergebnis["status"] == "gebucht"
    assert ergebnis["regel_id"] == umgebung.ids["regel_a"]


async def test_neuer_verweis_auf_geloeschte_regel_bleibt_verboten(umgebung):
    """D4, Gegenprobe: ein geänderter Verweis wird weiter geprüft."""

    def vorbereiten(v):
        kennung = anlegen(v, "regel", regel(umgebung.ids["a"]), None)
        papierkorb.loeschen(v, "regel", kennung, kontext())
        return kennung

    geloescht = await umgebung.db(vorbereiten)
    fehler = await umgebung.erwarte(
        "ungueltige_daten",
        "kostenposten_speichern",
        eintrag_id=umgebung.ids["posten_positionen"],
        werte={"regel_id": geloescht, "regel_faellig_am": "2025-01-28"},
    )
    assert fehler["message"] == "Ungültige Angabe: regel_id."


@pytest.mark.parametrize("name", ["posten_positionen", "posten_erfassen"])
async def test_bestaetigen_nur_offene_regelposten(umgebung, name):
    vorher = await umgebung.dump()
    await umgebung.erwarte(
        "unauthorized", "posten_bestaetigen", "beide", eintrag_id=umgebung.ids[name]
    )
    assert await umgebung.dump() == vorher


async def test_bestaetigen_fremder_offener_posten_von_hand(umgebung):
    def vorbereiten(v):
        return anlegen(
            v,
            "kostenposten",
            posten(umgebung.ids["a"], "2025-04-02", status="offen"),
            umgebung.benutzer["admin"].id,
        )

    kennung = await umgebung.db(vorbereiten)
    await umgebung.erwarte(
        "unauthorized", "posten_bestaetigen", "beide", eintrag_id=kennung
    )
    assert (await umgebung.lesen("kostenposten", kennung))["status"] == "offen"


async def test_ungueltiges_bestaetigen_laesst_den_posten_offen(umgebung):
    kennung = umgebung.ids["offen_beide"]
    fehler = await umgebung.fehler(
        "posten_bestaetigen", "beide", eintrag_id=kennung, datum="2025-02-30"
    )
    assert fehler["code"] in ("invalid_format", "ungueltige_daten")
    assert (await umgebung.lesen("kostenposten", kennung))["status"] == "offen"


@pytest.mark.parametrize(
    ("profil", "werte"),
    [
        ("admin", {"bemerkung": "geprüft"}),
        ("admin", {"status": "offen", "bemerkung": "geprüft"}),
        ("beide", {"bemerkung": "geprüft"}),
    ],
)
async def test_speichern_eines_offenen_postens_bestaetigt(umgebung, profil, werte):
    """Umsetzungsplan §9.1 (AP3 N1): jedes Speichern bestätigt."""
    ergebnis = await umgebung.ok(
        "kostenposten_speichern",
        profil,
        eintrag_id=umgebung.ids["offen_beide"],
        werte=werte,
    )
    assert ergebnis["status"] == "gebucht"
    assert ergebnis["bemerkung"] == "geprüft"


async def test_speichern_offener_regelposten_nur_erlaubte_felder(umgebung):
    vorher = await umgebung.dump()
    await umgebung.erwarte(
        "unauthorized",
        "kostenposten_speichern",
        "beide",
        eintrag_id=umgebung.ids["offen_beide"],
        werte={"bezeichnung": "anders"},
    )
    assert await umgebung.dump() == vorher


# ------------------------------------------------------------------- Auswahllisten
async def test_auswahllisten_gespeichert_wird_ganz_und_unveraendert(umgebung):
    assert await umgebung.ok("auswahlliste_speichern", liste="tags", werte=["a"]) == {}
    await umgebung.ok(
        "auswahlliste_speichern",
        liste="unterarten",
        werte={"wartung": ["inspektion", "reifen"]},
    )
    assert await umgebung.db(zugriff.einstellung_lesen, "auswahl_tags") == ["a"]
    assert await umgebung.db(zugriff.einstellung_lesen, "auswahl_unterarten") == {
        "wartung": ["inspektion", "reifen"]
    }
    gelesen = await umgebung.ok("auswahllisten", "erfassen")
    assert gelesen["tags"] == ["a"]
    assert gelesen["unterarten"]["wartung"] == ["inspektion", "reifen"]


# ----------------------------------------------------------------- Einstellungen (D9)
async def test_einstellungen_lesen_und_speichern(umgebung):
    vorher = await umgebung.ok("einstellungen")
    assert set(vorher) == {
        "papierkorb_tage",
        "protokoll_monate",
        "sync",
        "standard_land",
        "standard_waehrung",
    }
    assert (vorher["standard_land"], vorher["standard_waehrung"]) == ("DE", "EUR")
    assert (vorher["papierkorb_tage"], vorher["protokoll_monate"]) == (30, 24)
    assert not vorher["sync"]
    ergebnis = await umgebung.ok("einstellungen_speichern", papierkorb_tage=10)
    assert (ergebnis["papierkorb_tage"], ergebnis["protokoll_monate"]) == (10, 24)
    ergebnis = await umgebung.ok("einstellungen_speichern", protokoll_monate=12)
    assert (ergebnis["papierkorb_tage"], ergebnis["protokoll_monate"]) == (10, 12)
    assert await umgebung.db(zugriff.einstellung_lesen, "papierkorb_tage") == 10
    assert await umgebung.db(zugriff.einstellung_lesen, "protokoll_monate") == 12


async def test_kein_options_flow(umgebung):
    """D9 (AP4 G1): Einstellungen nur in der Datenbank."""
    assert umgebung.eintrag.supports_options is False
    assert umgebung.eintrag.options == {}


# ----------------------------------------------------------------- Berechtigungen
async def test_berechtigungen_mit_home_assistant_benutzern(umgebung):
    hass = umgebung.hass
    system = await hass.auth.async_create_system_user("Systemkonto Beispiel")
    await hass.auth.async_deactivate_user(umgebung.benutzer["ohne"])
    ergebnis = await umgebung.ok("berechtigungen")
    personen = {b["id"]: b for b in ergebnis["benutzer"]}
    assert system.id not in personen
    for name, benutzer in umgebung.benutzer.items():
        assert personen[benutzer.id] == {
            "id": benutzer.id,
            "name": f"Test {name}",
            "admin": name == "admin",
            "aktiv": name != "ohne",
        }
    eintraege = {e["benutzer_id"]: e for e in ergebnis["eintraege"]}
    assert set(eintraege) == {
        umgebung.benutzer[n].id for n in ("erfassen", "finanz", "beide")
    }
    finanz = eintraege[umgebung.benutzer["finanz"].id]
    assert (finanz["erfassen"], finanz["finanzdetails"]) == (False, True)


async def test_berechtigung_setzen_und_entfernen(umgebung):
    benutzer = umgebung.benutzer["ohne"].id
    assert (
        await umgebung.ok(
            "berechtigung_speichern",
            benutzer_id=benutzer,
            erfassen=False,
            finanzdetails=True,
        )
        == {}
    )
    eintrag = await umgebung.db(zugriff.berechtigung_lesen, benutzer)
    assert (eintrag["erfassen"], eintrag["finanzdetails"]) == (False, True)
    assert await umgebung.ok("berechtigung_entfernen", benutzer_id=benutzer) == {}
    assert await umgebung.db(zugriff.berechtigung_lesen, benutzer) is None


# ------------------------------------------------------------------------ Protokoll
async def test_protokoll_seitenweise_mit_gesamt(umgebung):
    alle = await umgebung.ok("protokoll", je_seite=200)
    gesamt = alle["gesamt"]
    assert gesamt == len(alle["eintraege"]) > 4
    seiten = []
    for seite in (1, 2, 3):
        teil = await umgebung.ok("protokoll", seite=seite, je_seite=2)
        assert teil["gesamt"] == gesamt
        assert len(teil["eintraege"]) == 2
        seiten += [e["id"] for e in teil["eintraege"]]
    assert seiten == [e["id"] for e in alle["eintraege"]][:6]
    nummern = [e["id"] for e in alle["eintraege"]]
    assert nummern in (sorted(nummern), sorted(nummern, reverse=True))
    letzte = await umgebung.ok("protokoll", seite=gesamt + 1, je_seite=1)
    assert letzte == letzte | {"eintraege": [], "gesamt": gesamt}


async def test_protokoll_gefiltert(umgebung):
    kennung = umgebung.ids["tankung_a1"]
    ergebnis = await umgebung.ok("protokoll", tabelle="tankung", eintrag_id=kennung)
    assert ergebnis["gesamt"] == 1
    (eintrag,) = ergebnis["eintraege"]
    assert eintrag["aktion"] == "anlegen"
    assert eintrag["benutzer"] == umgebung.benutzer["admin"].id
    assert eintrag["nachher"]["km"] == 10500
    nur_tankungen = await umgebung.ok("protokoll", tabelle="tankung", je_seite=200)
    assert {e["tabelle"] for e in nur_tankungen["eintraege"]} == {"tankung"}


# ----------------------------------------------------------------------- Papierkorb
async def test_papierkorb_ansehen_wiederherstellen_endgueltig(umgebung):
    erste, zweite = umgebung.ids["tankung_a1"], umgebung.ids["posten_positionen"]
    assert (await umgebung.ok("papierkorb")) == {"eintraege": []}
    await umgebung.ok("tankung_loeschen", eintrag_id=erste)
    await umgebung.ok("kostenposten_loeschen", eintrag_id=zweite)
    liste = (await umgebung.ok("papierkorb"))["eintraege"]
    assert {(e["tabelle"], e["id"]) for e in liste} == {
        ("tankung", erste),
        ("kostenposten", zweite),
    }
    assert (
        await umgebung.ok(
            "papierkorb_wiederherstellen", tabelle="tankung", eintrag_id=erste
        )
        == {}
    )
    assert (await umgebung.lesen("tankung", erste))["geloescht_am"] is None
    assert (
        await umgebung.ok(
            "papierkorb_endgueltig_loeschen",
            tabelle="kostenposten",
            eintrag_id=zweite,
            bestaetigt=True,
        )
        == {}
    )
    assert (await umgebung.ok("papierkorb")) == {"eintraege": []}
    await umgebung.erwarte(
        "not_found",
        "papierkorb_wiederherstellen",
        tabelle="kostenposten",
        eintrag_id=zweite,
    )


@pytest.mark.parametrize(
    "befehl", ["papierkorb_wiederherstellen", "papierkorb_endgueltig_loeschen"]
)
async def test_papierkorb_nur_fuer_geloeschte(umgebung, befehl):
    eingabe = {"tabelle": "tankung", "eintrag_id": umgebung.ids["tankung_a1"]}
    if befehl.endswith("endgueltig_loeschen"):
        eingabe["bestaetigt"] = True
    vorher = await umgebung.dump()
    await umgebung.erwarte("ungueltige_daten", befehl, **eingabe)
    assert await umgebung.dump() == vorher


async def test_erfassen_liefert_tankung_vollstaendig(umgebung):
    """D7: Betrag und Preis je Liter bleiben für „Erfassen“ sichtbar."""
    a = umgebung.ids["a"]
    tankungen = await umgebung.ok("tankungen", "erfassen", fahrzeug_id=a)
    assert [t["betrag_cent"] for t in tankungen["eintraege"]] == [7_000, 7_500, 7_000]
    zeilen = await umgebung.ok("tankungsliste", "erfassen", fahrzeug_id=a)
    assert all(z["cent_je_liter"] for z in zeilen["eintraege"])
    kennzahlen = await umgebung.ok("kennzahlen", "erfassen", fahrzeug_id=a)
    verbrauch = kennzahlen["verbrauch"]
    assert verbrauch["preis_je_liter_cent"]
    assert [s["betrag_cent"] for s in verbrauch["segmente"]]
    assert "kosten" not in kennzahlen
    neu = await umgebung.ok(
        "tankung_speichern", "erfassen", werte=tankung(a, "2025-07-09", 13000)
    )
    assert neu["betrag_cent"] == 7_000
