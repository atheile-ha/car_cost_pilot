"""Hilfen für die Tests der Befehle, Aktionen und HTTP-Ansichten (AP5).

Alle Werte sind erfunden. Sollwerte stammen aus AP05.md (Befehle, Fehlercodes),
AP03.md (Vorgänge, Feldfilter) und dem Datenmodell.

Kennungen eines Datensatzes heißen in den Befehlen `eintrag_id`: der Schlüssel `id`
ist im WebSocket-Protokoll von Home Assistant die laufende Nummer der Nachricht.
"""

from __future__ import annotations

import asyncio
import uuid

import pytest
from homeassistant.auth.const import GROUP_ID_ADMIN, GROUP_ID_USER
from pytest_homeassistant.common import CLIENT_ID

from custom_components.car_cost_pilot.kern.daten import papierkorb, zugriff
from custom_components.car_cost_pilot.kern.daten.verbindung import Datenbank

from .hilfen_bild import jpeg_base64
from .hilfen_ha import DOMAIN, einrichten, im_thread, kontext

PRAEFIX = f"{DOMAIN}/"
ZEITLIMIT = 15
FEHLENDE_ID = "00000000-0000-4000-8000-000000000000"

TEXTE = {
    "unauthorized": "Keine Berechtigung.",
    "not_found": "Nicht gefunden.",
    "sicherung_laeuft": (
        "Eine Sicherung läuft. Bitte in einigen Minuten erneut versuchen."
    ),
    "nicht_bereit": "Car Cost Pilot ist nicht geladen.",
    "unknown_error": "Interner Fehler. Details im Protokoll von Home Assistant.",
}

# Profile: (verwalten, erfassen, finanzdetails)
PROFILE = {
    "admin": (True, True, True),
    "erfassen": (False, True, False),
    "finanz": (False, False, True),
    "beide": (False, True, True),
    "ohne": (False, False, False),
}
# Reihenfolge, in der Schreibfälle nacheinander laufen können
NAMEN = ("ohne", "finanz", "erfassen", "beide", "admin")

# Befehl -> Vorgang (AP05 Teil B)
BEFEHLE = {
    "ladungen": "belege_lesen",
    "ladung_loeschen": "belege_schreiben",
    "adblue_speichern": "kostenposten_schreiben",
    "rechte": "rechte_eigene",
    "fahrzeuge": "fahrzeuge_lesen",
    "fahrzeug_speichern": "stammdaten_schreiben",
    "fahrzeug_loeschen": "stammdaten_schreiben",
    "besitz_speichern": "stammdaten_schreiben",
    "besitz_loeschen": "stammdaten_schreiben",
    "restwerte": "finanzstammdaten_lesen",
    "restwert_speichern": "stammdaten_schreiben",
    "restwert_loeschen": "stammdaten_schreiben",
    "regeln": "finanzstammdaten_lesen",
    "regel_speichern": "stammdaten_schreiben",
    "regel_loeschen": "stammdaten_schreiben",
    "eigene_einstellungen": "eigene_einstellungen",
    "eigene_einstellung_speichern": "eigene_einstellungen",
    "kostenposten_vorschlaege": "kostenposten_lesen",
    "fahrzeugbilder_klein": "fahrzeuge_lesen",
    "fahrzeugbild": "fahrzeuge_lesen",
    "fahrzeugbild_speichern": "stammdaten_schreiben",
    "fahrzeugbild_loeschen": "stammdaten_schreiben",
    "auswahllisten": "auswahllisten_lesen",
    "auswahlliste_speichern": "stammdaten_schreiben",
    "auswahlwert_umbenennen": "stammdaten_schreiben",
    "verlauf": "kosten_lesen",
    "tankungen": "belege_lesen",
    "tankung_speichern": "belege_schreiben",
    "tankung_loeschen": "belege_schreiben",
    "ladung_speichern": "belege_schreiben",
    "kostenposten": "kostenposten_lesen",
    "kostenposten_speichern": "kostenposten_schreiben",
    "kostenposten_loeschen": "kostenposten_schreiben",
    "posten_bestaetigen": "offene_posten_bestaetigen",
    "kennzahlen": "kennzahlen_lesen",
    "tankungsliste": "belege_lesen",
    "vergleich": "kennzahlen_lesen",
    "kalenderjahre": "kennzahlen_lesen",
    "einstellungen": "einstellungen_verwalten",
    "einstellungen_speichern": "einstellungen_verwalten",
    "berechtigungen": "berechtigungen_verwalten",
    "berechtigung_speichern": "berechtigungen_verwalten",
    "berechtigung_entfernen": "berechtigungen_verwalten",
    "protokoll": "protokoll_lesen",
    "papierkorb": "papierkorb_verwalten",
    "papierkorb_wiederherstellen": "papierkorb_verwalten",
    "papierkorb_endgueltig_loeschen": "papierkorb_verwalten",
    "export_vorbereiten": "export_import",
    "import_ausfuehren": "export_import",
}


