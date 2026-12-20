// AP7b Teil C1 und C2 (Pflichtprüfungen 7 und 8) sowie das bleibende Verhalten aus AP7a für das Tankformular.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import {
  alleElemente,
  aufraeumen,
  aufrufeVon,
  aufschiebbar,
  RECHTE,
  ruhe,
  suche,
  text,
  wirfFehler,
} from "./hilfen.js";
import {
  alsText,
  benziner,
  beschriftung,
  fehlertext,
  feld,
  fuelle,
  istAn,
  istPflicht,
  knopf,
  schalter,
  schreibt,
  setze,
  sichtbarOhneAufklappen,
  tankung,
  tiefsterFokus,
  uhr,
  uhrZurueck,
  umschalten,
  ungueltig,
} from "./hilfen-erfassung.js";
import { adr, DIESEL, rahmen, vorbereiten } from "./hilfen-ap7b.js";
import fremd from "./fremdwaehrung.json";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

async function bereit({ fahrzeuge = [benziner(1)], antworten = {}, rechte = RECHTE.erfassen } = {}) {
  return rahmen({ route: adr("tanken"), rechte, fahrzeuge, antworten, warteAuf: "Kilometerstand" });
}

const speichernTaste = (el) => knopf(el, "Tankung speichern");
async function absenden(el) {
  speichernTaste(el).click();
  await ruhe(8);
}
const gesendet = (aufrufe) => aufrufeVon(aufrufe, "tankung_speichern");
const werteVon = (aufrufe) => gesendet(aufrufe)[0].werte;
const wert = (el, name) => feld(el, name).value;

describe("Anordnung (C2)", () => {
  it("zeigt ohne Aufklappen alle Felder in der festgelegten Reihenfolge", async () => {
    const { el } = await bereit();
    const namen = ["Kilometerstand", "Menge", "Preis je Liter", "Gesamtpreis", "Kraftstoffsorte", "Bordcomputer"];
    const ctrls = namen.map((n) => feld(el, n));
    ctrls.push(schalter(el, "Vollgetankt"), feld(el, "Datum"), feld(el, "Uhrzeit"));
    for (const c of ctrls) {
      expect(c).toBeTruthy();
      expect(sichtbarOhneAufklappen(c)).toBe(true);
    }
    const alle = alleElemente(el);
    const orte = ctrls.map((c) => alle.indexOf(c));
    expect(orte).toEqual([...orte].sort((a, b) => a - b));
  });

  it("Pflichtfelder sind nicht markiert, behalten aber aria-required; freiwillige tragen (optional)", async () => {
    const { el } = await bereit();
    const km = feld(el, "Kilometerstand");
    expect(istPflicht(km)).toBe(true);
    expect(beschriftung(km.labels[0])).not.toMatch(/\*|Pflicht|optional/);
    expect(beschriftung(feld(el, "Bordcomputer").labels[0])).toContain("(optional)");
  });

  it("Pflichtfelder des Profils stehen oberhalb des aufklappbaren Bereichs", async () => {
    const { el } = await bereit({
      fahrzeuge: [benziner(1, { pflichtfelder: { tankung: ["anzeige_verbrauch"], kostenposten: [], wartung: [] } })],
    });
    const bord = feld(el, "Bordcomputer");
    expect(istPflicht(bord)).toBe(true);
    expect(sichtbarOhneAufklappen(bord)).toBe(true);
    expect(beschriftung(bord.labels[0])).not.toContain("(optional)");
  });

  it("Land, Währung, Tags, Kommentar und die Merker liegen im aufklappbaren Bereich", async () => {
    const { el } = await bereit();
    const zusammen = suche(el, "details").find((d) => d.textContent.includes("Land, Währung, Tags, Kommentar"));
    expect(zusammen).toBeTruthy();
    expect(zusammen.open).toBe(false);
    for (const n of ["Land", "Währung", "Kommentar"]) expect(zusammen.contains(feld(el, n))).toBe(true);
    for (const n of ["Anzeige geschätzt", "km geschätzt", "Tankinhalt geschätzt", "Bordcomputer zurückgesetzt"]) {
      expect(zusammen.contains(schalter(el, n))).toBe(true);
    }
  });

  it("Kilometerstand nennt die Kilometer seit der letzten Tankung", async () => {
    const { el } = await bereit({ antworten: { tankungen: { eintraege: [tankung(1, { km: 1000 })] } } });
    setze(el, "Kilometerstand", "1234");
    await ruhe(4);
    expect(text(el)).toContain("234 km seit der letzten Tankung");
  });

  it("Die Ansicht Erfassen zeigt das Formular ohne Dialog mit der Schaltfläche Tankung speichern", async () => {
    const { el } = await bereit();
    expect(suche(el, "ccp-dialog")).toHaveLength(0);
    expect(speichernTaste(el)).toBeTruthy();
  });
});

