"""AP7b Teil A: Füllstand, Auswahllisten, Umbenennen, Verlauf, AdBlue bei der Tankung.

Sollwerte: `docs/arbeitspakete/AP07b.md` (Teil A, Pflichtprüfungen 1 bis 4a) und
`docs/03-schema-v1.sql`. Alle Werte sind erfunden.
"""

from __future__ import annotations

import json
from urllib.parse import urlsplit

import pytest

from custom_components.car_cost_pilot.kern.daten import papierkorb

from .hilfen_ap05 import datei, fahrzeugzeile, hochladen, kennung
from .hilfen_ha import kontext, roh
from .hilfen_ws import (
    BESITZ,
    FAHRZEUG,
    FEHLENDE_ID,
    KATEGORIEN_VOLL,
    SCHLUESSEL_KATEGORIEN,
    Umgebung,
    anlegen,
    posten,
    regel,
    tankung,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

UNGUELTIG = ("invalid_format", "ungueltige_daten")

VORGABEN_UNTERARTEN = {
    "versicherung": ["Haftpflicht", "Teilkasko", "Vollkasko"],
    "behoerde": ["Kfz-Steuer", "Zulassung", "Kennzeichen", "Hauptuntersuchung"],
    "wartung": [
        "Inspektion",
        "Reparatur",
        "Verschleißteile",
        "Nachrüstung",
        "Reifen",
        "Motoröl",
        "AdBlue",
        "Kühlmittel",
        "Scheibenwasser",
    ],
    "pflege": ["Wäsche", "Aufbereitung", "Pflegemittel"],
    "leasing_miete": ["Rate", "Sonderzahlung", "Abrechnung"],
    "dienstwagen": ["Geldwerter Vorteil", "Eigenanteil"],
    "sonstiges": ["Maut", "Vignette", "Parken", "Strafzettel"],
    "einnahme": ["Mitfahrer", "Teileverkauf", "THG-Prämie", "Bonus"],
    "einnahme_energie": [],
}
VORGABEN = {
    "tags": ["Urlaub", "Arbeit", "Anhänger", "Langstrecke", "Stadt", "Winter"],
    "unterarten": VORGABEN_UNTERARTEN,
    "kraftstoffsorten": {
        "benzin": ["Super E10", "Super E5", "Super Plus", "Premium-Benzin"],
        "diesel": ["Diesel", "Premium-Diesel", "HVO100"],
        "lpg": ["Autogas (LPG)"],
        "cng": ["Erdgas (CNG)"],
    },
    "kategorien": KATEGORIEN_VOLL,
}


def _feld_genannt(fehler: dict, feld: str) -> None:
    assert fehler["code"] in UNGUELTIG, fehler
    assert feld in fehler["message"], fehler


# ------------------------------------------------------------ Pflicht 2: Vorgaben
async def test_a2_ungespeichert_liefert_vollstaendige_vorgaben_ohne_zu_speichern(
    umgebung,
):
    vorher = await umgebung.dump()
    antwort = await umgebung.ok("auswahllisten", "erfassen")
    # Seit AP7c liefert der Befehl zusätzlich die Vorgaben für Land und Währung.
    assert antwort.pop("vorgaben") == {"land": "DE", "waehrung": "EUR"}
    assert antwort == VORGABEN
    assert await umgebung.dump() == vorher


async def test_a2_teilweise_gepflegt_ergaenzt_den_rest_mit_vorgaben(umgebung):
    await umgebung.ok("auswahlliste_speichern", liste="tags", werte=["Eins"])
    await umgebung.ok(
        "auswahlliste_speichern", liste="unterarten", werte={"wartung": ["Eigene"]}
    )
    await umgebung.ok(
        "auswahlliste_speichern", liste="kraftstoffsorten", werte={"diesel": ["Eigen"]}
    )
    antwort = await umgebung.ok("auswahllisten", "erfassen")
    assert antwort["tags"] == ["Eins"]
    assert antwort["unterarten"] == VORGABEN_UNTERARTEN | {"wartung": ["Eigene"]}
    assert antwort["kraftstoffsorten"] == VORGABEN["kraftstoffsorten"] | {
        "diesel": ["Eigen"]
    }
    assert antwort["kategorien"] == KATEGORIEN_VOLL


async def test_a2_gespeicherte_leere_liste_bleibt_leer(umgebung):
    await umgebung.ok("auswahlliste_speichern", liste="tags", werte=[])
    await umgebung.ok(
        "auswahlliste_speichern", liste="unterarten", werte={"wartung": []}
    )
    await umgebung.ok(
        "auswahlliste_speichern", liste="kraftstoffsorten", werte={"benzin": []}
    )
    antwort = await umgebung.ok("auswahllisten", "erfassen")
    assert antwort["tags"] == []
    assert antwort["unterarten"]["wartung"] == []
    assert antwort["unterarten"]["pflege"] == VORGABEN_UNTERARTEN["pflege"]
    assert antwort["kraftstoffsorten"]["benzin"] == []
    assert antwort["kraftstoffsorten"]["diesel"] == [
        "Diesel",
        "Premium-Diesel",
        "HVO100",
    ]


def _werte(liste: str, wert) -> object:
    if liste == "tags":
        return wert
    if liste == "unterarten":
        return {"wartung": wert}
    return {"benzin": wert}


@pytest.mark.parametrize("liste", ["tags", "unterarten", "kraftstoffsorten"])
@pytest.mark.parametrize(
    "ungueltig",
    [[""], [" a"], ["a "], ["\tb"], ["a" * 61], ["a", "a"], ["Ab", "Ab"]],
    ids=["leer", "vorn", "hinten", "tab", "61", "doppelt", "doppelt_gross"],
)
async def test_a2_listenwerte_regeln_verletzt(umgebung, liste, ungueltig):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "auswahlliste_speichern", liste=liste, werte=_werte(liste, ungueltig)
    )
    assert fehler["code"] in UNGUELTIG, fehler
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("liste", ["tags", "unterarten", "kraftstoffsorten"])
async def test_a2_listenwerte_grenze_60_zeichen_gueltig(umgebung, liste):
    werte = _werte(liste, ["a" * 60, "Ä b"])
    await umgebung.ok("auswahlliste_speichern", liste=liste, werte=werte)
    antwort = await umgebung.ok("auswahllisten", "erfassen")
    assert antwort[liste] == (
        werte
        if liste == "tags"
        else (VORGABEN[liste] | werte)  # unveränderte Gruppen aus den Vorgaben
    )