SCHLUESSEL_KATEGORIEN = (
    "versicherung",
    "behoerde",
    "wartung",
    "pflege",
    "leasing_miete",
    "dienstwagen",
    "sonstiges",
    "einnahme",
    "einnahme_energie",
)
KATEGORIEN_VOLL = [
    {"schluessel": s, "name": None, "aktiv": True} for s in SCHLUESSEL_KATEGORIEN
]


def darf(profil: str, befehl: str) -> bool:
    """Erlaubnis laut Vorgangstabelle in AP03."""
    verwalten, erfassen, finanz = PROFILE[profil]
    return {
        "rechte_eigene": True,
        "fahrzeuge_lesen": erfassen or finanz,
        "auswahllisten_lesen": erfassen or finanz,
        "eigene_einstellungen": erfassen or finanz,
        "kennzahlen_lesen": erfassen or finanz,
        "belege_lesen": erfassen or finanz,
        "belege_schreiben": erfassen,
        "kostenposten_lesen": erfassen or finanz,
        "kostenposten_schreiben": erfassen,
        "offene_posten_bestaetigen": erfassen and finanz,
        "finanzstammdaten_lesen": finanz,
        "kosten_lesen": finanz,
    }.get(BEFEHLE[befehl], verwalten)


# ------------------------------------------------------------------ Testdaten
FAHRZEUG = {
    "name": "Testwagen Gamma",
    "hersteller": "Beispielwerke",
    "modell": "Kompakt 1.2",
    "antrieb": "verbrenner",
    "kraftstoffart": "benzin",
}
BESITZ = {
    "art": "kauf",
    "bezugsweg": "freier_markt",
    "beginn": "2025-01-10",
    "km_beginn": 10000,
    "kaufpreis_cent": 1_500_000,
}


def tankung(fahrzeug_id: str, tag: str, km: int, **abweichungen) -> dict:
    return {
        "fahrzeug_id": fahrzeug_id,
        "zeitpunkt": f"{tag}T12:00:00+01:00",
        "km": km,
        "menge_ml": 40_000,
        "betrag_cent": 7_000,
    } | abweichungen


ELEKTRO = FAHRZEUG | {
    "antrieb": "elektro",
    "kraftstoffart": "strom",
    "akku_netto_wh": 58_000,
}


def ladung(fahrzeug_id: str, tag: str, km: int, **abweichungen) -> dict:
    """Manueller Ladevorgang: 30,125 kWh für 12,34 EUR."""
    return {
        "fahrzeug_id": fahrzeug_id,
        "start": f"{tag}T18:00:00+01:00",
        "km": km,
        "wh_gemessen": 30_125,
        "betrag_cent": 1_234,
    } | abweichungen


def posten(fahrzeug_id: str, datum: str, **abweichungen) -> dict:
    return {
        "fahrzeug_id": fahrzeug_id,
        "datum": datum,
        "kategorie": "wartung",
        "bezeichnung": "Werkstattbesuch Beispiel",
        "betrag_cent": 25_000,
    } | abweichungen


def regel(fahrzeug_id: str, **abweichungen) -> dict:
    """Abgelaufene Regel: die tägliche Aufgabe bucht dazu nichts mehr."""
    return {
        "fahrzeug_id": fahrzeug_id,
        "kategorie": "versicherung",
        "bezeichnung": "Haftpflicht Beispiel",
        "betraege": [{"ab": "2025-01-01", "betrag_cent": 40_000}],
        "intervall_monate": 1,
        "faelligkeitstag": 28,
        "start": "2025-01-01",
        "ende": "2025-03-31",
        "modus": "bestaetigung",
        "erzeugt_bis": "2025-03-31",
    } | abweichungen


def restwert(fahrzeug_id: str, datum: str = "2025-06-01", **abweichungen) -> dict:
    return {
        "fahrzeug_id": fahrzeug_id,
        "datum": datum,
        "wert_cent": 1_200_000,
        "quelle_art": "schaetzung",
    } | abweichungen


def anlegen(
    v, tabelle: str, werte: dict, benutzer: str | None, quelle="manuell"
) -> str:
    return zugriff.anlegen(v, tabelle, werte, kontext(benutzer=benutzer, quelle=quelle))