describe("Kraftstoffsorte (C2)", () => {
  it.each([
    ["benzin", {}, ["Super E10", "Super E5"], "Super E10"],
    ["diesel", DIESEL, ["Diesel", "Premium-Diesel"], "Diesel"],
  ])("bietet die Sorten der Kraftstoffart %s an, vorbelegt mit der Standardsorte", async (_n, extra, sorten, standard) => {
    const { el } = await bereit({ fahrzeuge: [benziner(1, extra)] });
    const auswahl = feld(el, "Kraftstoffsorte");
    expect(sichtbarOhneAufklappen(auswahl)).toBe(true);
    const optionen = [...auswahl.querySelectorAll("option")].map((o) => o.textContent.trim()).filter((t) => t !== "");
    expect(optionen).toEqual(sorten);
    expect(auswahl.value).toBe(standard);
  });
});

describe("Preis (C1, Pflichtprüfung 7)", () => {
  async function mitMenge(menge = "42,10", opts) {
    const r = await bereit(opts);
    await fuelle(r.el, { km: "5000", liter: menge });
    return r;
  }

  it("Preis je Liter führt: 42,10 L zu 1,459 ergeben 61,42", async () => {
    const { el } = await mitMenge();
    setze(el, "Preis je Liter", "1,459");
    await ruhe(4);
    expect(wert(el, "Gesamtpreis")).toMatch(/^61[.,]42$/);
    expect(text(el)).toContain("Berechnet aus");
  });

  it("Gesamtpreis führt: 61,45 bei 42,10 L ergeben 1,460 je Liter", async () => {
    const { el } = await mitMenge();
    setze(el, "Gesamtpreis", "61,45");
    await ruhe(4);
    expect(wert(el, "Preis je Liter")).toMatch(/^1[.,]460$/);
    expect(text(el)).toContain("Berechnet aus");
  });

  it("das zuletzt bearbeitete Feld führt, beim Wechsel wird das andere neu berechnet", async () => {
    const { el } = await mitMenge();
    setze(el, "Preis je Liter", "1,459");
    await ruhe(3);
    setze(el, "Gesamtpreis", "70,00");
    await ruhe(3);
    expect(wert(el, "Preis je Liter")).toMatch(/^1[.,]663$/);
    expect(wert(el, "Gesamtpreis")).toMatch(/^70[.,]00$/);
    setze(el, "Preis je Liter", "2,000");
    await ruhe(3);
    expect(wert(el, "Gesamtpreis")).toMatch(/^84[.,]20$/);
  });

  it("das berechnete Feld folgt einer späteren Änderung der Menge", async () => {
    const { el } = await mitMenge();
    setze(el, "Preis je Liter", "1,459");
    await ruhe(3);
    setze(el, "Menge", "50");
    await ruhe(3);
    expect(wert(el, "Gesamtpreis")).toMatch(/^72[.,]95$/);
    setze(el, "Gesamtpreis", "61,45");
    await ruhe(3);
    setze(el, "Menge", "20");
    await ruhe(3);
    expect(wert(el, "Preis je Liter")).toMatch(/^3[.,]073$/);
  });

  it("gesendet wird nur der Gesamtpreis in Cent", async () => {
    const { el, aufrufe } = await mitMenge();
    setze(el, "Preis je Liter", "1,459");
    await ruhe(3);
    await absenden(el);
    const w = werteVon(aufrufe);
    expect(w.betrag_cent).toBe(6142);
    expect(w.menge_ml).toBe(42100);
    expect(Object.keys(w).filter((k) => /preis|je_liter/.test(k))).toEqual([]);
  });

  it.each([
    ["0,001", true],
    ["99,999", true],
    ["1.459", true],
    ["0", false],
    ["0,000", false],
    ["100", false],
    ["99,9991", false],
    ["1,4591", false],
    ["abc", false],
  ])("Preis je Liter %j ist gültig: %s", async (preis, gueltig) => {
    const { el, aufrufe } = await mitMenge("10");
    setze(el, "Preis je Liter", preis);
    await ruhe(3);
    await absenden(el);
    expect(gesendet(aufrufe)).toHaveLength(gueltig ? 1 : 0);
    expect(ungueltig(el).includes(feld(el, "Preis je Liter"))).toBe(!gueltig);
  });

  it("ohne Menge bleibt das andere Feld leer", async () => {
    const { el } = await bereit();
    setze(el, "Preis je Liter", "1,459");
    await ruhe(3);
    expect(wert(el, "Gesamtpreis")).toBe("");
    setze(el, "Gesamtpreis", "61,45");
    await ruhe(3);
    expect(wert(el, "Preis je Liter")).toBe("");
  });

  it("ist das führende Feld ungültig, bleibt das andere leer und nur das führende zeigt den Fehler", async () => {
    const { el, aufrufe } = await mitMenge();
    setze(el, "Preis je Liter", "abc");
    await ruhe(3);
    await absenden(el);
    expect(wert(el, "Gesamtpreis")).toBe("");
    const fehler = ungueltig(el);
    expect(fehler.includes(feld(el, "Preis je Liter"))).toBe(true);
    expect(fehler.includes(feld(el, "Gesamtpreis"))).toBe(false);
    expect(gesendet(aufrufe)).toHaveLength(0);
  });

  it("der Fehler eines Preisfelds verschwindet, sobald ein gültiger Wert eingegeben ist", async () => {
    const { el } = await mitMenge();
    setze(el, "Preis je Liter", "abc");
    await ruhe(3);
    await absenden(el);
    expect(ungueltig(el).includes(feld(el, "Preis je Liter"))).toBe(true);
    setze(el, "Preis je Liter", "1,459");
    await ruhe(3);
    expect(ungueltig(el).includes(feld(el, "Preis je Liter"))).toBe(false);
    expect(ungueltig(el).includes(feld(el, "Gesamtpreis"))).toBe(false);
  });

  it("sind beide Felder leer, zeigt Gesamtpreis den Fehler", async () => {
    const { el, aufrufe } = await mitMenge();
    await absenden(el);
    const fehler = ungueltig(el);
    expect(fehler.includes(feld(el, "Gesamtpreis"))).toBe(true);
    expect(fehler.includes(feld(el, "Preis je Liter"))).toBe(false);
    expect(gesendet(aufrufe)).toHaveLength(0);
  });

  describe("Fremdwährung", () => {
    async function mitFremd(kurs = "0,0402") {
      const r = await mitMenge("40");
      setze(r.el, "Währung", fremd.waehrung);
      await ruhe(4);
      setze(r.el, "Preis je Liter", "37,5");
      setze(r.el, "Kurs", kurs);
      await ruhe(4);
      return r;
    }

    it("beide Felder gelten in der Fremdwährung, darunter steht der Betrag in Euro", async () => {
      const { el, aufrufe } = await mitFremd();
      expect(wert(el, "Gesamtpreis")).toMatch(/^1500[.,]00$/);
      expect(text(el)).toContain("60,30");
      await absenden(el);
      expect(werteVon(aufrufe)).toMatchObject({
        waehrung: fremd.waehrung,
        original_betrag_cent: fremd.original_betrag_cent,
        kurs_eur: fremd.kurs_eur,
        betrag_cent: fremd.betrag_cent,
      });
    });

    it.each(["0", "0,0000", "", "abc"])("Kurs %j wird abgelehnt", async (kurs) => {
      const { el, aufrufe } = await mitFremd(kurs);
      await absenden(el);
      expect(gesendet(aufrufe)).toHaveLength(0);
      expect(ungueltig(el).includes(feld(el, "Kurs"))).toBe(true);
    });

    it("bei Euro gibt es keinen Kurs", async () => {
      const { el } = await bereit();
      expect(feld(el, "Kurs")).toBeUndefined();
    });
  });
});

