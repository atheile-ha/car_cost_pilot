"""Lesen, Speichern und Löschen von Datensätzen und Auswahllisten."""

from __future__ import annotations

from datetime import date, datetime

from ..kern.daten import (
    berechtigung,
    bild,
    papierkorb,
    pruefungen,
    regelbuchung,
    zugriff,
)
from ..kern.daten.fehler import NICHT_VORHANDEN, NichtGefunden
from . import schema
from .grundlagen import Anfrage, Befehl

STANDARD_LAND = "DE"
STANDARD_WAEHRUNG = "EUR"
_EINNAHMEN = ("einnahme", "einnahme_energie")
_LADUNG_PFLICHT = ("fahrzeug_id", "start", "km", "wh_gemessen", "betrag_cent")


def vorhanden(a: Anfrage, tabelle: str, eintrag_id: str) -> dict:
    """Datensatz außerhalb des Papierkorbs, auch nicht über sein Fahrzeug darin."""
    datensatz = zugriff.lesen(a.v, tabelle, eintrag_id)
    if "fahrzeug_id" in datensatz:
        try:
            zugriff.lesen(a.v, "fahrzeug", datensatz["fahrzeug_id"])
        except NichtGefunden:
            raise NichtGefunden(NICHT_VORHANDEN) from None
    return datensatz


def gefiltert(a: Anfrage, tabelle: str, datensatz: dict) -> dict | None:
    return berechtigung.datensatz_filtern(a.benutzer, a.rechte, tabelle, datensatz)


def liste(a: Anfrage, tabelle: str, datensaetze: list[dict]) -> dict:
    return {
        "eintraege": berechtigung.liste_filtern(
            a.benutzer, a.rechte, tabelle, datensaetze
        )
    }


def pruefen_aenderung(
    a: Anfrage, tabelle: str, art: str, vorher: dict | None, werte: dict
) -> None:
    berechtigung.aenderung_pruefen(a.benutzer, a.rechte, tabelle, art, vorher, werte)


def _speichern(tabelle: str) -> Befehl:
    def ausfuehren(a: Anfrage, daten: dict) -> dict | None:
        werte = dict(daten["werte"])
        eintrag_id = daten.get("eintrag_id")
        vorher = None
        if eintrag_id is None:
            pruefen_aenderung(a, tabelle, "anlegen", None, werte)
            eintrag_id = zugriff.anlegen(a.v, tabelle, werte, a.kontext)
        else:
            vorher = vorhanden(a, tabelle, eintrag_id)
            # Jedes Speichern eines offenen Postens bestätigt ihn.
            if tabelle == "kostenposten" and vorher["status"] == "offen":
                werte["status"] = "gebucht"
            pruefen_aenderung(a, tabelle, "aendern", vorher, werte)
            zugriff.aendern(a.v, tabelle, eintrag_id, werte, a.kontext)
        datensatz = zugriff.lesen(a.v, tabelle, eintrag_id)
        # Geprüft wird der Stand nach der Änderung; ein Fehler verwirft alles.
        if tabelle == "fahrzeug":
            _sorte_pruefen(a, datensatz, werte)
        elif tabelle in ("kostenposten", "regel"):
            _unterart_pruefen(a, datensatz, vorher)
        if tabelle == "regel":
            return _regel_gespeichert(a, datensatz, werte)
        return gefiltert(a, tabelle, datensatz)

    vorgang = {
        "tankung": "belege_schreiben",
        "kostenposten": "kostenposten_schreiben",
    }.get(tabelle, "stammdaten_schreiben")
    return Befehl(vorgang, schema.speichern(tabelle), ausfuehren)


def _unterart_pruefen(a: Anfrage, datensatz: dict, vorher: dict | None) -> None:
    """Die Unterart muss zur Kategorie passen; ein unverändertes Paar bleibt gültig."""
    paar = (datensatz["kategorie"], datensatz["unterart"])
    if not paar[1] or (vorher and paar == (vorher["kategorie"], vorher["unterart"])):
        return
    if paar[1] not in _wirksam(a)["unterarten"].get(paar[0], ()):
        raise pruefungen.UngueltigeDaten(
            "Ungültiger Wert in Spalte unterart.", "unterart", "unterart_passt_nicht"
        )


