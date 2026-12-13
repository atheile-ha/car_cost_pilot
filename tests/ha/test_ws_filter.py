"""AP5: Feldfilter in allen Antworten und Kennzahlen-Zwischenspeicher (Pflicht 3)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .hilfen_ha import roh
from .hilfen_ws import (
    alle_schluessel,
    anlegen,
    posten,
    regel,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

# AP03 „Feldfilter für Datensätze“ und „Filter für Rechenergebnisse“
FINANZFELDER_BESITZ = {
    "finanzierung",
    "kaufpreis_cent",
    "verkaufspreis_cent",
    "rate_cent",
    "sonderzahlung_cent",
    "versicherung_inklusive",
    "vereinbarte_laufleistung_km",
    "laufleistung_bezug",
    "km_modell",
    "staffel_id",
    "satz_mehr_eur_km",
    "satz_minder_eur_km",
    "bruttolistenpreis_cent",
    "zinssatz",
}
KONFIGURATIONSFELDER = {
    "pflichtfelder",
    "quelle_kraftstoff",
    "quelle_strom",
    "anzeige_bezug",
    "min_strecke_extremwerte_km",
    "mindest_km_verlauf",
}
KOSTENFELDER_JAHR = {
    "kategorien",
    "wertverlust_cent",
    "unterhalt_cent",
    "unterhalt_ohne_wertverlust_cent",
    "energie_cent",
    "gesamt_cent",
    "gesamt_ohne_wertverlust_cent",
    "je_km",
    "je_monat",
}
HINWEISE_FINANZ = {
    "restwert_fehlt",
    "restwert_veraltet",
    "restwert_ignoriert",
    "restwert_doppelt",
    "verkaufspreis_fehlt",
    "einnahme_positiv",
    "fremdwaehrung_abweichung",
    "nachzahlung_nicht_berechnet",
}


async def _lesende_antworten(umgebung, profil: str) -> dict:
    """Alle lesenden Antworten, die das Profil erhalten darf."""
    a, b = umgebung.ids["a"], umgebung.ids["b"]
    antworten = {
        "fahrzeuge": await umgebung.ok("fahrzeuge", profil),
        "vergleich": await umgebung.ok("vergleich", profil),
    }
    for kennung, name in ((a, "a"), (b, "b")):
        for befehl in (
            "kennzahlen",
            "kalenderjahre",
            "tankungen",
            "tankungsliste",
            "kostenposten",
        ):
            antworten[f"{befehl}_{name}"] = await umgebung.ok(
                befehl, profil, fahrzeug_id=kennung
            )
    return antworten


async def test_admin_sieht_alles_als_gegenprobe(umgebung):
    antworten = await _lesende_antworten(umgebung, "admin")
    schluessel = alle_schluessel(antworten)
    assert {"kaufpreis_cent", "kosten", "gesamt_cent", "pflichtfelder"} <= schluessel
    codes = {h["code"] for h in antworten["kennzahlen_b"]["hinweise"]}
    assert codes & HINWEISE_FINANZ, codes
    assert "km_nicht_monoton" in codes


async def test_ohne_finanzdetails_fehlen_die_schluessel(umgebung):
    antworten = await _lesende_antworten(umgebung, "erfassen")
    fahrzeuge = antworten["fahrzeuge"]["eintraege"]
    assert len(fahrzeuge) == 2
    for fahrzeug in fahrzeuge:
        assert not FINANZFELDER_BESITZ & set(fahrzeug["besitz"])
        assert fahrzeug["besitz"]["km_beginn"] is not None
    assert KONFIGURATIONSFELDER <= set(fahrzeuge[0])
    kennzahlen = [
        antworten["kennzahlen_a"],
        antworten["kennzahlen_b"],
        *antworten["vergleich"]["eintraege"],
    ]
    for eintrag in kennzahlen:
        assert "kosten" not in eintrag
        codes = {h["code"] for h in eintrag["hinweise"]}
        assert not codes & HINWEISE_FINANZ
    assert "km_nicht_monoton" in {
        h["code"] for h in antworten["kennzahlen_b"]["hinweise"]
    }
    for name in ("kalenderjahre_a", "kalenderjahre_b"):
        for jahr in antworten[name]["eintraege"]:
            assert not KOSTENFELDER_JAHR & set(jahr)
            assert "km" in jahr
    assert not (FINANZFELDER_BESITZ | {"kosten"}) & alle_schluessel(antworten)


async def test_nur_finanzdetails_ohne_konfigurationsfelder(umgebung):
    antworten = await _lesende_antworten(umgebung, "finanz")
    assert not KONFIGURATIONSFELDER & alle_schluessel(antworten)
    assert antworten["fahrzeuge"]["eintraege"][0]["besitz"]["kaufpreis_cent"]
    assert "kosten" in antworten["kennzahlen_a"]
    assert len(antworten["kostenposten_a"]["eintraege"]) >= 7
    await umgebung.erwarte("unauthorized", "auswahllisten", "finanz")


async def test_beide_rechte_sehen_alles_lesbare(umgebung):
    antworten = await _lesende_antworten(umgebung, "beide")
    schluessel = alle_schluessel(antworten)
    assert {"kaufpreis_cent", "kosten", "pflichtfelder"} <= schluessel


async def test_antworten_des_schreibens_sind_gefiltert(umgebung):
    antwort = await umgebung.ok(
        "kostenposten_speichern",
        "erfassen",
        werte=posten(umgebung.ids["a"], "2025-07-04"),
    )
    assert antwort["betrag_cent"] == 25_000
    assert not FINANZFELDER_BESITZ & set(antwort)


@pytest.mark.parametrize(
    "reihenfolge", [("admin", "erfassen", "admin"), ("erfassen", "admin", "erfassen")]
)
async def test_zwischengespeicherte_kennzahlen_werden_je_anfrage_gefiltert(
    umgebung, reihenfolge
):
    for profil in reihenfolge:
        antwort = await umgebung.ok("kennzahlen", profil, fahrzeug_id=umgebung.ids["a"])
        assert ("kosten" in antwort) is (profil == "admin")


# ------------------------------------------------------------- Zwischenspeicher
async def _gesamt(umgebung) -> int:
    antwort = await umgebung.ok("kennzahlen", fahrzeug_id=umgebung.ids["a"])
    return antwort["kosten"]["gesamt_cent"]


async def _an_der_schicht_vorbei(umgebung) -> None:
    """Ändert die Datei, ohne den Änderungszähler zu erhöhen."""
    await roh(
        umgebung.hass,
        "UPDATE kostenposten SET betrag_cent = betrag_cent + 100000,"
        " positionen = NULL WHERE id = ?",
        (umgebung.ids["posten_positionen"],),
    )


async def test_kennzahlen_bleiben_bis_zur_naechsten_aenderung(umgebung):
    vorher = await _gesamt(umgebung)
    await _an_der_schicht_vorbei(umgebung)
    assert await _gesamt(umgebung) == vorher


SCHREIBEND = (
    "fahrzeug_speichern",
    "fahrzeug_loeschen",
    "besitz_speichern",
    "besitz_loeschen",
    "restwert_speichern",
    "restwert_loeschen",
    "regel_speichern",
    "regel_loeschen",
    "auswahlliste_speichern",
    "tankung_speichern",
    "tankung_loeschen",
    "kostenposten_speichern",
    "kostenposten_loeschen",
    "posten_bestaetigen",
    "einstellungen_speichern",
    "berechtigung_speichern",
    "berechtigung_entfernen",
    "papierkorb_wiederherstellen",
    "papierkorb_endgueltig_loeschen",
)


@pytest.mark.parametrize("befehl", SCHREIBEND)
async def test_jeder_schreibbefehl_verwirft_den_zwischenspeicher(umgebung, befehl):
    eingabe = await umgebung.eingabe(befehl, "admin")
    # Vorbereitete Änderungen sind damit vor dem ersten Abruf abgeschlossen.
    vorher = await _gesamt(umgebung)
    await _an_der_schicht_vorbei(umgebung)
    await umgebung.ok(befehl, **eingabe)
    nachher = await _gesamt(umgebung)
    assert nachher != vorher
    # Restwerte verschieben auch die Fortschreibung des Wertverlusts (R4).
    if not befehl.startswith("restwert_"):
        assert nachher - vorher >= 50_000


async def test_taegliche_buchung_verwirft_den_zwischenspeicher(umgebung, freezer):
    # Vor dem Zeitsprung verbinden: danach ist das Zugriffstoken abgelaufen.
    await umgebung.client("admin")
    morgens = datetime(2030, 4, 15, 0, 30, tzinfo=UTC)  # 02:30 Ortszeit
    freezer.move_to(morgens)
    # Der Sprung überholt den geplanten Lauf: ihn vor dem Anlegen der Regel abwarten.
    async_fire_time_changed(umgebung.hass, morgens)
    await umgebung.hass.async_block_till_done(wait_background_tasks=True)
    await umgebung.db(
        anlegen,
        "regel",
        regel(
            umgebung.ids["b"],
            start="2030-04-15",
            faelligkeitstag=15,
            ende="2030-04-30",
            erzeugt_bis=None,
            betraege=[{"ab": "2030-01-01", "betrag_cent": 100}],
        ),
        None,
    )
    vorher = await _gesamt(umgebung)
    await _an_der_schicht_vorbei(umgebung)
    ziel = datetime(2030, 4, 15, 1, 23, tzinfo=UTC)  # 03:23 Ortszeit
    freezer.move_to(ziel)
    async_fire_time_changed(umgebung.hass, ziel)
    await umgebung.hass.async_block_till_done(wait_background_tasks=True)
    gebucht = await roh(
        umgebung.hass,
        "SELECT COUNT(*) FROM kostenposten WHERE regel_faellig_am = '2030-04-15'",
    )
    assert gebucht == [(1,)]
    assert await _gesamt(umgebung) - vorher == 100_000


async def test_zwischenspeicher_je_tag_in_der_zeitzone(umgebung, freezer):
    """`heute` ist das Datum in der Zeitzone von Home Assistant."""
    # Restwert gleich Kaufpreis: der Wertverlust hängt dann nicht vom Tag ab (R4).
    await roh(
        umgebung.hass,
        "UPDATE restwert SET wert_cent = 1500000 WHERE id = ?",
        (umgebung.ids["restwert_a"],),
    )
    await umgebung.client("admin")
    freezer.move_to(datetime(2030, 4, 14, 21, 30, tzinfo=UTC))  # 23:30 Ortszeit
    abends = await umgebung.ok("kennzahlen", fahrzeug_id=umgebung.ids["a"])
    assert abends["stichtag"] == "2030-04-14"
    await _an_der_schicht_vorbei(umgebung)
    freezer.move_to(datetime(2030, 4, 14, 22, 30, tzinfo=UTC))  # 00:30 Ortszeit
    assert dt_util.now().date() == date(2030, 4, 15)
    nachts = await umgebung.ok("kennzahlen", fahrzeug_id=umgebung.ids["a"])
    assert nachts["stichtag"] == "2030-04-15"
    assert nachts["kosten"]["gesamt_cent"] - abends["kosten"]["gesamt_cent"] == 100_000
    freezer.tick(timedelta(seconds=1))