@pytest.mark.parametrize(
    ("liste", "werte"),
    [
        ("kraftstoffsorten", ["Super E10"]),
        ("kraftstoffsorten", {"wasserstoff": ["H2"]}),
        ("kraftstoffsorten", {"benzin": "Super E10"}),
        ("unterarten", {"gibt_es_nicht": ["a"]}),
        ("unterarten", ["a"]),
        ("kategorien", {"wartung": "x"}),
    ],
)
async def test_a2_altes_und_falsches_format_abgelehnt(umgebung, liste, werte):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("auswahlliste_speichern", liste=liste, werte=werte)
    assert fehler["code"] in UNGUELTIG, fehler
    assert await umgebung.dump() == vorher


def _kat(**abweichung) -> list[dict]:
    return (
        [dict(k) for k in KATEGORIEN_VOLL]
        if not abweichung
        else [k | abweichung.get(k["schluessel"], {}) for k in KATEGORIEN_VOLL]
    )


async def test_a2_kategorien_speichern_und_reihenfolge_bleibt(umgebung):
    werte = list(reversed(_kat(wartung={"name": "Werkstatt", "aktiv": False})))
    werte[0] = werte[0] | {"name": "n" * 60}
    assert (
        await umgebung.ok("auswahlliste_speichern", liste="kategorien", werte=werte)
        == {}
    )
    assert (await umgebung.ok("auswahllisten", "finanz"))["kategorien"] == werte


KATEGORIEN_UNGUELTIG = {
    "eine_fehlt": KATEGORIEN_VOLL[:-1],
    "doppelt": KATEGORIEN_VOLL[:-1] + [KATEGORIEN_VOLL[0]],
    "unbekannt": KATEGORIEN_VOLL[:-1]
    + [{"schluessel": "gibt_es_nicht", "name": None, "aktiv": True}],
    "name_leer": _kat(wartung={"name": ""}),
    "name_61": _kat(wartung={"name": "n" * 61}),
    "name_zahl": _kat(wartung={"name": 5}),
    "aktiv_text": _kat(wartung={"aktiv": "ja"}),
    "aktiv_zahl": _kat(wartung={"aktiv": 1}),
    "keine_aktiv": [k | {"aktiv": False} for k in KATEGORIEN_VOLL],
    "leer": [],
}


@pytest.mark.parametrize("fall", KATEGORIEN_UNGUELTIG)
async def test_a2_kategorien_regeln_verletzt(umgebung, fall):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "auswahlliste_speichern", liste="kategorien", werte=KATEGORIEN_UNGUELTIG[fall]
    )
    assert fehler["code"] in UNGUELTIG, fehler
    assert await umgebung.dump() == vorher