def _sorte_pruefen(a: Anfrage, fahrzeug: dict, werte: dict) -> None:
    """Die Standardsorte muss zur Kraftstoffart passen."""
    sorte = fahrzeug["kraftstoffsorte_standard"]
    if not sorte or not {"kraftstoffart", "kraftstoffsorte_standard"} & werte.keys():
        return
    sorten = _wirksam(a)["kraftstoffsorten"]
    if sorte not in sorten.get(fahrzeug["kraftstoffart"], ()):
        raise pruefungen.UngueltigeDaten(
            "Ungültiger Wert in Spalte kraftstoffsorte_standard.",
            "kraftstoffsorte_standard",
            "sorte_passt_nicht",
        )


def _regel_gespeichert(a: Anfrage, regel: dict, werte: dict) -> dict:
    """Einnahmen sind negativ; fällige Posten werden sofort gebucht."""
    if (
        {"kategorie", "betraege"} & werte.keys()
        and regel["kategorie"] in _EINNAHMEN
        and any(stufe["betrag_cent"] > 0 for stufe in regel["betraege"])
    ):
        raise pruefungen.UngueltigeDaten(
            "Ungültiger Wert in Spalte betraege.", "betraege", "einnahme_positiv"
        )
    kontext = zugriff.Kontext(None, a.kontext.zeitpunkt, "regel")
    gebucht = regelbuchung.regel_buchen(a.v, regel["id"], a.heute, kontext)
    ergebnis = gefiltert(a, "regel", zugriff.lesen(a.v, "regel", regel["id"]))
    return ergebnis | {"gebucht": gebucht}


def _loeschen(tabelle: str, vorgang: str) -> Befehl:
    def ausfuehren(a: Anfrage, daten: dict) -> dict:
        vorher = vorhanden(a, tabelle, daten["eintrag_id"])
        pruefen_aenderung(a, tabelle, "loeschen", vorher, {})
        papierkorb.loeschen(a.v, tabelle, daten["eintrag_id"], a.kontext)
        return {}

    return Befehl(vorgang, schema.EINTRAG, ausfuehren)


def _beendet(besitz: dict | None, heute: date) -> bool:
    """Das Ende ist eingetreten und nicht nur geplant."""
    return (
        besitz is not None
        and besitz["ende"] is not None
        and not besitz["ende_geplant"]
        and date.fromisoformat(besitz["ende"]) <= heute
    )


def _fahrzeuge(a: Anfrage, daten: dict) -> dict:
    # Sortiert nach Beginn: je Fahrzeug bleibt der späteste Besitz stehen.
    besitze = {b["fahrzeug_id"]: b for b in zugriff.auflisten(a.v, "besitz")}
    eintraege = []
    for fahrzeug in zugriff.auflisten(a.v, "fahrzeug"):
        besitz = besitze.get(fahrzeug["id"])
        if not daten["mit_beendeten"] and _beendet(besitz, a.heute):
            continue
        eintrag = gefiltert(a, "fahrzeug", fahrzeug)
        eintrag["besitz"] = None if besitz is None else gefiltert(a, "besitz", besitz)
        eintraege.append(eintrag)
    return {"eintraege": eintraege}


def _restwerte(a: Anfrage, daten: dict) -> dict:
    return liste(
        a, "restwert", zugriff.auflisten(a.v, "restwert", daten["fahrzeug_id"])
    )


def _regeln(a: Anfrage, daten: dict) -> dict:
    return liste(a, "regel", zugriff.auflisten(a.v, "regel", daten.get("fahrzeug_id")))


