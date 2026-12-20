"""Übersicht und alle daraus abgeleiteten Ansichten (G1, G2).

Alle Ansichten rechnen mit derselben Auswertung eines Besitzes zu einem Stichtag.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction

from . import kosten, verbrauch
from .km import Kilometerverlauf, km_monotonie
from .typen import (
    Besitz,
    Fahrzeugdaten,
    Haushaltsfahrzeug,
    Haushaltswerte,
    Hinweis,
    Jahreswerte,
    Kategoriewert,
    Kennzahlen,
    Kostenposten,
    Messpunkt,
    SummeAktiv,
    SummeAlle,
    Tankung,
    Tankungszeile,
    UngueltigeEingabe,
    Verlaufspunkt,
    Wertverlustwerte,
    Zeitwerte,
)
from .wertverlust import Restwertkurve
from .zahlen import satz
from .zeit import TAGE_JE_MONAT, besitzmonate, besitztage, tag_im_monat

_HAUSHALT_BLOECKE = ("gesamt", "gesamt_ohne_wertverlust", "unterhalt", "energie")


def beendet(besitz: Besitz, stichtag: date) -> bool:
    """Das Ende ist eingetreten und nicht nur geplant."""
    return (
        besitz.ende is not None and not besitz.ende_geplant and besitz.ende <= stichtag
    )


class _Auswertung:
    """Die einem Besitz zugeordneten Belege, einmal sortiert."""

    def __init__(self, daten: Fahrzeugdaten, besitz: Besitz, heute: date) -> None:
        self.fahrzeug = daten.fahrzeug
        self.besitz = besitz
        naechster = min(
            (b.beginn for b in daten.besitze if b.beginn > besitz.beginn), default=None
        )

        def zugeordnet(datum: date) -> bool:
            return datum >= besitz.beginn and (naechster is None or datum < naechster)

        self.tankungen = verbrauch.sortiert(
            [t for t in daten.tankungen if zugeordnet(t.datum)]
        )
        self.posten = sorted(
            (p for p in daten.kostenposten if zugeordnet(p.datum)),
            key=lambda p: (p.datum, p.id),
        )
        self.kilometer = Kilometerverlauf(
            besitz.beginn,
            besitz.km_beginn,
            [Messpunkt(t.datum, t.km, t.id) for t in self.tankungen]
            + [Messpunkt(p.datum, p.km, p.id) for p in self.posten if p.km is not None],
        )
        self.kurve = None
        if besitz.art == "kauf":
            self.kurve = Restwertkurve(
                besitz, daten.restwerte, beendet(besitz, heute), naechster
            )

    def zaehlende_tankungen(self, stichtag: date) -> list[Tankung]:
        """Bei beendetem Besitz zählen alle zugeordneten Belege."""
        if beendet(self.besitz, stichtag):
            return self.tankungen
        return [t for t in self.tankungen if t.datum <= stichtag]

    def gebuchte_posten(self, stichtag: date) -> list[Kostenposten]:
        alle = beendet(self.besitz, stichtag)
        return [
            p
            for p in self.posten
            if p.status == "gebucht" and (alle or p.datum <= stichtag)
        ]

    def kategorien(self, stichtag: date) -> dict[str, Kategoriewert]:
        return kosten.kategorien(
            self.gebuchte_posten(stichtag),
            self.zaehlende_tankungen(stichtag),
            stichtag,
            beendet(self.besitz, stichtag),
        )

    def wertverlust(self, stichtag: date) -> Wertverlustwerte:
        if self.kurve is None:
            return Wertverlustwerte(None, None, None)
        return self.kurve.werte_am(stichtag, beendet(self.besitz, stichtag))

    def verbrauch(self, stichtag: date):
        return verbrauch.verbrauchswerte(
            [t for t in self.tankungen if t.datum <= stichtag],
            self.fahrzeug.anzeige_bezug,
            self.fahrzeug.tankvolumen_ml,
        )

    def kennzahlen(self, stichtag: date) -> Kennzahlen:
        besitz = self.besitz
        ist_beendet = beendet(besitz, stichtag)
        offenes_ende = (
            besitz.ende if besitz.ende is not None and besitz.ende > stichtag else None
        )
        km = self.kilometer.werte(stichtag, offenes_ende)
        tage = besitztage(besitz.beginn, stichtag)
        verbrauchswerte, meldungen = self.verbrauch(stichtag)

        meldungen += km_monotonie(self.kilometer.bis(stichtag))
        meldungen += kosten.hinweise(
            self.gebuchte_posten(stichtag), self.zaehlende_tankungen(stichtag)
        )
        if self.kurve is not None:
            meldungen += self.kurve.hinweise(stichtag, ist_beendet)
        if besitz.art == "leasing_miete" and besitz.km_modell is not None:
            meldungen.append(Hinweis("nachzahlung_nicht_berechnet"))
        if self.fahrzeug.antrieb in ("elektro", "phev"):
            meldungen.append(Hinweis("stromverbrauch_nicht_berechnet"))

        return Kennzahlen(
            fahrzeug_id=self.fahrzeug.id,
            besitz_id=besitz.id,
            stichtag=stichtag,
            beendet=ist_beendet,
            zeit=Zeitwerte(tage, besitzmonate(besitz.beginn, stichtag)),
            km=km,
            kosten=kosten.kostenwerte(
                self.kategorien(stichtag),
                self.wertverlust(stichtag),
                [p for p in self.posten if p.status == "offen"],
                tage,
                km.gefahren,
            ),
            verbrauch=verbrauchswerte,
            hinweise=sorted(set(meldungen), key=lambda h: (h.code, h.bezug_id or "")),
        )


def _massgeblich(
    daten: Fahrzeugdaten, heute: date, stichtag: date | None = None
) -> tuple[_Auswertung, date]:
    """Besitz mit dem spätesten Beginn und der für ihn geltende Stichtag."""
    if stichtag is not None and stichtag > heute:
        raise UngueltigeEingabe("Der Stichtag liegt in der Zukunft.")
    bis = heute if stichtag is None else stichtag
    begonnen = [b for b in daten.besitze if b.beginn <= bis]
    if not begonnen:
        raise UngueltigeEingabe("Zu diesem Tag gibt es keinen Besitz.")
    besitz = max(begonnen, key=lambda b: (b.beginn, b.id))
    if beendet(besitz, bis):
        bis = besitz.ende
    return _Auswertung(daten, besitz, heute), bis


def kennzahlen(
    daten: Fahrzeugdaten, heute: date, stichtag: date | None = None
) -> Kennzahlen:
    """Alle Kennzahlen eines Fahrzeugs zum Stichtag."""
    auswertung, bis = _massgeblich(daten, heute, stichtag)
    return auswertung.kennzahlen(bis)


def tankungsliste(daten: Fahrzeugdaten, heute: date) -> list[Tankungszeile]:
    """Tankungen des maßgeblichen Besitzes mit Werten je Zeile."""
    auswertung, stichtag = _massgeblich(daten, heute)
    werte, _ = auswertung.verbrauch(stichtag)
    je_ende = {s.ende_id: s for s in werte.segmente}
    stuecke = {z.ende_id: z for z in werte.zwischenstuecke}
    vergleich = auswertung.fahrzeug.anzeige_bezug == "tankung"

    zeilen = []
    vorher = auswertung.besitz.km_beginn
    tankungen = [t for t in auswertung.tankungen if t.datum <= stichtag]
    for nummer, t in enumerate(tankungen, start=1):
        segment = je_ende.get(t.id)
        stueck = stuecke.get(t.id) if segment is None else None
        abweichung = None
        if segment is not None and segment.anzeige is not None and vergleich:
            abweichung = satz(
                Fraction(segment.anzeige) - Fraction(segment.menge_ml, 10 * segment.km)
            )
        zeilen.append(
            Tankungszeile(
                nummer=nummer,
                tankung_id=t.id,
                gefahren=t.km - vorher,
                cent_je_liter=satz(Fraction(t.betrag_cent * 1000, t.menge_ml)),
                l_100km=(
                    segment.l_100km
                    if segment is not None
                    else None
                    if stueck is None
                    else stueck.l_100km
                ),
                abweichung=abweichung,
                aus_fuellstand=stueck is not None and stueck.aus_fuellstand,
                ausgeschlossen=None if stueck is None else stueck.ausgeschlossen,
            )
        )
        vorher = t.km
    return zeilen


def _monatsletzte(von: date, vor: date) -> list[date]:
    """Alle Monatsletzten ab `von` und vor `vor`."""
    ergebnis = []
    jahr, monat = von.year, von.month
    while (letzter := tag_im_monat(jahr, monat, 31)) < vor:
        ergebnis.append(letzter)
        jahr, monat = (jahr + 1, 1) if monat == 12 else (jahr, monat + 1)
    return ergebnis


def verlauf(daten: Fahrzeugdaten, heute: date) -> list[Verlaufspunkt]:
    """Punkte an den Monatsletzten und am Stichtag ab der Mindeststrecke."""
    auswertung, stichtag = _massgeblich(daten, heute)
    punkte = []
    for tag in [*_monatsletzte(auswertung.besitz.beginn, stichtag), stichtag]:
        werte = auswertung.kennzahlen(tag)
        if werte.km.gefahren < auswertung.fahrzeug.mindest_km_verlauf:
            continue
        punkte.append(
            Verlaufspunkt(
                datum=tag,
                gefahren=werte.km.gefahren,
                gesamt_cent=werte.kosten.gesamt_cent,
                gesamt_ohne_wertverlust_cent=werte.kosten.gesamt_ohne_wertverlust_cent,
                je_km=werte.kosten.je_km["gesamt"],
                je_km_ohne_wertverlust=werte.kosten.je_km["gesamt_ohne_wertverlust"],
            )
        )
    return punkte


def kalenderjahre(daten: Fahrzeugdaten, heute: date) -> list[Jahreswerte]:
    """Je Jahr die Differenz der Stände am Anfang und am Ende."""
    auswertung, stichtag = _massgeblich(daten, heute)
    beginn = auswertung.besitz.beginn
    segmente = auswertung.verbrauch(stichtag)[0].segmente
    datum_je_tankung = {t.id: t.datum for t in auswertung.tankungen}

    def stand(tag: date) -> tuple[dict[str, Kategoriewert], int | None, int]:
        if tag < beginn:
            leer = dict.fromkeys(kosten.KATEGORIEN, Kategoriewert(0, 0))
            verlust = None if auswertung.kurve is None else 0
            return leer, verlust, auswertung.besitz.km_beginn
        return (
            auswertung.kategorien(tag),
            auswertung.wertverlust(tag).wertverlust_cent,
            auswertung.kilometer.km_am(tag, stichtag),
        )

    jahre = []
    for jahr in range(beginn.year, stichtag.year + 1):
        von = max(date(jahr, 1, 1), beginn)
        bis = min(date(jahr, 12, 31), stichtag)
        alt, verlust_alt, km_alt = stand(von - timedelta(days=1))
        neu, verlust_neu, km_neu = stand(bis)
        werte = {
            name: Kategoriewert(
                neu[name].gezahlt_cent - alt[name].gezahlt_cent,
                neu[name].angerechnet_cent - alt[name].angerechnet_cent,
            )
            for name in kosten.KATEGORIEN
        }
        verlust = None if verlust_neu is None else verlust_neu - verlust_alt
        summen = kosten.bloecke(werte, verlust)
        tage = (bis - von).days + 1
        km = km_neu - km_alt
        im_jahr = [s for s in segmente if von <= datum_je_tankung[s.ende_id] <= bis]
        real = verbrauch.real(im_jahr)
        jahre.append(
            Jahreswerte(
                jahr=jahr,
                von=von,
                bis=bis,
                tage=tage,
                km=km,
                kategorien=werte,
                wertverlust_cent=verlust,
                unterhalt_cent=summen["unterhalt"],
                unterhalt_ohne_wertverlust_cent=summen["unterhalt_ohne_wertverlust"],
                energie_cent=summen["energie"],
                gesamt_cent=summen["gesamt"],
                gesamt_ohne_wertverlust_cent=summen["gesamt_ohne_wertverlust"],
                je_km=satz(Fraction(summen["gesamt"], km)) if km else None,
                je_monat=satz(Fraction(summen["gesamt"], tage) * TAGE_JE_MONAT),
                liter_ml=sum(
                    t.menge_ml for t in auswertung.tankungen if von <= t.datum <= bis
                ),
                real_l_100km=None if real is None else satz(real),
            )
        )
    return jahre


def vergleich(liste: Sequence[Fahrzeugdaten], heute: date) -> list[Kennzahlen]:
    """Kennzahlen mehrerer Fahrzeuge in der übergebenen Reihenfolge."""
    return [kennzahlen(daten, heute) for daten in liste]


def _summe(werte) -> Decimal:
    return sum((w for w in werte if w is not None), Decimal("0.000000"))


def haushalt(
    liste: Sequence[Fahrzeugdaten], heute: date, mit_vergangenen: bool = False
) -> Haushaltswerte:
    """Alle Fahrzeuge des Haushalts mit Summen."""
    eintraege = []
    for daten in liste:
        if not any(b.beginn <= heute for b in daten.besitze):
            continue
        auswertung, stichtag = _massgeblich(daten, heute)
        aktiv = not beendet(auswertung.besitz, heute)
        if aktiv or mit_vergangenen:
            schluessel = (not aktiv, auswertung.besitz.beginn, daten.fahrzeug.id)
            eintraege.append(
                (
                    schluessel,
                    Haushaltsfahrzeug(auswertung.kennzahlen(stichtag), aktiv),
                )
            )
    fahrzeuge = [eintrag for _, eintrag in sorted(eintraege, key=lambda e: e[0])]

    aktive = [e.kennzahlen for e in fahrzeuge if e.aktiv]
    summe_aktiv = SummeAktiv(
        je_monat={
            block: _summe(k.kosten.je_monat[block] for k in aktive)
            for block in _HAUSHALT_BLOECKE
        },
        je_jahr={
            block: _summe(k.kosten.je_jahr[block] for k in aktive)
            for block in _HAUSHALT_BLOECKE
        },
        fahrleistung_monat=_summe(k.km.fahrleistung_monat for k in aktive),
        fahrleistung_jahr=_summe(k.km.fahrleistung_jahr for k in aktive),
        gesamt_cent=sum(k.kosten.gesamt_cent for k in aktive),
        gefahren=sum(k.km.gefahren for k in aktive),
    )
    summe_alle = None
    if mit_vergangenen:
        alle = [e.kennzahlen for e in fahrzeuge]
        summe_alle = SummeAlle(
            gesamt_cent=sum(k.kosten.gesamt_cent for k in alle),
            gesamt_ohne_wertverlust_cent=sum(
                k.kosten.gesamt_ohne_wertverlust_cent for k in alle
            ),
            gezahlt={
                name: sum(k.kosten.kategorien[name].gezahlt_cent for k in alle)
                for name in kosten.KATEGORIEN
            },
            gefahren=sum(k.km.gefahren for k in alle),
        )
    return Haushaltswerte(fahrzeuge, summe_aktiv, summe_alle)