async def test_a2_nur_eine_kategorie_aktiv_genuegt(umgebung):
    werte = [k | {"aktiv": k["schluessel"] == "sonstiges"} for k in KATEGORIEN_VOLL]
    await umgebung.ok("auswahlliste_speichern", liste="kategorien", werte=werte)
    assert [k["schluessel"] for k in KATEGORIEN_VOLL] == list(SCHLUESSEL_KATEGORIEN)


# ------------------------------------------------------------- Pflicht 3: Rechte
MATRIX = {
    "auswahllisten": {"admin", "erfassen", "finanz", "beide"},
    "auswahlliste_speichern": {"admin"},
    "auswahlwert_umbenennen": {"admin"},
    "verlauf": {"admin", "finanz", "beide"},
}


@pytest.mark.parametrize("befehl", MATRIX)
@pytest.mark.parametrize("profil", ["admin", "erfassen", "finanz", "beide", "ohne"])
async def test_a3_rechtematrix(umgebung, befehl, profil):
    eingabe = await umgebung.eingabe(befehl, profil)
    vorher = await umgebung.dump()
    if profil in MATRIX[befehl]:
        await umgebung.ok(befehl, profil, **eingabe)
    else:
        await umgebung.erwarte("unauthorized", befehl, profil, **eingabe)
        assert await umgebung.dump() == vorher


# ---------------------------------------------------------- Verlauf (A4)
@pytest.mark.parametrize("profil", ["admin", "finanz", "beide"])
async def test_a4_verlauf_liefert_eintraege(umgebung, profil):
    antwort = await umgebung.ok("verlauf", profil, fahrzeug_id=umgebung.ids["a"])
    assert set(antwort) == {"eintraege"}
    assert isinstance(antwort["eintraege"], list)


async def test_a4_verlauf_wiederholt_gleich_und_ohne_fahrzeug_ungueltig(umgebung):
    erste = await umgebung.ok("verlauf", fahrzeug_id=umgebung.ids["a"])
    assert await umgebung.ok("verlauf", fahrzeug_id=umgebung.ids["a"]) == erste
    fehler = await umgebung.fehler("verlauf")
    assert fehler["code"] == "invalid_format"
    await umgebung.erwarte("not_found", "verlauf", fahrzeug_id=FEHLENDE_ID)


# ---------------------------------------------------------------- Füllstand (A1)
def _voll(umgebung, **abweichung) -> dict:
    return tankung(umgebung.ids["a"], "2025-07-01", 12500, **abweichung)


@pytest.mark.parametrize("wert", [1, 50, 100])
async def test_a1_fuellstand_gueltig_bei_teilbetankung(umgebung, wert):
    werte = _voll(umgebung, voll=False, fuellstand_prozent=wert)
    antwort = await umgebung.ok("tankung_speichern", "erfassen", werte=werte)
    liste = await umgebung.ok("tankungen", "erfassen", fahrzeug_id=umgebung.ids["a"])
    zeilen = [z for z in liste["eintraege"] if z.get("fuellstand_prozent") == wert]
    assert len(zeilen) == 1, antwort


async def test_a1_ohne_fuellstand_bleibt_leer(umgebung):
    await umgebung.ok("tankung_speichern", werte=_voll(umgebung, voll=False))
    liste = await umgebung.ok("tankungen", fahrzeug_id=umgebung.ids["a"])
    assert [z for z in liste["eintraege"] if z["km"] == 12500][0].get(
        "fuellstand_prozent"
    ) is None


@pytest.mark.parametrize(
    "abweichung",
    [
        {"voll": False, "fuellstand_prozent": 0},
        {"voll": False, "fuellstand_prozent": 101},
        {"voll": False, "fuellstand_prozent": -5},
        {"voll": False, "fuellstand_prozent": "halb"},
        {"voll": False, "fuellstand_prozent": 50.5},
        {"voll": True, "fuellstand_prozent": 50},
        {"fuellstand_prozent": 50},
    ],
    ids=["null", "101", "negativ", "text", "bruch", "voll", "voll_standard"],
)
async def test_a1_fuellstand_verletzt_nennt_das_feld(umgebung, abweichung):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "tankung_speichern", werte=_voll(umgebung, **abweichung)
    )
    _feld_genannt(fehler, "fuellstand_prozent")
    assert "halb" not in fehler["message"]
    assert await umgebung.dump() == vorher


