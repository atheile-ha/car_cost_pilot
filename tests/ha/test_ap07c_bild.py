"""AP7c Teil D: Fahrzeugbilder (Pflichtprüfung 26) und Rechte der Verwaltung (27).

Sollwerte: `docs/arbeitspakete/AP07c.md` (Teil D). JPEG-Dateien entstehen im Test mit
Pillow (`hilfen_bild`); alle Werte sind erfunden.
"""

from __future__ import annotations

import json
import os
from urllib.parse import urlsplit

import pytest

from custom_components.car_cost_pilot.kern.daten import bild as bildparser
from custom_components.car_cost_pilot.kern.daten import papierkorb
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten

from .hilfen_ap05 import datei, fahrzeugzeile, hochladen, kennung, zaehler
from .hilfen_bild import b64, jpeg, jpeg_base64, mit_segment, png
from .hilfen_ha import kontext
from .hilfen_ws import (
    BESITZ,
    FEHLENDE_ID,
    PROFILE,
    Umgebung,
    benutzer_anlegen,
    darf,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

PRAEFIX = "data:image/jpeg;base64,"
BEFEHLE_BILD = [
    "fahrzeugbilder_klein",
    "fahrzeugbild",
    "fahrzeugbild_speichern",
    "fahrzeugbild_loeschen",
]


def _paar(breite=640, hoehe=480, **kw) -> dict:
    return {
        "klein": jpeg_base64(breite // 4, hoehe // 4, **kw),
        "gross": jpeg_base64(breite, hoehe, **kw),
    }


async def _speichern(umgebung, profil="admin", fahrzeug=None, **teile):
    return await umgebung.ok(
        "fahrzeugbild_speichern",
        profil,
        fahrzeug_id=fahrzeug or umgebung.ids["a"],
        **(_paar() | teile),
    )


async def _grund(umgebung, **teile) -> str:
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "fahrzeugbild_speichern", fahrzeug_id=umgebung.ids["a"], **(_paar() | teile)
    )
    assert fehler["code"] == "ungueltige_daten", fehler
    assert await umgebung.dump() == vorher
    return fehler["message"]


# ------------------------------------------------------------ Speichern und Lesen
@pytest.mark.parametrize("progressiv", [False, True])
async def test_p26_gueltig_speichern_und_lesen(umgebung, progressiv):
    paar = _paar(progressiv=progressiv)
    await umgebung.ok("fahrzeugbild_speichern", fahrzeug_id=umgebung.ids["a"], **paar)
    klein = await umgebung.ok("fahrzeugbilder_klein", "erfassen")
    assert klein["bilder"][umgebung.ids["a"]] == PRAEFIX + paar["klein"]
    assert umgebung.ids["b"] not in klein["bilder"]
    gross = await umgebung.ok("fahrzeugbild", "finanz", fahrzeug_id=umgebung.ids["a"])
    assert gross == {"gross": PRAEFIX + paar["gross"]}


async def test_p26_klein_mit_auswahl_und_ersetzen(umgebung):
    a, b = umgebung.ids["a"], umgebung.ids["b"]
    await _speichern(umgebung, fahrzeug=a)
    await _speichern(umgebung, fahrzeug=b)
    nur_a = await umgebung.ok("fahrzeugbilder_klein", "erfassen", fahrzeug_ids=[a])
    assert set(nur_a["bilder"]) == {a}
    neu = _paar(320, 240)
    await umgebung.ok("fahrzeugbild_speichern", fahrzeug_id=a, **neu)
    antwort = await umgebung.ok("fahrzeugbild", fahrzeug_id=a)
    assert antwort["gross"] == PRAEFIX + neu["gross"]


async def test_p26_mehr_als_50_kennungen_abgelehnt(umgebung):
    kennungen = [kennung(n) for n in range(51)]
    fehler = await umgebung.fehler("fahrzeugbilder_klein", fahrzeug_ids=kennungen)
    assert fehler["code"] in ("invalid_format", "ungueltige_daten")


async def test_p26_ohne_bild_not_found_und_leere_liste(umgebung):
    await umgebung.erwarte("not_found", "fahrzeugbild", fahrzeug_id=umgebung.ids["a"])
    assert (await umgebung.ok("fahrzeugbilder_klein"))["bilder"] == {}
    await umgebung.erwarte("not_found", "fahrzeugbild", fahrzeug_id=FEHLENDE_ID)


# ------------------------------------------------------------------ Parser, unmittelbar
_SOF = b"\xff\xc0\x00\x08\x08\x00\x78\x00\xa0\x00"
_ENDE = b"\xff\xd9"
_KAPUTT = {
    # Segmentlänge kleiner als 2 oder über das Dateiende hinaus
    "laenge_null": b"\xff\xd8\xff\xdb\x00\x01" + _ENDE,
    "laenge_zu_gross": b"\xff\xd8\xff\xdb\xff\xff" + _ENDE,
    # Bilddaten reichen bis zum Ende, keine Marke folgt
    "scan_ohne_ende": b"\xff\xd8" + _SOF + b"\xff\xda\x00\x04" + _ENDE,
    # Bytes statt einer Marke zwischen den Segmenten
    "zwischen_segmenten": b"\xff\xd8\xff\xe0\x00\x02\x00\x00" + _ENDE,
    "zweimal_sof": b"\xff\xd8" + _SOF + _SOF + _ENDE,
    "sof_zu_kurz": b"\xff\xd8\xff\xc0\x00\x02" + _ENDE,
    "scan_ohne_sof": b"\xff\xd8\xff\xda\x00\x02" + _ENDE,
    "andere_marke": b"\xff\xd8\xff\xc3\x00\x02" + _ENDE,
    "verschachtelt": b"\xff\xd8\xff\xd8\x00\x00" + _ENDE,
    "ohne_rahmen_und_scan": b"\xff\xd8\xff\xe0\x00\x02" + _ENDE,
    "ohne_scan": b"\xff\xd8" + _SOF + _ENDE,
    "segment_ueber_das_ende": b"\xff\xd8\xff\xe0\x00\x04\x00" + _ENDE,
}


@pytest.mark.parametrize("fall", list(_KAPUTT))
def test_p26_parser_lehnt_kaputte_struktur_ab(fall):
    with pytest.raises(UngueltigeDaten, match="kein_jpeg") as fehler:
        bildparser.pruefen(b64(_KAPUTT[fall]), "gross")
    assert fehler.value.grund == "kein_jpeg"


def test_p26_parser_lehnt_text_ohne_zeichenkette_ab():
    with pytest.raises(UngueltigeDaten, match="kein_jpeg"):
        bildparser.pruefen(12345, "klein")


@pytest.mark.parametrize("stelle", ["vor_marke", "vor_ende"])
def test_p26_fuellbytes_sind_zulaessig(stelle):
    gut = jpeg(160, 120)
    if stelle == "vor_marke":
        daten = gut[:2] + b"\xff" + gut[2:]
    else:
        daten = gut[:-2] + b"\xff" + gut[-2:]
    assert bildparser.pruefen(b64(daten), "klein")[1:] == (160, 120)


# ------------------------------------------------------------------ Parser-Matrix
def _faelle() -> dict:
    gut = jpeg(640, 480)
    klein = jpeg(160, 120)
    abgeschnitten = gut[: len(gut) // 2]
    return {
        "exif": (
            "gross",
            b64(mit_segment(gut, 0xE1, b"Exif\x00\x00" + b"x" * 20)),
            "metadaten",
        ),
        "kommentar": ("gross", b64(mit_segment(gut, 0xFE, b"Notiz")), "metadaten"),
        "klein_exif": (
            "klein",
            b64(mit_segment(klein, 0xE1, b"Exif\x00\x00")),
            "metadaten",
        ),
        "abgeschnitten": ("gross", b64(abgeschnitten), "kein_jpeg"),
        "ohne_ende": ("gross", b64(gut[:-2]), "kein_jpeg"),
        "falsche_signatur": ("gross", b64(b"\x00\x01" + gut[2:]), "kein_jpeg"),
        "png": ("gross", b64(png(640, 480)), "kein_jpeg"),
        "nachlauf": ("gross", b64(gut + b"\x00\x00"), "kein_jpeg"),
        "zufall": ("gross", b64(os.urandom(2000)), "kein_jpeg"),
        "leer": ("gross", b64(b""), "kein_jpeg"),
    }


@pytest.mark.parametrize("fall", list(_faelle()))
async def test_p26_beschaedigte_datei_wird_abgelehnt(umgebung, fall):
    teil, wert, grund = _faelle()[fall]
    nachricht = await _grund(umgebung, **{teil: wert})
    assert nachricht == f"Ungültige Angabe: {grund}."
    assert not wert or wert[:20] not in nachricht


@pytest.mark.parametrize(
    "wert", ["%%%", "abc", "AAAA====", " " + b64(jpeg(160, 120)), PRAEFIX + "AAAA"]
)
@pytest.mark.parametrize("teil", ["klein", "gross"])
async def test_p26_ungueltiges_base64(umgebung, teil, wert):
    await _grund(umgebung, **{teil: wert})


@pytest.mark.parametrize("teil", ["klein", "gross"])
async def test_p26_fehlender_teil_ist_ungueltig(umgebung, teil):
    paar = _paar()
    del paar[teil]
    fehler = await umgebung.fehler(
        "fahrzeugbild_speichern", fahrzeug_id=umgebung.ids["a"], **paar
    )
    assert fehler["code"] in ("invalid_format", "ungueltige_daten")


async def test_p26_zu_viele_bytes(umgebung):
    zu_gross = bytearray(jpeg(640, 480))
    zu_gross[-2:-2] = b"\x00" * 410_000
    nachricht = await _grund(umgebung, gross=b64(bytes(zu_gross)))
    assert nachricht == "Ungültige Angabe: zu_gross."
    zu_gross_klein = bytearray(jpeg(160, 120))
    zu_gross_klein[-2:-2] = b"\x00" * 62_000
    nachricht = await _grund(umgebung, klein=b64(bytes(zu_gross_klein)))
    assert nachricht == "Ungültige Angabe: zu_gross."


@pytest.mark.parametrize(
    ("teil", "breite", "hoehe"),
    [
        ("gross", 961, 480),
        ("gross", 640, 15),
        ("gross", 15, 15),
        ("klein", 321, 241),
        ("klein", 15, 15),
    ],
)
async def test_p26_masse_ausserhalb_des_bereichs(umgebung, teil, breite, hoehe):
    nachricht = await _grund(umgebung, **{teil: jpeg_base64(breite, hoehe)})
    assert nachricht == "Ungültige Angabe: masse."


async def test_p26_unterschiedliches_seitenverhaeltnis(umgebung):
    nachricht = await _grund(umgebung, klein=jpeg_base64(100, 100))
    assert nachricht == "Ungültige Angabe: masse."


async def test_p26_seitenverhaeltnis_innerhalb_der_toleranz(umgebung):
    await umgebung.ok(
        "fahrzeugbild_speichern",
        fahrzeug_id=umgebung.ids["a"],
        klein=jpeg_base64(161, 120),
        gross=jpeg_base64(640, 480),
    )


# --------------------------------------------------------- Rechte, Papierkorb, Löschen
@pytest.mark.parametrize("befehl", BEFEHLE_BILD)
@pytest.mark.parametrize("profil", list(PROFILE))
async def test_p26_rechtematrix(umgebung, befehl, profil):
    if befehl in ("fahrzeugbild", "fahrzeugbild_loeschen"):
        await _speichern(umgebung)
    eingabe = await umgebung.eingabe(befehl, profil)
    vorher = await umgebung.dump()
    if darf(profil, befehl):
        await umgebung.ok(befehl, profil, **eingabe)
    else:
        await umgebung.erwarte("unauthorized", befehl, profil, **eingabe)
        assert await umgebung.dump() == vorher


async def test_p26_unberechtigt_vor_pruefung_der_eingabe(umgebung):
    await umgebung.erwarte(
        "unauthorized",
        "fahrzeugbild_speichern",
        "erfassen",
        fahrzeug_id="kaputt",
        klein=1,
    )


async def test_p26_loeschen(umgebung):
    await _speichern(umgebung)
    await umgebung.ok("fahrzeugbild_loeschen", fahrzeug_id=umgebung.ids["a"])
    await umgebung.erwarte("not_found", "fahrzeugbild", fahrzeug_id=umgebung.ids["a"])
    await umgebung.erwarte(
        "not_found", "fahrzeugbild_loeschen", fahrzeug_id=umgebung.ids["a"]
    )


async def test_p26_fahrzeug_im_papierkorb_not_found_und_endgueltig_loeschen(umgebung):
    leer = await umgebung.leeres_fahrzeug()
    await _speichern(umgebung, fahrzeug=leer)
    await umgebung.db(lambda v: papierkorb.loeschen(v, "fahrzeug", leer, kontext()))
    await umgebung.erwarte("not_found", "fahrzeugbild", fahrzeug_id=leer)
    assert leer not in (await umgebung.ok("fahrzeugbilder_klein"))["bilder"]
    await umgebung.erwarte(
        "not_found", "fahrzeugbild_speichern", fahrzeug_id=leer, **_paar()
    )
    await umgebung.ok(
        "papierkorb_endgueltig_loeschen",
        tabelle="fahrzeug",
        eintrag_id=leer,
        bestaetigt=True,
    )
    zeilen = await umgebung.db(
        lambda v: v.execute(
            "SELECT count(*) FROM fahrzeugbild WHERE fahrzeug_id = ?", (leer,)
        ).fetchone()[0]
    )
    assert zeilen == 0


async def test_p26_protokoll_ohne_bilddaten(umgebung):
    paar = _paar()
    await umgebung.ok("fahrzeugbild_speichern", fahrzeug_id=umgebung.ids["a"], **paar)
    await umgebung.ok("fahrzeugbild_loeschen", fahrzeug_id=umgebung.ids["a"])
    text = json.dumps(await umgebung.ok("protokoll"))
    assert "fahrzeugbild" in text
    assert paar["klein"][:60] not in text
    assert paar["gross"][:60] not in text
    assert "base64" not in text


# --------------------------------------------------------------------- Export/Import
async def _export(umgebung, client) -> dict:
    url = (await umgebung.ok("export_vorbereiten"))["url"]
    antwort = await client.get(urlsplit(url).path)
    assert antwort.status == 200
    return json.loads((await antwort.read()).decode("utf-8"))


async def test_p26_export_enthaelt_bild_nur_wo_vorhanden(umgebung, hass_client):
    client = await hass_client(umgebung.token["admin"])
    paar = _paar()
    await umgebung.ok("fahrzeugbild_speichern", fahrzeug_id=umgebung.ids["a"], **paar)
    zeilen = {
        z["id"]: z for z in (await _export(umgebung, client))["tabellen"]["fahrzeug"]
    }
    assert zeilen[umgebung.ids["a"]]["fahrzeugbild"] == paar
    assert not zeilen[umgebung.ids["b"]].get("fahrzeugbild")


@pytest.fixture
async def leer(hass, hass_ws_client, hass_client):
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen(daten=False)
    await umgebung.client("admin")
    yield umgebung, await hass_client(umgebung.token["admin"])
    await umgebung.schliessen()


def _datei(bild=None) -> dict:
    fz = fahrzeugzeile(1)
    if bild is not None:
        fz = fz | {"fahrzeugbild": bild}
    return datei(
        {
            "fahrzeug": [fz],
            "besitz": [{"id": kennung(2), "fahrzeug_id": fz["id"]} | BESITZ],
        }
    )


async def test_p26_import_mit_und_ohne_bild(leer):
    umgebung, client = leer
    status, koerper = await hochladen(client, _datei(_paar()))
    assert status == 200, (status, koerper)
    assert koerper["pruefbericht"]["gueltig"] is True, koerper["pruefbericht"]
    await umgebung.ok("import_ausfuehren", import_id=koerper["import_id"])
    assert (await umgebung.ok("fahrzeugbild", fahrzeug_id=kennung(1)))["gross"]
    status, koerper = await hochladen(client, _datei())
    assert status == 200 and koerper["pruefbericht"]["gueltig"] is True, koerper


async def test_p26_import_gleiches_und_anderes_bild(leer):
    umgebung, client = leer
    paar = _paar()
    status, koerper = await hochladen(client, _datei(paar))
    assert status == 200, (status, koerper)
    await umgebung.ok("import_ausfuehren", import_id=koerper["import_id"])
    # Dieselbe Datei noch einmal: nichts Neues, nichts im Konflikt.
    status, koerper = await hochladen(client, _datei(paar))
    assert zaehler(koerper["pruefbericht"], "fahrzeug")["unveraendert"] == 1
    assert zaehler(koerper["pruefbericht"], "fahrzeug")["konflikt"] == 0
    # Anderes Bild zum selben Fahrzeug: Konflikt, nichts wird überschrieben.
    vorher = await umgebung.dump()
    status, koerper = await hochladen(client, _datei(_paar(320, 240)))
    assert status == 200, (status, koerper)
    assert zaehler(koerper["pruefbericht"], "fahrzeug")["konflikt"] == 1
    assert koerper["pruefbericht"]["gueltig"] is False
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    "bild",
    [
        {"klein": b64(png(80, 60)), "gross": jpeg_base64(320, 240)},
        {"klein": 12345, "gross": jpeg_base64(320, 240)},
        {"klein": jpeg_base64(80, 60)},
        {
            "klein": b64(mit_segment(jpeg(80, 60), 0xE1, b"Exif\x00\x00")),
            "gross": jpeg_base64(320, 240),
        },
    ],
    ids=["png", "kein_text", "teil_fehlt", "exif"],
)
async def test_p26_import_mit_ungueltigem_bild_abgelehnt(leer, bild):
    umgebung, client = leer
    vorher = await umgebung.dump()
    status, koerper = await hochladen(client, _datei(bild))
    assert not (status == 200 and koerper["pruefbericht"]["gueltig"]), koerper
    assert await umgebung.dump() == vorher


# --------------------------------------------- P27: Rechte der Verwaltungsbefehle
VERWALTUNG = [
    "fahrzeug_speichern",
    "fahrzeug_loeschen",
    "besitz_speichern",
    "besitz_loeschen",
    "regel_speichern",
    "regel_loeschen",
    "papierkorb",
    "papierkorb_wiederherstellen",
    "papierkorb_endgueltig_loeschen",
    "berechtigungen",
    "berechtigung_speichern",
    "berechtigung_entfernen",
    "protokoll",
]


@pytest.mark.parametrize("befehl", VERWALTUNG)
@pytest.mark.parametrize("profil", ["erfassen", "finanz", "beide", "ohne"])
async def test_p27_nur_admin_und_vor_der_eingabepruefung(umgebung, befehl, profil):
    vorher = await umgebung.dump()
    await umgebung.erwarte("unauthorized", befehl, profil)
    await umgebung.erwarte("unauthorized", befehl, profil, unsinn=1)
    assert await umgebung.dump() == vorher


async def test_p27_regel_erzeugt_bis_nur_null_oder_server(umgebung):
    regel_id = umgebung.ids["regel_a"]
    await umgebung.ok(
        "regel_speichern", eintrag_id=regel_id, werte={"erzeugt_bis": None}
    )
    # Speichern bucht sofort (K55): erzeugt_bis ist der letzte gebuchte Termin.
    assert (await umgebung.lesen("regel", regel_id))["erzeugt_bis"] == "2025-03-28"
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(
        "regel_speichern", eintrag_id=regel_id, werte={"erzeugt_bis": "2025-03-31"}
    )
    assert fehler["code"] in ("ungueltige_daten", "invalid_format")
    assert await umgebung.dump() == vorher


async def test_p27_admin_sperrt_sich_nicht_aus(umgebung):
    vorher = await umgebung.dump()
    admin = umgebung.benutzer["admin"].id
    for befehl, daten in (
        ("berechtigung_speichern", {"erfassen": False, "finanzdetails": False}),
        ("berechtigung_entfernen", {}),
    ):
        fehler = await umgebung.fehler(befehl, benutzer_id=admin, **daten)
        assert fehler["code"] in ("ungueltige_daten", "invalid_format"), fehler
    assert await umgebung.dump() == vorher


@pytest.mark.parametrize(
    ("befehl", "daten"),
    [
        ("berechtigung_speichern", {"erfassen": True, "finanzdetails": True}),
        ("berechtigung_speichern", {"erfassen": False, "finanzdetails": False}),
        ("berechtigung_entfernen", {}),
    ],
)
async def test_p27_eintraege_fuer_andere_admins_abgelehnt(umgebung, befehl, daten):
    zweiter = await benutzer_anlegen(umgebung.hass, "Test zweiter Admin", admin=True)
    vorher = await umgebung.dump()
    fehler = await umgebung.fehler(befehl, benutzer_id=zweiter.id, **daten)
    assert fehler["code"] == "ungueltige_daten", fehler
    assert fehler["message"]
    assert await umgebung.dump() == vorher


async def test_p27_papierkorb_eintraege_mit_pflichtangaben(umgebung):
    kennung_ = await umgebung.papierkorb_posten()
    liste = await umgebung.ok("papierkorb")
    eintraege = liste["eintraege"] if isinstance(liste, dict) else liste
    zeile = [z for z in eintraege if z["id"] == kennung_][0]
    assert zeile["tabelle"] == "kostenposten"
    assert zeile["geloescht_am"]
    assert "Testwagen Alpha" in json.dumps(zeile)


async def test_p27_leere_vorher_nachher_sind_null(umgebung):
    liste = await umgebung.ok("protokoll")
    eintraege = liste["eintraege"] if isinstance(liste, dict) else liste
    for zeile in eintraege:
        for feld in ("vorher", "nachher"):
            assert zeile.get(feld) not in ("", {}, "{}", "null")


async def test_p27_besitz_gruende_ohne_sqlite_text(umgebung):
    fehler = await umgebung.fehler(
        "besitz_speichern",
        werte={"fahrzeug_id": umgebung.ids["a"], "beginn": "2020-01-01"},
    )
    assert fehler["code"] == "ungueltige_daten"
    assert "sqlite" not in fehler["message"].lower()
    assert "constraint" not in fehler["message"].lower()