describe("Füllstand (C2, Pflichtprüfung 8)", () => {
  const GUELTIG = { km: "5000", liter: "40", preis: "60" };

  it("ist bei Vollgetankt nicht sichtbar und erscheint bei Teilbetankung", async () => {
    const { el } = await bereit();
    expect(feld(el, "Füllstand danach")).toBeUndefined();
    umschalten(schalter(el, "Vollgetankt"));
    await ruhe(4);
    const f = feld(el, "Füllstand danach");
    expect(f).toBeTruthy();
    expect(sichtbarOhneAufklappen(f)).toBe(true);
    expect(istPflicht(f)).toBe(false);
  });

  it("wird bei Teilbetankung gesendet", async () => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, GUELTIG);
    umschalten(schalter(el, "Vollgetankt"));
    await ruhe(4);
    setze(el, "Füllstand danach", "60");
    await absenden(el);
    expect(werteVon(aufrufe)).toMatchObject({ voll: 0, fuellstand_prozent: 60 });
  });

  it("wird nach dem Zurückstellen auf voll leer gesendet", async () => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, GUELTIG);
    umschalten(schalter(el, "Vollgetankt"));
    await ruhe(4);
    setze(el, "Füllstand danach", "60");
    umschalten(schalter(el, "Vollgetankt"));
    await ruhe(4);
    await absenden(el);
    expect(werteVon(aufrufe).voll).toBe(1);
    expect(werteVon(aufrufe).fuellstand_prozent ?? null).toBeNull();
  });

  it("bleibt bei Teilbetankung ohne Eingabe leer", async () => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, GUELTIG);
    umschalten(schalter(el, "Vollgetankt"));
    await ruhe(4);
    await absenden(el);
    expect(gesendet(aufrufe)).toHaveLength(1);
    expect(werteVon(aufrufe).fuellstand_prozent ?? null).toBeNull();
  });

  it.each([
    ["1", true],
    ["100", true],
    ["0", false],
    ["101", false],
    ["55,5", false],
    ["abc", false],
  ])("Füllstand %j ist gültig: %s", async (eingabe, gueltig) => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, GUELTIG);
    umschalten(schalter(el, "Vollgetankt"));
    await ruhe(4);
    setze(el, "Füllstand danach", eingabe);
    await absenden(el);
    expect(gesendet(aufrufe)).toHaveLength(gueltig ? 1 : 0);
    expect(ungueltig(el).includes(feld(el, "Füllstand danach"))).toBe(!gueltig);
  });
});