async def test_a1_aenderung_auf_voll_mit_fuellstand_abgelehnt(umgebung):
    werte = _voll(umgebung, voll=False, fuellstand_prozent=40)
    await umgebung.ok("tankung_speichern", werte=werte)
    liste = await umgebung.ok("tankungen", fahrzeug_id=umgebung.ids["a"])
    kennung_ = [z for z in liste["eintraege"] if z["km"] == 12500][0]["id"]
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "tankung_speichern", eintrag_id=kennung_, werte={"voll": True}
    )
    _feld_genannt(fehler, "fuellstand_prozent")
    assert await umgebung.dump() == vorher
    await umgebung.ok(
        "tankung_speichern",
        eintrag_id=kennung_,
        werte={"voll": True, "fuellstand_prozent": None},
    )
    gelesen = await umgebung.lesen("tankung", kennung_)
    assert gelesen["voll"] in (1, True)
    assert gelesen["fuellstand_prozent"] is None


# ------------------------------------------------ Füllstand und Auswahllisten: Datei
async def _export(umgebung, client) -> dict:
    url = (await umgebung.ok("export_vorbereiten"))["url"]
    antwort = await client.get(urlsplit(url).path)
    assert antwort.status == 200, antwort.status
    return json.loads((await antwort.read()).decode("utf-8"))