def _tankungen(a: Anfrage, daten: dict) -> dict:
    von = date.fromisoformat(daten["von"]) if "von" in daten else date.min
    bis = date.fromisoformat(daten["bis"]) if "bis" in daten else date.max
    tankungen = [
        tankung
        for tankung in zugriff.auflisten(a.v, "tankung", daten["fahrzeug_id"])
        # Der Tag gilt in der Zeitzone von Home Assistant.
        if von
        <= datetime.fromisoformat(tankung["zeitpunkt"]).astimezone(a.zeitzone).date()
        <= bis
    ]
    return liste(a, "tankung", tankungen)


def _kostenposten(a: Anfrage, daten: dict) -> dict:
    posten = zugriff.auflisten(a.v, "kostenposten", daten["fahrzeug_id"])
    if "status" in daten:
        posten = [p for p in posten if p["status"] == daten["status"]]
    return liste(a, "kostenposten", posten)


def _bestaetigen(a: Anfrage, daten: dict) -> dict | None:
    eintrag_id = daten["eintrag_id"]
    vorher = vorhanden(a, "kostenposten", eintrag_id)
    werte = {k: w for k, w in daten.items() if k != "eintrag_id"}
    werte["status"] = "gebucht"
    pruefen_aenderung(a, "kostenposten", "aendern", vorher, werte)
    zugriff.aendern(a.v, "kostenposten", eintrag_id, werte, a.kontext)
    return gefiltert(a, "kostenposten", zugriff.lesen(a.v, "kostenposten", eintrag_id))