describe("AdBlue (C2, Pflichtprüfung 8)", () => {
  const GUELTIG = { km: "5000", liter: "40", preis: "60" };
  const diesel = () => benziner(1, DIESEL);

  it.each([
    ["Diesel", [diesel()], true],
    ["Benzin", [benziner(1)], false],
    ["Gas", [benziner(1, { kraftstoffart: "lpg" })], false],
  ])("Schalter bei %s sichtbar: %s", async (_n, fahrzeuge, sichtbar) => {
    const { el } = await bereit({ fahrzeuge });
    expect(Boolean(schalter(el, "AdBlue mitgetankt"))).toBe(sichtbar);
  });

  it("zeigt nach dem Einschalten Menge und Betrag mit Hinweis", async () => {
    const { el } = await bereit({ fahrzeuge: [diesel()] });
    expect(feld(el, "Menge AdBlue")).toBeUndefined();
    umschalten(schalter(el, "AdBlue mitgetankt"));
    await ruhe(4);
    expect(istPflicht(feld(el, "Menge AdBlue"))).toBe(true);
    expect(istPflicht(feld(el, "Betrag AdBlue"))).toBe(true);
    expect(text(el)).toContain("Wird als eigener Kostenposten gespeichert");
  });

  it("sendet genau einen Befehl mit adblue", async () => {
    const { el, aufrufe } = await bereit({ fahrzeuge: [diesel()] });
    await fuelle(el, GUELTIG);
    umschalten(schalter(el, "AdBlue mitgetankt"));
    await ruhe(4);
    setze(el, "Menge AdBlue", "5");
    setze(el, "Betrag AdBlue", "12,50");
    await absenden(el);
    expect(schreibt(aufrufe)).toHaveLength(1);
    expect(werteVon(aufrufe).betrag_cent).toBe(6000);
    expect(gesendet(aufrufe)[0].adblue ?? werteVon(aufrufe).adblue).toEqual({ menge_ml: 5000, betrag_cent: 1250 });
  });

  it("der AdBlue-Betrag bleibt bei Fremdwährung in Euro", async () => {
    const { el, aufrufe } = await bereit({ fahrzeuge: [diesel()] });
    await fuelle(el, { km: "5000", liter: "40" });
    setze(el, "Währung", fremd.waehrung);
    await ruhe(4);
    setze(el, "Preis je Liter", "37,5");
    setze(el, "Kurs", "0,0402");
    umschalten(schalter(el, "AdBlue mitgetankt"));
    await ruhe(4);
    setze(el, "Menge AdBlue", "5");
    setze(el, "Betrag AdBlue", "12,50");
    await absenden(el);
    const adblue = gesendet(aufrufe)[0].adblue ?? werteVon(aufrufe).adblue;
    expect(adblue).toEqual({ menge_ml: 5000, betrag_cent: 1250 });
  });

  it.each([
    ["Menge AdBlue", ""],
    ["Menge AdBlue", "0"],
    ["Betrag AdBlue", ""],
    ["Betrag AdBlue", "-1"],
  ])("%s = %j ist ungültig", async (name, eingabe) => {
    const { el, aufrufe } = await bereit({ fahrzeuge: [diesel()] });
    await fuelle(el, GUELTIG);
    umschalten(schalter(el, "AdBlue mitgetankt"));
    await ruhe(4);
    setze(el, "Menge AdBlue", "5");
    setze(el, "Betrag AdBlue", "12,50");
    setze(el, name, eingabe);
    await absenden(el);
    expect(gesendet(aufrufe)).toHaveLength(0);
    expect(ungueltig(el).includes(feld(el, name))).toBe(true);
  });

  it("ausgeschaltet wird kein adblue gesendet", async () => {
    const { el, aufrufe } = await bereit({ fahrzeuge: [diesel()] });
    await fuelle(el, GUELTIG);
    await absenden(el);
    expect(alsText(gesendet(aufrufe))).not.toContain("adblue");
  });
});