async def test_a1_export_enthaelt_fuellstand(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    await umgebung.ok(
        "tankung_speichern",
        werte=_voll(umgebung, voll=False, fuellstand_prozent=35),
    )
    inhalt = await _export(umgebung, client)
    zeilen = [
        z for z in inhalt["tabellen"]["tankung"] if z.get("fuellstand_prozent") == 35
    ]
    assert len(zeilen) == 1
    assert all("fuellstand_prozent" in z for z in inhalt["tabellen"]["tankung"])


async def test_a2_export_enthaelt_auswahl_kategorien(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    werte = _kat(wartung={"name": "Werkstatt"})
    await umgebung.ok("auswahlliste_speichern", liste="kategorien", werte=werte)
    inhalt = await _export(umgebung, client)
    eintraege = {z["schluessel"]: z["wert"] for z in inhalt["tabellen"]["einstellung"]}
    assert eintraege["auswahl_kategorien"] == werte


@pytest.fixture
async def leer(hass, hass_ws_client, hass_client):
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    await umgebung.client("admin")
    yield umgebung, await hass_client(umgebung.token["admin"])
    await umgebung.schliessen()


def _datei(**tankungsfelder) -> dict:
    fz = fahrzeugzeile(1)
    zeile = {"id": kennung(3)} | tankung(fz["id"], "2025-02-10", 10500)
    return datei(
        {
            "fahrzeug": [fz],
            "besitz": [{"id": kennung(2), "fahrzeug_id": fz["id"]} | BESITZ],
            "tankung": [zeile | tankungsfelder],
        }
    )


@pytest.mark.parametrize("wert", [1, 100])
async def test_a1_import_mit_fuellstand(leer, wert):
    umgebung, client = leer
    status, koerper = await hochladen(client, _datei(voll=0, fuellstand_prozent=wert))
    assert status == 200, (status, koerper)
    assert koerper["pruefbericht"]["gueltig"] is True, koerper["pruefbericht"]
    await umgebung.ok("import_ausfuehren", import_id=koerper["import_id"])
    assert (await umgebung.lesen("tankung", kennung(3)))["fuellstand_prozent"] == wert


async def test_a1_import_ohne_fuellstand_bleibt_moeglich(leer):
    umgebung, client = leer
    status, koerper = await hochladen(client, _datei())
    assert status == 200, (status, koerper)
    assert koerper["pruefbericht"]["gueltig"] is True, koerper["pruefbericht"]
    await umgebung.ok("import_ausfuehren", import_id=koerper["import_id"])
    assert (await umgebung.lesen("tankung", kennung(3)))["fuellstand_prozent"] is None


@pytest.mark.parametrize(
    "felder",
    [
        {"voll": 0, "fuellstand_prozent": 0},
        {"voll": 0, "fuellstand_prozent": 101},
        {"voll": 0, "fuellstand_prozent": "halb"},
        {"voll": 1, "fuellstand_prozent": 50},
    ],
)
async def test_a1_import_mit_ungueltigem_fuellstand_abgelehnt(leer, felder):
    umgebung, client = leer
    vorher = await umgebung.dump()
    status, koerper = await hochladen(client, _datei(**felder))
    assert status != 200 or koerper["pruefbericht"]["gueltig"] is False
    assert await umgebung.dump() == vorher


# ---------------------------------------------------------- Umbenennen (A3, Pflicht 4)
async def _bestand(u) -> dict[str, str]:
    """Listen und Datensätze, an denen das Umbenennen geprüft wird."""
    await u.ok("auswahlliste_speichern", liste="tags", werte=["Urlaub", "Arbeit"])
    await u.ok(
        "auswahlliste_speichern",
        liste="unterarten",
        werte={
            "versicherung": ["Haftpflicht", "Teilkasko"],
            "wartung": ["Haftpflicht"],
        },
    )
    await u.ok(
        "auswahlliste_speichern",
        liste="kraftstoffsorten",
        werte={"benzin": ["Super E10", "Premium"], "diesel": ["Diesel", "Premium"]},
    )
    a = u.ids["a"]
    k: dict[str, str] = {}

    async def neu(name, tabelle, werte, wer=None, quelle="manuell"):
        k[name] = await u.db(anlegen, tabelle, werte, wer, quelle)

    await neu(
        "fb",
        "fahrzeug",
        FAHRZEUG | {"name": "Benzin Eins", "kraftstoffsorte_standard": "Premium"},
    )
    await neu(
        "fd",
        "fahrzeug",
        FAHRZEUG
        | {
            "name": "Diesel Eins",
            "kraftstoffart": "diesel",
            "kraftstoffsorte_standard": "Premium",
        },
    )
    await neu(
        "tb",
        "tankung",
        tankung(
            k["fb"],
            "2025-07-01",
            30000,
            tags=["Urlaub", "Arbeit"],
            kraftstoffsorte="Premium",
        ),
    )
    await neu(
        "td",
        "tankung",
        tankung(
            k["fd"], "2025-07-02", 5000, tags=["Urlaub"], kraftstoffsorte="Premium"
        ),
    )
    await neu(
        "tbp",
        "tankung",
        tankung(
            k["fb"], "2025-07-03", 30100, tags=["Urlaub"], kraftstoffsorte="Premium"
        ),
    )
    await neu(
        "pv",
        "kostenposten",
        posten(
            a,
            "2025-07-04",
            kategorie="versicherung",
            unterart="Haftpflicht",
            tags=["Urlaub"],
        ),
    )
    await neu(
        "pw",
        "kostenposten",
        posten(
            a,
            "2025-07-05",
            kategorie="wartung",
            unterart="Haftpflicht",
            tags=["Dienstreise", "Urlaub"],
        ),
    )
    await neu(
        "pt",
        "kostenposten",
        posten(a, "2025-07-06", kategorie="wartung", unterart="Haftpflicht"),
    )
    await neu(
        "pk",
        "kostenposten",
        posten(
            a,
            "2025-07-07",
            kategorie="versicherung",
            unterart="Haftpflicht",
            tags=["Urlaub"],
        ),
    )
    await neu(
        "rv", "regel", regel(a, unterart="Haftpflicht", bezeichnung="Haftpflicht Zwei")
    )
    await neu(
        "offen",
        "kostenposten",
        posten(
            a,
            "2025-02-28",
            kategorie="versicherung",
            unterart="Haftpflicht",
            betrag_cent=40_000,
            status="offen",
            regel_id=k["rv"],
            regel_faellig_am="2025-02-28",
        ),
        None,
        "regel",
    )

    def papierkorb_legen(v):
        for tabelle, name in (("tankung", "tbp"), ("kostenposten", "pk")):
            papierkorb.loeschen(v, tabelle, k[name], kontext())

    await u.db(papierkorb_legen)
    return k


def _liste(wert) -> list:
    return json.loads(wert) if isinstance(wert, str) else wert


async def _protokoll(u) -> list[tuple]:
    def lesen(v):
        return v.execute(
            "SELECT tabelle, eintrag_id, aktion FROM protokoll ORDER BY id"
        ).fetchall()

    return [tuple(z) for z in await u.db(lesen)]


async def _umbenennen(u, k, erwartet: dict[str, str], **eingabe) -> None:
    """Führt aus und prüft Anzahl und genau einen Protokolleintrag je Datensatz."""
    vorher = await _protokoll(u)
    antwort = await u.ok("auswahlwert_umbenennen", **eingabe)
    assert antwort == {"geaendert": len(erwartet)}
    neu = (await _protokoll(u))[len(vorher) :]
    for name, tabelle in erwartet.items():
        assert neu.count((tabelle, k[name], "aendern")) == 1, (name, neu)
    nicht_liste = [e for e in neu if e[0] != "einstellung"]
    assert len(nicht_liste) == len(erwartet), neu


async def test_a3_tags_umbenennen(umgebung):
    u = umgebung
    k = await _bestand(u)
    await _umbenennen(
        u,
        k,
        {"tb": "tankung", "td": "tankung", "pv": "kostenposten", "pw": "kostenposten"},
        liste="tags",
        alt="Urlaub",
        neu="Dienstreise",
    )
    assert (await u.ok("auswahllisten", "erfassen"))["tags"] == [
        "Dienstreise",
        "Arbeit",
    ]
    for name, soll in (
        ("tb", ["Dienstreise", "Arbeit"]),
        ("td", ["Dienstreise"]),
        ("pv", ["Dienstreise"]),
        ("pw", ["Dienstreise"]),
        ("tbp", ["Urlaub"]),
        ("pk", ["Urlaub"]),
    ):
        tabelle = "tankung" if name.startswith("t") else "kostenposten"
        assert _liste((await u.lesen(tabelle, k[name]))["tags"]) == soll, name


async def test_a3_unterart_nur_in_der_gruppe_umbenennen(umgebung):
    u = umgebung
    k = await _bestand(u)
    vorher = {n: await u.lesen("kostenposten", k[n]) for n in ("pw", "pt", "pk")}
    await _umbenennen(
        u,
        k,
        {"pv": "kostenposten", "offen": "kostenposten", "rv": "regel"},
        liste="unterarten",
        gruppe="versicherung",
        alt="Haftpflicht",
        neu="Haftpflicht Plus",
    )
    antwort = await u.ok("auswahllisten", "erfassen")
    assert antwort["unterarten"]["versicherung"] == ["Haftpflicht Plus", "Teilkasko"]
    assert antwort["unterarten"]["wartung"] == ["Haftpflicht"]
    for name, tabelle in (
        ("pv", "kostenposten"),
        ("offen", "kostenposten"),
        ("rv", "regel"),
    ):
        assert (await u.lesen(tabelle, k[name]))["unterart"] == "Haftpflicht Plus"
    for name, alt in vorher.items():
        assert await u.lesen("kostenposten", k[name]) == alt
    offen = await u.lesen("kostenposten", k["offen"])
    assert offen["status"] == "offen"
    assert offen["erstellt_von"] is None


async def test_a3_kraftstoffsorte_nur_beim_kraftstofftyp_umbenennen(umgebung):
    u = umgebung
    k = await _bestand(u)
    vorher = {
        "td": await u.lesen("tankung", k["td"]),
        "fd": await u.lesen("fahrzeug", k["fd"]),
        "tbp": await u.lesen("tankung", k["tbp"]),
    }
    await _umbenennen(
        u,
        k,
        {"tb": "tankung", "fb": "fahrzeug"},
        liste="kraftstoffsorten",
        gruppe="benzin",
        alt="Premium",
        neu="Premium Plus",
    )
    antwort = await u.ok("auswahllisten", "erfassen")
    assert antwort["kraftstoffsorten"]["benzin"] == ["Super E10", "Premium Plus"]
    assert antwort["kraftstoffsorten"]["diesel"] == ["Diesel", "Premium"]
    assert (await u.lesen("tankung", k["tb"]))["kraftstoffsorte"] == "Premium Plus"
    assert (await u.lesen("fahrzeug", k["fb"]))[
        "kraftstoffsorte_standard"
    ] == "Premium Plus"
    for name, tabelle in (("td", "tankung"), ("fd", "fahrzeug"), ("tbp", "tankung")):
        assert await u.lesen(tabelle, k[name]) == vorher[name]


@pytest.mark.parametrize(
    ("eingabe", "feld"),
    [
        ({"liste": "tags", "alt": "Unbekannt", "neu": "Neu"}, "alt"),
        ({"liste": "tags", "alt": "Urlaub", "neu": "Arbeit"}, "neu"),
        ({"liste": "tags", "alt": "Urlaub", "neu": ""}, "neu"),
        ({"liste": "tags", "alt": "Urlaub", "neu": " Neu"}, "neu"),
        ({"liste": "tags", "alt": "Urlaub", "neu": "n" * 61}, "neu"),
        ({"liste": "tags", "alt": "Urlaub", "neu": "Neu", "gruppe": "x"}, "gruppe"),
        ({"liste": "unterarten", "alt": "Haftpflicht", "neu": "Neu"}, "gruppe"),
        (
            {"liste": "unterarten", "gruppe": "gibt_es_nicht", "alt": "a", "neu": "b"},
            "gruppe",
        ),
        (
            {
                "liste": "unterarten",
                "gruppe": "versicherung",
                "alt": "Wäsche",
                "neu": "N",
            },
            "alt",
        ),
        (
            {
                "liste": "unterarten",
                "gruppe": "versicherung",
                "alt": "Haftpflicht",
                "neu": "Teilkasko",
            },
            "neu",
        ),
        ({"liste": "kraftstoffsorten", "alt": "Super E10", "neu": "Neu"}, "gruppe"),
        (
            {
                "liste": "kraftstoffsorten",
                "gruppe": "diesel",
                "alt": "Super E10",
                "neu": "N",
            },
            "alt",
        ),
    ],
)
async def test_a3_ungueltige_umbenennung_aendert_nichts(umgebung, eingabe, feld):
    await _bestand(umgebung)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler("auswahlwert_umbenennen", **eingabe)
    _feld_genannt(fehler, feld)
    assert await umgebung.dump() == vorher


async def test_a3_unbekannte_liste_abgelehnt(umgebung):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "auswahlwert_umbenennen", liste="farben", alt="a", neu="b"
    )
    assert fehler["code"] in UNGUELTIG
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    ("tabelle", "eingabe"),
    [
        ("kostenposten", {"liste": "tags", "alt": "Urlaub", "neu": "Dienstreise"}),
        ("tankung", {"liste": "tags", "alt": "Urlaub", "neu": "Dienstreise"}),
        (
            "fahrzeug",
            {
                "liste": "kraftstoffsorten",
                "gruppe": "benzin",
                "alt": "Premium",
                "neu": "Premium Plus",
            },
        ),
        (
            "regel",
            {
                "liste": "unterarten",
                "gruppe": "versicherung",
                "alt": "Haftpflicht",
                "neu": "Haftpflicht Plus",
            },
        ),
    ],
)
async def test_a3_fehler_mitten_in_der_umbenennung_verwirft_alles(
    umgebung, tabelle, eingabe
):
    await _bestand(umgebung)

    def sperre(v):
        v.execute(
            f"CREATE TRIGGER sperre BEFORE UPDATE ON {tabelle} "
            "BEGIN SELECT RAISE(ABORT, 'gesperrt'); END"
        )

    await umgebung.db(sperre)
    vorher = await umgebung.dump()
    antwort = await umgebung.ws("admin", "auswahlwert_umbenennen", **eingabe)
    assert not antwort["success"]
    assert await umgebung.dump() == vorher