def grunddaten(v, benutzer: dict[str, str]) -> dict[str, str]:
    """Zwei Fahrzeuge mit Belegen, je Profil eigene Einträge, offene Regelposten."""
    admin = benutzer["admin"]
    ids: dict[str, str] = {}

    def neu(name: str, tabelle: str, werte: dict, wer=admin, quelle="manuell") -> str:
        ids[name] = anlegen(v, tabelle, werte, wer, quelle)
        return ids[name]

    a = neu("a", "fahrzeug", FAHRZEUG | {"name": "Testwagen Alpha"})
    b = neu("b", "fahrzeug", FAHRZEUG | {"name": "Testwagen Beta"})
    neu("besitz_a", "besitz", BESITZ | {"fahrzeug_id": a})
    neu(
        "besitz_b",
        "besitz",
        BESITZ | {"fahrzeug_id": b, "km_beginn": 20000, "ende": "2025-06-30"},
    )
    neu("restwert_a", "restwert", restwert(a))
    neu("tankung_a1", "tankung", tankung(a, "2025-02-10", 10500))
    neu("tankung_a2", "tankung", tankung(a, "2025-03-10", 11100, betrag_cent=7_500))
    neu("tankung_a3", "tankung", tankung(a, "2025-04-10", 11700, menge_ml=41_000))
    # Rückläufiger Kilometerstand (Plausibilitätshinweis) bei Fahrzeug B
    neu("tankung_b1", "tankung", tankung(b, "2025-02-01", 21000))
    neu("tankung_b2", "tankung", tankung(b, "2025-03-01", 20500))
    neu(
        "posten_positionen",
        "kostenposten",
        posten(
            a,
            "2025-02-15",
            positionen=[
                {"bezeichnung": "Material", "betrag_cent": 10_000},
                {"bezeichnung": "Arbeit", "betrag_cent": 15_000},
            ],
        ),
    )
    neu("regel_a", "regel", regel(a))
    for name, faellig in (("admin", "2025-01-28"), ("beide", "2025-02-28")):
        neu(
            f"offen_{name}",
            "kostenposten",
            posten(
                a,
                faellig,
                kategorie="versicherung",
                betrag_cent=40_000,
                status="offen",
                regel_id=ids["regel_a"],
                regel_faellig_am=faellig,
            ),
            wer=None,
            quelle="regel",
        )
    for nummer, (name, wer) in enumerate(benutzer.items()):
        tag = f"2025-05-{nummer + 1:02d}"
        neu(f"tankung_{name}", "tankung", tankung(b, tag, 22000 + nummer), wer=wer)
        neu(f"posten_{name}", "kostenposten", posten(a, tag), wer=wer)
    return ids


# ------------------------------------------------------------------- Benutzer
async def benutzer_anlegen(hass, name: str, admin: bool = False):
    gruppe = GROUP_ID_ADMIN if admin else GROUP_ID_USER
    return await hass.auth.async_create_user(name, group_ids=[gruppe])


async def token_fuer(hass, benutzer) -> str:
    refresh = await hass.auth.async_create_refresh_token(benutzer, CLIENT_ID)
    return hass.auth.async_create_access_token(refresh)


def dump(v) -> dict[str, list]:
    """Alle Tabellen der Datenbank, um Unverändertheit zu prüfen."""
    namen = [
        zeile[0]
        for zeile in v.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]
    return {
        name: v.execute(f"SELECT * FROM {name} ORDER BY 1").fetchall() for name in namen
    }