describe("Bleibendes Verhalten aus AP7a", () => {
  const GUELTIG = { km: "5000", liter: "40", preis: "60" };

  it("prüft alle Felder auf einmal und setzt den Fokus auf das erste fehlerhafte", async () => {
    const { el, aufrufe } = await bereit();
    await absenden(el);
    const fehler = ungueltig(el);
    for (const n of ["Kilometerstand", "Menge", "Gesamtpreis"]) {
      expect(fehler.includes(feld(el, n)), n).toBe(true);
      expect(fehlertext(feld(el, n)).length).toBeGreaterThan(0);
    }
    expect(tiefsterFokus()).toBe(feld(el, "Kilometerstand"));
    expect(schreibt(aufrufe)).toEqual([]);
  });

  it("sendet die Standardwerte in der Zone von Home Assistant", async () => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, { km: "54321", liter: "42,10", preis: "61,45" });
    await absenden(el);
    expect(werteVon(aufrufe)).toMatchObject({
      fahrzeug_id: "f1",
      zeitpunkt: "2026-12-15T18:30:00+01:00",
      km: 54321,
      menge_ml: 42100,
      betrag_cent: 6145,
      voll: 1,
      kraftstoffsorte: "Super E10",
      land: "DE",
      waehrung: "EUR",
    });
    expect(alsText(schreibt(aufrufe))).not.toMatch(/status|regel_id|regel_faellig_am/);
  });

  it("wiederholtes Tippen sendet genau einen Befehl", async () => {
    const wartend = aufschiebbar();
    const { el, aufrufe } = await bereit({ antworten: { tankung_speichern: () => wartend.versprechen } });
    await fuelle(el, GUELTIG);
    for (let i = 0; i < 3; i += 1) speichernTaste(el).click();
    await ruhe(4);
    wartend.aufloesen({ id: "neu" });
    await ruhe(6);
    expect(gesendet(aufrufe)).toHaveLength(1);
  });

  it("Eingaben bleiben nach einem Serverfehler erhalten", async () => {
    const { el } = await bereit({ antworten: { tankung_speichern: wirfFehler("ungueltige_daten") } });
    await fuelle(el, GUELTIG);
    setze(el, "Kommentar", "Notiz");
    await absenden(el);
    expect(wert(el, "Kilometerstand")).toBe("5000");
    expect(wert(el, "Menge")).toBe("40");
    expect(wert(el, "Kommentar")).toBe("Notiz");
  });

  it("Eingaben überstehen einen Sprachwechsel", async () => {
    const { el, hass } = await bereit();
    await fuelle(el, GUELTIG);
    el.hass = { ...hass, language: "en" };
    await ruhe(6);
    expect(suche(el, "input").some((i) => i.value === "5000")).toBe(true);
  });

  it("Erfassen wählt bei mehreren Fahrzeugen keines vor und sendet dann nichts", async () => {
    const { el, aufrufe } = await bereit({ fahrzeuge: [benziner(1), benziner(2)] });
    await fuelle(el, GUELTIG);
    await absenden(el);
    expect(gesendet(aufrufe)).toHaveLength(0);
    knopf(el, "Testwagen 2").click();
    await ruhe(4);
    await absenden(el);
    expect(werteVon(aufrufe).fahrzeug_id).toBe("f2");
  });

  it("erfolgreiches Speichern leert das Formular", async () => {
    const { el } = await bereit();
    await fuelle(el, GUELTIG);
    await absenden(el);
    expect(wert(el, "Kilometerstand")).toBe("");
    expect(istAn(schalter(el, "Vollgetankt"))).toBe(true);
  });
});