# --------------------------------------------------------------- AdBlue (A6, 4a)
ADBLUE = {"menge_ml": 10_200, "betrag_cent": 1_850}


async def _diesel(umgebung) -> str:
    return await umgebung.db(
        anlegen,
        "fahrzeug",
        FAHRZEUG | {"name": "Diesel Zwei", "kraftstoffart": "diesel"},
        None,
    )


async def _posten_von(umgebung, fahrzeug_id: str) -> list[dict]:
    def lesen(v):
        zeilen = v.execute(
            "SELECT id FROM kostenposten WHERE fahrzeug_id = ?", (fahrzeug_id,)
        ).fetchall()
        return [z[0] for z in zeilen]

    return [await umgebung.lesen("kostenposten", i) for i in await umgebung.db(lesen)]


async def _tankungen_von(umgebung, fahrzeug_id: str) -> list[str]:
    def lesen(v):
        return [
            z[0]
            for z in v.execute(
                "SELECT id FROM tankung WHERE fahrzeug_id = ?", (fahrzeug_id,)
            )
        ]

    return await umgebung.db(lesen)


async def test_a6_tankung_mit_adblue_legt_beide_datensaetze_an(umgebung):
    fz = await _diesel(umgebung)
    vorher = await _protokoll(umgebung)
    werte = tankung(fz, "2025-07-01", 40000)
    await umgebung.ok("tankung_speichern", "erfassen", werte=werte, adblue=ADBLUE)
    assert len(await _tankungen_von(umgebung, fz)) == 1
    eintraege = await _posten_von(umgebung, fz)
    assert len(eintraege) == 1
    ab = eintraege[0]
    assert ab["kategorie"] == "wartung"
    assert ab["unterart"] == "AdBlue"
    assert ab["bezeichnung"] == "AdBlue"
    assert ab["material"] == "10,20 L"
    assert ab["betrag_cent"] == 1_850
    assert ab["datum"] == "2025-07-01"
    assert ab["km"] == 40000
    assert ab["erstellt_von"] == umgebung.benutzer["erfassen"].id
    neu = [
        e for e in (await _protokoll(umgebung))[len(vorher) :] if e[0] != "einstellung"
    ]
    assert sorted((t, a) for t, _, a in neu) == [
        ("kostenposten", "anlegen"),
        ("tankung", "anlegen"),
    ]