class Umgebung:
    """Eingerichtete Integration mit Benutzern je Profil und Grunddaten."""

    def __init__(self, hass, ws_fabrik) -> None:
        self.hass = hass
        self._ws_fabrik = ws_fabrik
        self._clients: dict[str, object] = {}
        self.eintrag = None
        self.benutzer: dict[str, object] = {}
        self.token: dict[str, str] = {}
        self.ids: dict[str, str] = {}

    async def aufbauen(self, daten: bool = True) -> Umgebung:
        hass = self.hass
        await hass.config.async_set_time_zone("Europe/Berlin")
        hass.config.language = "de"
        for name in PROFILE:
            self.benutzer[name] = await benutzer_anlegen(
                hass, f"Test {name}", admin=name == "admin"
            )
            self.token[name] = await token_fuer(hass, self.benutzer[name])
        self.eintrag = await einrichten(hass)
        admin = self.benutzer["admin"].id
        for name, (verwalten, erfassen, finanz) in PROFILE.items():
            if not verwalten and (erfassen or finanz):
                await self.db(
                    zugriff.berechtigung_setzen,
                    self.benutzer[name].id,
                    erfassen,
                    finanz,
                    kontext(benutzer=admin),
                )
        if daten:
            kennungen = {name: user.id for name, user in self.benutzer.items()}
            self.ids = await self.db(grunddaten, kennungen)
        return self

    async def schliessen(self) -> None:
        """Verbindungen beenden, damit bei verstellter Uhr kein Zeitgeber bleibt."""
        for client in self._clients.values():
            await client.close()
        await self.hass.async_block_till_done()

    async def db(self, funktion, *args, **kwargs):
        return await im_thread(self.eintrag, funktion, *args, **kwargs)

    async def lesen(self, tabelle: str, eintrag_id: str) -> dict:
        return await self.db(zugriff.lesen, tabelle, eintrag_id, True)

    async def dump(self) -> dict:
        return await self.db(dump)

    async def client(self, profil: str):
        if profil not in self._clients:
            self._clients[profil] = await self._ws_fabrik(self.hass, self.token[profil])
        return self._clients[profil]

    async def ws(self, profil: str, befehl: str, /, **daten) -> dict:
        client = await self.client(profil)
        await client.send_json_auto_id({"type": PRAEFIX + befehl, **daten})
        return await asyncio.wait_for(client.receive_json(), ZEITLIMIT)

    async def ok(self, befehl: str, /, profil: str = "admin", **daten):
        antwort = await self.ws(profil, befehl, **daten)
        assert antwort["success"], (befehl, profil, antwort.get("error"))
        return antwort["result"]

    async def fehler(self, befehl: str, /, profil: str = "admin", **daten) -> dict:
        antwort = await self.ws(profil, befehl, **daten)
        assert not antwort["success"], (befehl, profil, antwort.get("result"))
        return antwort["error"]

    async def erwarte(self, code: str, befehl: str, /, profil="admin", **daten):
        fehler = await self.fehler(befehl, profil, **daten)
        assert fehler["code"] == code, (befehl, profil, fehler)
        if code in TEXTE:
            assert fehler["message"] == TEXTE[code]
        return fehler

    async def papierkorb_posten(self) -> str:
        """Ein Kostenposten im Papierkorb."""

        def schritt(v):
            kennung = anlegen(
                v, "kostenposten", posten(self.ids["a"], "2025-04-01"), None
            )
            papierkorb.loeschen(v, "kostenposten", kennung, kontext())
            return kennung

        return await self.db(schritt)

    async def leeres_fahrzeug(self) -> str:
        return await self.db(anlegen, "fahrzeug", dict(FAHRZEUG), None)

    async def eingabe(self, befehl: str, profil: str) -> dict:
        """Gültige Eingabe eines Befehls für das Profil."""
        ids = self.ids
        a = ids.get("a", FEHLENDE_ID)
        if befehl in ("restwerte", "tankungen", "kostenposten", "ladungen"):
            return {"fahrzeug_id": a}
        if befehl == "ladung_loeschen":
            # Eigene Ladung des Profils; wer nicht erfassen darf, bekommt eine fremde.
            elektrisch = await self.ok("fahrzeug_speichern", werte=dict(ELEKTRO))
            angelegt = await self.ok(
                "ladung_speichern",
                profil if profil in ("admin", "erfassen", "beide") else "admin",
                werte=ladung(elektrisch["id"], "2025-07-01", 12500),
            )
            return {"eintrag_id": angelegt["id"]}
        if befehl == "adblue_speichern":
            diesel = await self.ok(
                "fahrzeug_speichern",
                werte=FAHRZEUG | {"name": "Diesel Drei", "kraftstoffart": "diesel"},
            )
            return {
                "fahrzeug_id": diesel["id"],
                "zeitpunkt": "2025-07-01T12:00:00+02:00",
                "km": 12500,
                "menge_ml": 10_000,
                "betrag_cent": 1_500,
            }
        if befehl in ("kennzahlen", "tankungsliste", "kalenderjahre"):
            return {"fahrzeug_id": a}
        if befehl == "fahrzeug_speichern":
            return {"werte": dict(FAHRZEUG)}
        if befehl == "fahrzeug_loeschen":
            return {"eintrag_id": await self.leeres_fahrzeug()}
        if befehl == "besitz_speichern":
            return {"werte": BESITZ | {"fahrzeug_id": await self.leeres_fahrzeug()}}
        if befehl == "besitz_loeschen":
            return {"eintrag_id": ids["besitz_b"]}
        if befehl == "restwert_speichern":
            return {"werte": restwert(a, "2025-09-01")}
        if befehl == "restwert_loeschen":
            return {"eintrag_id": ids["restwert_a"]}
        if befehl == "regel_speichern":
            # Seit AP7c nimmt der Server nur „null“ für erzeugt_bis an (P27).
            return {"werte": regel(a, erzeugt_bis=None)}
        if befehl == "regel_loeschen":
            return {"eintrag_id": ids["regel_a"]}
        if befehl == "auswahlliste_speichern":
            return {"liste": "tags", "werte": ["urlaub", "arbeit"]}
        if befehl == "auswahlwert_umbenennen":
            return {"liste": "tags", "alt": "Urlaub", "neu": "Dienstreise"}
        if befehl == "verlauf":
            return {"fahrzeug_id": a}
        if befehl == "eigene_einstellung_speichern":
            return {"schluessel": "darstellung", "wert": "dunkel"}
        if befehl == "kostenposten_vorschlaege":
            return {"feld": "material", "fahrzeug_id": a}
        if befehl in ("fahrzeugbild", "fahrzeugbild_loeschen"):
            # Lesen und Löschen setzen ein vorhandenes Foto voraus (sonst not_found).
            await self.ok(
                "fahrzeugbild_speichern",
                "admin",
                fahrzeug_id=a,
                klein=jpeg_base64(64, 48),
                gross=jpeg_base64(640, 480),
            )
            return {"fahrzeug_id": a}
        if befehl == "fahrzeugbild_speichern":
            return {
                "fahrzeug_id": a,
                "klein": jpeg_base64(64, 48),
                "gross": jpeg_base64(640, 480),
            }
        if befehl == "tankung_speichern":
            werte = tankung(a, "2025-07-01", 12500)
            return {"werte": werte}
        if befehl == "tankung_loeschen":
            return {"eintrag_id": ids[f"tankung_{profil}"]}
        if befehl == "ladung_speichern":
            elektrisch = await self.ok("fahrzeug_speichern", werte=dict(ELEKTRO))
            return {"werte": ladung(elektrisch["id"], "2025-07-01", 12500)}
        if befehl == "kostenposten_speichern":
            return {"werte": posten(a, "2025-07-02")}
        if befehl == "kostenposten_loeschen":
            return {"eintrag_id": ids[f"posten_{profil}"]}
        if befehl == "posten_bestaetigen":
            name = "admin" if profil == "admin" else "beide"
            return {"eintrag_id": ids[f"offen_{name}"]}
        if befehl == "einstellungen_speichern":
            return {"papierkorb_tage": 40}
        if befehl == "berechtigung_speichern":
            return {
                "benutzer_id": self.benutzer["ohne"].id,
                "erfassen": False,
                "finanzdetails": False,
            }
        if befehl == "berechtigung_entfernen":
            return {"benutzer_id": self.benutzer["erfassen"].id}
        if befehl == "papierkorb_wiederherstellen":
            return {
                "tabelle": "kostenposten",
                "eintrag_id": await self.papierkorb_posten(),
            }
        if befehl == "papierkorb_endgueltig_loeschen":
            return {
                "tabelle": "kostenposten",
                "eintrag_id": await self.papierkorb_posten(),
                "bestaetigt": True,
            }
        if befehl == "import_ausfuehren":
            return {"import_id": uuid.uuid4().hex}
        return {}


@pytest.fixture(name="umgebung")
async def umgebung_fixture(hass, hass_ws_client):
    """Eingerichtete Integration mit Benutzern je Profil und Grunddaten."""
    umgebung = await Umgebung(hass, hass_ws_client).aufbauen()
    yield umgebung
    await umgebung.schliessen()


class Zaehler:
    """Zählt die Aufträge an den Datenbank-Thread."""

    def __init__(self, monkeypatch) -> None:
        self.anzahl = 0
        original = Datenbank.ausfuehren

        def ausfuehren(datenbank, *args, **kwargs):
            self.anzahl += 1
            return original(datenbank, *args, **kwargs)

        monkeypatch.setattr(Datenbank, "ausfuehren", ausfuehren)


def alle_schluessel(wert) -> set[str]:
    """Alle Schlüssel in beliebiger Tiefe."""
    if isinstance(wert, dict):
        return set(wert).union(*(alle_schluessel(w) for w in wert.values()))
    if isinstance(wert, list):
        return set().union(*(alle_schluessel(w) for w in wert))
    return set()