_KATEGORIEN = (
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
_STANDARD_TAGS = ["Urlaub", "Arbeit", "Anhänger", "Langstrecke", "Stadt", "Winter"]
_STANDARD_UNTERARTEN = {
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
_STANDARD_KRAFTSTOFFSORTEN = {
    "benzin": ["Super E10", "Super E5", "Super Plus", "Premium-Benzin"],
    "diesel": ["Diesel", "Premium-Diesel", "HVO100"],
    "lpg": ["Autogas (LPG)"],
    "cng": ["Erdgas (CNG)"],
}


def _je_gruppe(a: Anfrage, name: str, standard: dict) -> dict:
    """Gespeicherte Gruppen; fehlende kommen aus den Standardwerten."""
    gespeichert = zugriff.einstellung_lesen(a.v, f"auswahl_{name}", {})
    return {
        gruppe: list(gespeichert.get(gruppe, werte))
        for gruppe, werte in standard.items()
    }


def _wirksam(a: Anfrage) -> dict:
    """Die Listen so, wie sie gelten; Standardwerte werden nur ergänzt, nie gespeichert."""
    tags = zugriff.einstellung_lesen(a.v, "auswahl_tags")
    kategorien = zugriff.einstellung_lesen(a.v, "auswahl_kategorien")
    if kategorien is None:
        kategorien = [
            {"schluessel": k, "name": None, "aktiv": True} for k in _KATEGORIEN
        ]
    return {
        "tags": list(_STANDARD_TAGS) if tags is None else tags,
        "unterarten": _je_gruppe(a, "unterarten", _STANDARD_UNTERARTEN),
        "kraftstoffsorten": _je_gruppe(
            a, "kraftstoffsorten", _STANDARD_KRAFTSTOFFSORTEN
        ),
        "kategorien": kategorien,
    }


def _auswahllisten(a: Anfrage, daten: dict) -> dict:
    return _wirksam(a) | {
        "vorgaben": {
            "land": zugriff.einstellung_lesen(a.v, "standard_land", STANDARD_LAND),
            "waehrung": zugriff.einstellung_lesen(
                a.v, "standard_waehrung", STANDARD_WAEHRUNG
            ),
        }
    }


def einstellung_speichern(a: Anfrage, schluessel: str, wert: object) -> None:
    """Eine Einstellung nach der Rechteprüfung setzen."""
    alt = zugriff.einstellung_lesen(a.v, schluessel)
    vorher = None if alt is None else {"schluessel": schluessel, "wert": alt}
    art = "anlegen" if vorher is None else "aendern"
    pruefen_aenderung(a, "einstellung", art, vorher, {"wert": wert})
    zugriff.einstellung_setzen(a.v, schluessel, wert, a.kontext)


def _auswahlliste_speichern(a: Anfrage, daten: dict) -> dict:
    einstellung_speichern(a, f"auswahl_{daten['liste']}", daten["werte"])
    return {}


def _ersetzt(werte: list[str], alt: str, neu: str) -> list[str]:
    return [neu if w == alt else w for w in werte]


def _umbenennen(a: Anfrage, daten: dict) -> dict:
    liste_name, gruppe = daten["liste"], daten.get("gruppe")
    alt, neu = daten["alt"], daten["neu"]
    gruppen = {
        "unterarten": _KATEGORIEN,
        "kraftstoffsorten": tuple(_STANDARD_KRAFTSTOFFSORTEN),
    }.get(liste_name)
    if (gruppen is None) != (gruppe is None) or (
        gruppen is not None and gruppe not in gruppen
    ):
        raise pruefungen.ungueltig("gruppe")
    wirksam = _wirksam(a)[liste_name]
    werte = wirksam if gruppen is None else wirksam[gruppe]
    if alt not in werte:
        raise pruefungen.ungueltig("alt")
    if neu in werte or not pruefungen.listenwert(neu):
        raise pruefungen.ungueltig("neu")

    neue_werte = _ersetzt(werte, alt, neu)
    if gruppen is None:
        speichern = neue_werte
    else:
        speichern = zugriff.einstellung_lesen(a.v, f"auswahl_{liste_name}", {})
        speichern = {**speichern, gruppe: neue_werte}
    einstellung_speichern(a, f"auswahl_{liste_name}", speichern)

    geaendert = 0

    def setzen(tabelle: str, datensaetze: list[dict], feld: str) -> None:
        nonlocal geaendert
        for satz in datensaetze:
            if feld == "tags":
                # Ein bereits vorhandenes neues Tag nicht doppelt führen.
                neu_wert = list(dict.fromkeys(_ersetzt(satz["tags"], alt, neu)))
            else:
                neu_wert = neu
            zugriff.aendern(a.v, tabelle, satz["id"], {feld: neu_wert}, a.kontext)
            geaendert += 1

    if liste_name == "tags":
        for tabelle in ("tankung", "ladung", "kostenposten"):
            treffer = [s for s in zugriff.auflisten(a.v, tabelle) if alt in s["tags"]]
            setzen(tabelle, treffer, "tags")
    elif liste_name == "unterarten":
        for tabelle in ("kostenposten", "regel"):
            treffer = [
                s
                for s in zugriff.auflisten(a.v, tabelle)
                if s["kategorie"] == gruppe and s["unterart"] == alt
            ]
            setzen(tabelle, treffer, "unterart")
    else:
        fahrzeuge = zugriff.auflisten(a.v, "fahrzeug")
        passend = {f["id"] for f in fahrzeuge if f["kraftstoffart"] == gruppe}
        setzen(
            "tankung",
            [
                s
                for s in zugriff.auflisten(a.v, "tankung")
                if s["fahrzeug_id"] in passend and s["kraftstoffsorte"] == alt
            ],
            "kraftstoffsorte",
        )
        setzen(
            "fahrzeug",
            [
                f
                for f in fahrzeuge
                if f["id"] in passend and f["kraftstoffsorte_standard"] == alt
            ],
            "kraftstoffsorte_standard",
        )
    return {"geaendert": geaendert}


def _adblue_posten(a: Anfrage, werte: dict, adblue: dict) -> dict:
    ml = adblue["menge_ml"]
    unterarten = _wirksam(a)["unterarten"]["wartung"]
    datum = datetime.fromisoformat(werte["zeitpunkt"]).astimezone(a.zeitzone).date()
    return {
        "fahrzeug_id": werte["fahrzeug_id"],
        "kategorie": "wartung",
        "unterart": "AdBlue" if "AdBlue" in unterarten else None,
        "bezeichnung": "AdBlue",
        "material": f"{ml // 1000},{ml % 1000 // 10:02d} L",
        "betrag_cent": adblue["betrag_cent"],
        "datum": datum.isoformat(),
        "km": werte.get("km"),
    }


def _tankung_speichern() -> Befehl:
    einfach = _speichern("tankung")

    def ausfuehren(a: Anfrage, daten: dict) -> dict | None:
        adblue = daten.get("adblue")
        if adblue is None:
            return einfach.ausfuehren(a, daten)
        werte = daten["werte"]
        if daten.get("eintrag_id") is not None:
            raise pruefungen.ungueltig("adblue")
        fahrzeug = zugriff.lesen(a.v, "fahrzeug", werte["fahrzeug_id"])
        if fahrzeug["kraftstoffart"] != "diesel":
            raise pruefungen.ungueltig("adblue")
        ergebnis = einfach.ausfuehren(a, {"werte": werte})
        posten = _adblue_posten(a, werte, adblue)
        pruefen_aenderung(a, "kostenposten", "anlegen", None, posten)
        zugriff.anlegen(a.v, "kostenposten", posten, a.kontext)
        return ergebnis

    return Befehl(einfach.vorgang, einfach.schema, ausfuehren)


def _adblue_speichern(a: Anfrage, daten: dict) -> dict | None:
    fahrzeug = vorhanden(a, "fahrzeug", daten["fahrzeug_id"])
    if fahrzeug["kraftstoffart"] != "diesel":
        raise pruefungen.UngueltigeDaten(
            "Ungültiger Wert in Spalte fahrzeug_id.",
            "fahrzeug_id",
            "adblue_nur_diesel",
        )
    posten = _adblue_posten(a, daten, daten)
    posten["bemerkung"] = daten.get("kommentar")
    pruefen_aenderung(a, "kostenposten", "anlegen", None, posten)
    eintrag_id = zugriff.anlegen(a.v, "kostenposten", posten, a.kontext)
    return gefiltert(a, "kostenposten", zugriff.lesen(a.v, "kostenposten", eintrag_id))


def _ladungen(a: Anfrage, daten: dict) -> dict:
    return liste(a, "ladung", zugriff.auflisten(a.v, "ladung", daten["fahrzeug_id"]))


def _integration_schuetzen(ladung: dict, art: str, werte: dict) -> None:
    """Ladungen aus einer Integration lassen sich nur ergänzen, auch vom Verwalter."""
    if ladung["herkunft"] == "manuell":
        return
    if art == "aendern" and werte.keys() <= berechtigung.ERGAENZUNGEN_LADUNG:
        return
    raise berechtigung.KeinZugriff


def _ladestand_pruefen(ladung: dict, werte: dict) -> None:
    vor, nach = ladung.get("soc_vor"), ladung.get("soc_nach")
    if not {"soc_vor", "soc_nach"} & werte.keys() or vor is None or nach is None:
        return
    if vor >= nach:
        raise pruefungen.UngueltigeDaten(
            "Ungültiger Wert in Spalte soc_nach.", "soc_nach", "ladestand"
        )


def _ladung_speichern() -> Befehl:
    def ausfuehren(a: Anfrage, daten: dict) -> dict:
        werte = dict(daten["werte"])
        eintrag_id = daten.get("eintrag_id")
        vorher = None
        if eintrag_id is None:
            for feld in _LADUNG_PFLICHT:
                if feld not in werte:
                    raise pruefungen.ungueltig(feld)
        else:
            vorher = vorhanden(a, "ladung", eintrag_id)
            pruefen_aenderung(a, "ladung", "aendern", vorher, werte)
            _integration_schuetzen(vorher, "aendern", werte)
        if "fahrzeug_id" in werte and (
            vorher is None or werte["fahrzeug_id"] != vorher["fahrzeug_id"]
        ):
            vorhanden(a, "fahrzeug", werte["fahrzeug_id"])
            besitze = zugriff.auflisten(a.v, "besitz", werte["fahrzeug_id"])
            if _beendet(besitze[-1] if besitze else None, a.heute):
                raise pruefungen.ungueltig("fahrzeug_id")
        if (
            "start" in werte
            and datetime.fromisoformat(werte["start"]) > a.kontext.zeitpunkt
        ):
            raise pruefungen.ungueltig("start")
        _ladestand_pruefen((vorher or {}) | werte, werte)
        if vorher is None:
            werte["herkunft"] = "manuell"
            pruefen_aenderung(a, "ladung", "anlegen", None, werte)
            eintrag_id = zugriff.anlegen(a.v, "ladung", werte, a.kontext)
        else:
            zugriff.aendern(a.v, "ladung", eintrag_id, werte, a.kontext)
        return gefiltert(a, "ladung", zugriff.lesen(a.v, "ladung", eintrag_id))

    return Befehl("belege_schreiben", schema.LADUNG_SPEICHERN, ausfuehren)


def _ladung_loeschen() -> Befehl:
    einfach = _loeschen("ladung", "belege_schreiben")

    def ausfuehren(a: Anfrage, daten: dict) -> dict:
        ladung = vorhanden(a, "ladung", daten["eintrag_id"])
        _integration_schuetzen(ladung, "loeschen", {})
        return einfach.ausfuehren(a, daten)

    return Befehl(einfach.vorgang, einfach.schema, ausfuehren)


def _eigene_einstellungen(a: Anfrage, daten: dict) -> dict:
    return zugriff.benutzer_einstellungen_lesen(a.v, a.benutzer.id)


def _eigene_einstellung_speichern(a: Anfrage, daten: dict) -> dict:
    schluessel = daten["schluessel"]
    if not isinstance(schluessel, str):
        raise pruefungen.ungueltig("schluessel")
    zugriff.benutzer_einstellung_setzen(
        a.v, a.benutzer.id, schluessel, daten["wert"], a.kontext
    )
    return {}


_VORSCHLAGSFELDER = ("durchgefuehrt_von", "material")
_MAX_VORSCHLAEGE = 200
_MAX_VORSCHLAGSLAENGE = 120


def _vorschlaege(a: Anfrage, daten: dict) -> dict:
    feld = daten["feld"]
    fahrzeug_id = daten.get("fahrzeug_id")
    if feld not in _VORSCHLAGSFELDER or (feld == "material") != (
        fahrzeug_id is not None
    ):
        raise pruefungen.ungueltig("feld")
    if fahrzeug_id is None:
        fahrzeuge = [f["id"] for f in zugriff.auflisten(a.v, "fahrzeug")]
    else:
        fahrzeuge = [vorhanden(a, "fahrzeug", fahrzeug_id)["id"]]
    alle = a.rechte.finanzdetails or a.rechte.verwalten
    zaehler: dict[str, list] = {}
    for fid in fahrzeuge:
        for posten in zugriff.auflisten(a.v, "kostenposten", fid):
            if not alle and posten.get("erstellt_von") != a.benutzer.id:
                continue
            quellen = [posten]
            if feld == "material":
                quellen += posten["positionen"] or []
            for quelle in quellen:
                wert = (quelle.get(feld) or "").strip()
                if not wert or len(wert) > _MAX_VORSCHLAGSLAENGE:
                    continue
                eintrag = zaehler.setdefault(wert.casefold(), [{}, ""])
                eintrag[0][wert] = eintrag[0].get(wert, 0) + 1
                eintrag[1] = max(eintrag[1], posten["datum"])
    rangfolge = []
    for schreibweisen, neuestes in zaehler.values():
        haeufig = max(schreibweisen, key=lambda s: schreibweisen[s])
        rangfolge.append((-sum(schreibweisen.values()), _umkehr(neuestes), haeufig))
    rangfolge.sort()
    return {"werte": [r[2] for r in rangfolge[:_MAX_VORSCHLAEGE]]}


def _umkehr(text: str) -> tuple:
    """Sortierschlüssel: neuestes Datum zuerst."""
    return tuple(-ord(z) for z in text)


def _bilder_klein(a: Anfrage, d: dict) -> dict:
    return {"bilder": bild.klein_lesen(a.v, d.get("fahrzeug_ids"))}


def _bild_gross(a: Anfrage, d: dict) -> dict:
    return {"gross": bild.gross_lesen(a.v, d["fahrzeug_id"])}


def _bild_speichern(a: Anfrage, d: dict) -> dict:
    bild.speichern(a.v, d["fahrzeug_id"], d["klein"], d["gross"], a.kontext)
    return {}


def _bild_loeschen(a: Anfrage, d: dict) -> dict:
    bild.loeschen(a.v, d["fahrzeug_id"], a.kontext)
    return {}


BEFEHLE = {
    "fahrzeugbilder_klein": Befehl(
        "fahrzeuge_lesen", schema.BILDER_KLEIN, _bilder_klein
    ),
    "fahrzeugbild": Befehl("fahrzeuge_lesen", schema.FAHRZEUG_PFLICHT, _bild_gross),
    "fahrzeugbild_speichern": Befehl(
        "stammdaten_schreiben", schema.BILD_SPEICHERN, _bild_speichern
    ),
    "fahrzeugbild_loeschen": Befehl(
        "stammdaten_schreiben", schema.FAHRZEUG_PFLICHT, _bild_loeschen
    ),
    "eigene_einstellungen": Befehl(
        "eigene_einstellungen", schema.LEER, _eigene_einstellungen
    ),
    "eigene_einstellung_speichern": Befehl(
        "eigene_einstellungen", schema.EIGENE_EINSTELLUNG, _eigene_einstellung_speichern
    ),
    "kostenposten_vorschlaege": Befehl(
        "kostenposten_lesen", schema.VORSCHLAEGE, _vorschlaege
    ),
    "fahrzeuge": Befehl("fahrzeuge_lesen", schema.FAHRZEUGE, _fahrzeuge),
    "fahrzeug_speichern": _speichern("fahrzeug"),
    "fahrzeug_loeschen": _loeschen("fahrzeug", "stammdaten_schreiben"),
    "besitz_speichern": _speichern("besitz"),
    "besitz_loeschen": _loeschen("besitz", "stammdaten_schreiben"),
    "restwerte": Befehl("finanzstammdaten_lesen", schema.FAHRZEUG_PFLICHT, _restwerte),
    "restwert_speichern": _speichern("restwert"),
    "restwert_loeschen": _loeschen("restwert", "stammdaten_schreiben"),
    "regeln": Befehl("finanzstammdaten_lesen", schema.FAHRZEUG_WAHL, _regeln),
    "regel_speichern": _speichern("regel"),
    "regel_loeschen": _loeschen("regel", "stammdaten_schreiben"),
    "auswahllisten": Befehl("auswahllisten_lesen", schema.LEER, _auswahllisten),
    "auswahlliste_speichern": Befehl(
        "stammdaten_schreiben", schema.AUSWAHLLISTE, _auswahlliste_speichern
    ),
    "tankungen": Befehl("belege_lesen", schema.TANKUNGEN, _tankungen),
    "auswahlwert_umbenennen": Befehl(
        "stammdaten_schreiben", schema.UMBENENNEN, _umbenennen
    ),
    "tankung_speichern": _tankung_speichern(),
    "ladungen": Befehl("belege_lesen", schema.FAHRZEUG_PFLICHT, _ladungen),
    "ladung_speichern": _ladung_speichern(),
    "ladung_loeschen": _ladung_loeschen(),
    "adblue_speichern": Befehl(
        "kostenposten_schreiben", schema.ADBLUE_SPEICHERN, _adblue_speichern
    ),
    "tankung_loeschen": _loeschen("tankung", "belege_schreiben"),
    "kostenposten": Befehl("kostenposten_lesen", schema.KOSTENPOSTEN, _kostenposten),
    "kostenposten_speichern": _speichern("kostenposten"),
    "kostenposten_loeschen": _loeschen("kostenposten", "kostenposten_schreiben"),
    "posten_bestaetigen": Befehl(
        "offene_posten_bestaetigen", schema.BESTAETIGEN, _bestaetigen
    ),
}