async def test_a6_betrag_null_ist_gueltig_und_beide_sind_danach_unabhaengig(umgebung):
    fz = await _diesel(umgebung)
    await umgebung.ok(
        "tankung_speichern",
        werte=tankung(fz, "2025-07-01", 40000),
        adblue={"menge_ml": 5_000, "betrag_cent": 0},
    )
    (ab,) = await _posten_von(umgebung, fz)
    assert ab["betrag_cent"] == 0
    assert ab["material"] == "5,00 L"
    (tankung_id,) = await _tankungen_von(umgebung, fz)
    await umgebung.ok("tankung_loeschen", eintrag_id=tankung_id)
    (danach,) = await _posten_von(umgebung, fz)
    assert danach["id"] == ab["id"]
    assert danach["geloescht_am"] is None


async def test_a6_unterart_leer_wenn_adblue_nicht_in_der_liste(umgebung):
    fz = await _diesel(umgebung)
    await umgebung.ok(
        "auswahlliste_speichern", liste="unterarten", werte={"wartung": ["Inspektion"]}
    )
    await umgebung.ok(
        "tankung_speichern", werte=tankung(fz, "2025-07-01", 40000), adblue=ADBLUE
    )
    (ab,) = await _posten_von(umgebung, fz)
    assert ab["unterart"] in (None, "")
    assert ab["bezeichnung"] == "AdBlue"


