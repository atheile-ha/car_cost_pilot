"""AP5 Teil A: Sicherungspause (Pflicht 5, H2, H10)."""

from __future__ import annotations

import asyncio
import contextlib
import threading
from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.core import Context
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.car_cost_pilot import backup, diagnostics

from .hilfen_ap05 import fehlertext
from .hilfen_ha import DOMAIN, als_json, offene_hinweise
from .hilfen_ws import (
    BEFEHLE,
    TEXTE,
    Zaehler,
    umgebung_fixture,  # noqa: F401  (Fixture `umgebung`)
)

PROFILE = ("admin", "ohne")
# Echte Sekunden, nach denen eine Pause spätestens endet.
NOTBREMSE = 10


@pytest.fixture
async def pause(umgebung):
    """Beginnt die Sicherungspause und beendet sie sicher.

    Gibt ein Auftrag während der Pause an den Datenbank-Thread, wartet er bis zu
    deren Ende. Die Notbremse beendet die Pause dann nach einigen Sekunden, damit
    der Test fehlschlägt statt zu hängen.
    """
    schleife = asyncio.get_running_loop()
    bremsen: list[threading.Timer] = []

    def ziehen() -> None:  # pragma: no cover - Notbremse, nur bei fehlerhafter Pause
        asyncio.run_coroutine_threadsafe(
            backup.async_post_backup(umgebung.hass), schleife
        )

    async def beginnen() -> None:
        await backup.async_pre_backup(umgebung.hass)
        bremse = threading.Timer(NOTBREMSE, ziehen)
        bremse.start()
        bremsen.append(bremse)

    yield beginnen
    for bremse in bremsen:
        bremse.cancel()
        bremse.join()
    if bremsen:
        with contextlib.suppress(Exception):
            await backup.async_post_backup(umgebung.hass)


@pytest.mark.parametrize("befehl", list(BEFEHLE))
async def test_befehle_antworten_sofort(umgebung, pause, monkeypatch, befehl):
    eingabe = await umgebung.eingabe(befehl, "admin")
    for profil in PROFILE:
        await umgebung.client(profil)
    await pause()
    zaehler = Zaehler(monkeypatch)
    for profil in PROFILE:
        if befehl == "rechte" and profil == "admin":
            assert (await umgebung.ok("rechte"))["admin"] is True
        else:
            await umgebung.erwarte("sicherung_laeuft", befehl, profil, **eingabe)
    assert zaehler.anzahl == 0


async def test_nach_der_sicherung_wieder_bedienbar(umgebung, pause):
    await umgebung.client("admin")
    await pause()
    await umgebung.erwarte("sicherung_laeuft", "fahrzeuge")
    await backup.async_post_backup(umgebung.hass)
    await umgebung.ok("fahrzeuge")


@pytest.mark.parametrize(
    "aktion", ["import_ausfuehren", "migration_zuruecksetzen", "migration_freigeben"]
)
async def test_aktionen_antworten_sofort(umgebung, pause, monkeypatch, aktion):
    daten = {"import_id": "unbekannt"} if aktion == "import_ausfuehren" else {}
    await pause()
    zaehler = Zaehler(monkeypatch)
    with pytest.raises(Exception) as fehler:
        await umgebung.hass.services.async_call(
            DOMAIN,
            aktion,
            daten,
            blocking=True,
            context=Context(user_id=umgebung.benutzer["admin"].id),
        )
    assert fehlertext(fehler.value) == TEXTE["sicherung_laeuft"]
    assert zaehler.anzahl == 0


async def test_import_ansicht_antwortet_sofort(
    umgebung, pause, hass_client, monkeypatch
):
    client = await hass_client(umgebung.token["admin"])
    await pause()
    zaehler = Zaehler(monkeypatch)
    antwort = await client.post("/api/car_cost_pilot/import", data=b"{}")
    text = await antwort.text()
    assert antwort.status >= 400
    assert "sicherung_laeuft" in text or TEXTE["sicherung_laeuft"] in text
    assert zaehler.anzahl == 0


async def test_diagnose_ohne_datenbankzugriff(umgebung, pause, monkeypatch):
    vorher = als_json(
        await diagnostics.async_get_config_entry_diagnostics(
            umgebung.hass, umgebung.eintrag
        )
    )
    await pause()
    zaehler = Zaehler(monkeypatch)
    ergebnis = als_json(
        await diagnostics.async_get_config_entry_diagnostics(
            umgebung.hass, umgebung.eintrag
        )
    )
    assert zaehler.anzahl == 0
    assert ergebnis["datenbank"] == "sicherung_laeuft"
    for schluessel in (
        "geladen",
        "integration_version",
        "sqlite_version",
        "tagesaufgaben",
        "reparaturhinweise",
    ):
        assert ergebnis[schluessel] == vorher[schluessel]
    assert ergebnis["sicherung"]["beginn"] is not None


# -------------------------------------------------------------- Tägliche Aufgaben
async def _zu(umgebung, freezer, zeitpunkt: datetime) -> None:
    freezer.move_to(zeitpunkt)
    async_fire_time_changed(umgebung.hass, zeitpunkt)
    await umgebung.hass.async_block_till_done(wait_background_tasks=True)


def _stati(umgebung) -> set[str]:
    ergebnisse = umgebung.eintrag.runtime_data.aufgaben.ergebnisse
    return {ergebnis.status for ergebnis in ergebnisse.values()}


# 03:23 Uhr Ortszeit (Europe/Berlin) an einem Sommertag
LAUF = datetime(2030, 4, 15, 1, 23, tzinfo=UTC)


async def test_taegliche_aufgaben_verschoben_und_nach_60_minuten(
    umgebung, pause, freezer, monkeypatch
):
    freezer.move_to(LAUF - timedelta(minutes=10))
    await pause()
    zaehler = Zaehler(monkeypatch)
    await _zu(umgebung, freezer, LAUF)
    assert _stati(umgebung) == {"verschoben"}
    assert zaehler.anzahl == 0
    assert not offene_hinweise(umgebung.hass)

    await backup.async_post_backup(umgebung.hass)
    await _zu(umgebung, freezer, LAUF + timedelta(minutes=59))
    assert zaehler.anzahl == 0
    assert _stati(umgebung) == {"verschoben"}

    await _zu(umgebung, freezer, LAUF + timedelta(minutes=60, seconds=1))
    assert zaehler.anzahl > 0
    assert _stati(umgebung) == {"ok"}


async def test_erneute_pause_verschiebt_wieder(umgebung, pause, freezer, monkeypatch):
    freezer.move_to(LAUF - timedelta(minutes=10))
    await pause()
    await _zu(umgebung, freezer, LAUF)
    await backup.async_post_backup(umgebung.hass)

    await pause()
    zaehler = Zaehler(monkeypatch)
    await _zu(umgebung, freezer, LAUF + timedelta(minutes=60, seconds=1))
    assert zaehler.anzahl == 0
    assert _stati(umgebung) == {"verschoben"}
    await backup.async_post_backup(umgebung.hass)

    await _zu(umgebung, freezer, LAUF + timedelta(minutes=121))
    assert _stati(umgebung) == {"ok"}