@pytest.mark.parametrize(
    "adblue",
    [
        {"menge_ml": 0, "betrag_cent": 100},
        {"menge_ml": -5, "betrag_cent": 100},
        {"menge_ml": 1000, "betrag_cent": -1},
        {"menge_ml": 1000},
        {"betrag_cent": 100},
        {},
        {"menge_ml": "viel", "betrag_cent": 100},
        {"menge_ml": 1000, "betrag_cent": 1.5},
        {"menge_ml": 1000, "betrag_cent": 100, "extra": 1},
        None,
        "AdBlue",
    ],
)
async def test_a6_ungueltige_adblue_angaben_speichern_nichts(umgebung, adblue):
    fz = await _diesel(umgebung)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "tankung_speichern", werte=tankung(fz, "2025-07-01", 40000), adblue=adblue
    )
    assert fehler["code"] in UNGUELTIG, fehler
    assert await umgebung.dump() == vorher


async def test_a6_nicht_diesel_abgelehnt(umgebung):
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "tankung_speichern",
        werte=tankung(umgebung.ids["a"], "2025-07-01", 40000),
        adblue=ADBLUE,
    )
    _feld_genannt(fehler, "adblue")
    assert await umgebung.dump() == vorher


async def test_a6_nur_beim_anlegen_nicht_beim_aendern(umgebung):
    fz = await _diesel(umgebung)
    await umgebung.ok("tankung_speichern", werte=tankung(fz, "2025-07-01", 40000))
    (tankung_id,) = await _tankungen_von(umgebung, fz)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "tankung_speichern",
        eintrag_id=tankung_id,
        werte={"kommentar": "neu"},
        adblue=ADBLUE,
    )
    _feld_genannt(fehler, "adblue")
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("sperre", ["kostenposten", "tankung"])
async def test_a6_scheitert_ein_datensatz_wird_keiner_gespeichert(umgebung, sperre):
    fz = await _diesel(umgebung)

    def trigger(v):
        v.execute(
            f"CREATE TRIGGER sperre BEFORE INSERT ON {sperre} "
            "BEGIN SELECT RAISE(ABORT, 'gesperrt'); END"
        )

    await umgebung.db(trigger)
    vorher = await umgebung.dump()
    antwort = await umgebung.ws(
        "admin",
        "tankung_speichern",
        werte=tankung(fz, "2025-07-01", 40000),
        adblue=ADBLUE,
    )
    assert not antwort["success"]
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize("profil", ["finanz", "ohne"])
async def test_a6_ohne_erfassen_recht_nichts_gespeichert(umgebung, profil):
    fz = await _diesel(umgebung)
    vorher = await umgebung.dump()
    await umgebung.erwarte(
        "unauthorized",
        "tankung_speichern",
        profil,
        werte=tankung(fz, "2025-07-01", 40000),
        adblue=ADBLUE,
    )
    assert await umgebung.dump() == vorher


async def test_a6_ohne_adblue_entsteht_kein_kostenposten(umgebung):
    fz = await _diesel(umgebung)
    await umgebung.ok("tankung_speichern", werte=tankung(fz, "2025-07-01", 40000))
    assert await _posten_von(umgebung, fz) == []


async def test_hilfe_roh_ist_verfuegbar():
    assert callable(roh)
