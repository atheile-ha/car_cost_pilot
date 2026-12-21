// AP7b: Anforderungen aus AP7a C3, C5, C6 für Erfassen (ersetzt tanken.test.js und die luecken-Tests zum Tankformular).
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import fremd from "./fremdwaehrung.json";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE, ruhe, setzeRoute, suche, text, warte, wirfFehler, wirfOhneCode } from "./hilfen.js";
import {
  alsText,
  AUSWAHL,
  benziner,
  fehlertext,
  feld,
  fuelle,
  istAn,
  istGewaehlt,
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
  tippeUndVerlasse,
  waehle,
} from "./hilfen-erfassung.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const GUELTIG = { km: "5000", liter: "40", preis: "60" };

async function bereit({ fahrzeuge = [benziner(1)], antworten = {}, warteAuf = "Kilometerstand" } = {}) {
  return rahmen({ route: adr("tanken"), rechte: RECHTE.erfassen, fahrzeuge, antworten, warteAuf });
}
async function speichern(el) {
  knopf(el, "Tankung speichern").click();
  await ruhe(8);
}
async function sende(el, aufrufe, werte = GUELTIG) {
  await fuelle(el, werte);
  await speichern(el);
  return aufrufeVon(aufrufe, "tankung_speichern");
}
const werteVon = (aufrufe) => aufrufeVon(aufrufe, "tankung_speichern")[0].werte;
const sorte = (nr, extra = {}) => benziner(nr, extra);

describe("Fahrzeugwahl", () => {
  it("bietet nur reale, aktive Fahrzeuge mit Kraftstoff an und wählt das einzige vor", async () => {
    const fahrzeuge = [
      benziner(1),
      benziner(2, { typ: "szenario" }),
      benziner(3, { kraftstoffart: "strom", antrieb: "elektro" }),
      benziner(4, {}, { ende: "2025-01-01" }),
      benziner(5, {}, { beginn: "2027-01-01" }),
      benziner(6, { besitz: null }),
    ];
    const { el } = await bereit({ fahrzeuge });
    expect(istGewaehlt(knopf(el, "Testwagen 1"))).toBe(true);
    for (const nr of [2, 3, 4, 5, 6]) expect(knopf(el, `Testwagen ${nr}`), `Testwagen ${nr}`).toBeUndefined();
    expect(text(el)).not.toContain("Kein Fahrzeug zum Tanken.");
  });

  it("ohne passendes Fahrzeug erscheint der Hinweis ohne Formular", async () => {
    const { el } = await bereit({
      fahrzeuge: [benziner(1, { kraftstoffart: "strom", antrieb: "elektro" })],
      warteAuf: "Kein Fahrzeug zum Tanken.",
    });
    expect(feld(el, "Kilometerstand")).toBeUndefined();
  });

  it("bei mehreren Fahrzeugen gibt es keine Vorauswahl und keinen Befehl tankungen", async () => {
    const { el, aufrufe } = await bereit({ fahrzeuge: [benziner(1), benziner(2)], warteAuf: "Testwagen 2" });
    await ruhe(4);
    expect(istGewaehlt(knopf(el, "Testwagen 1"))).toBe(false);
    expect(istGewaehlt(knopf(el, "Testwagen 2"))).toBe(false);
    expect(aufrufeVon(aufrufe, "tankungen")).toEqual([]);
    knopf(el, "Testwagen 2").click();
    await ruhe(6);
    expect(aufrufeVon(aufrufe, "tankungen")).toEqual([{ type: "car_cost_pilot/tankungen", fahrzeug_id: "f2" }]);
    expect(istGewaehlt(knopf(el, "Testwagen 2"))).toBe(true);
  });

  it("lädt tankungen genau einmal für das einzige Fahrzeug", async () => {
    const { aufrufe } = await bereit();
    await ruhe(6);
    expect(aufrufeVon(aufrufe, "tankungen")).toEqual([{ type: "car_cost_pilot/tankungen", fahrzeug_id: "f1" }]);
  });

  it("ein Fehler beim Laden der Tankungen lässt das Formular nutzbar", async () => {
    const { el, aufrufe } = await bereit({ antworten: { tankungen: wirfFehler("unknown_error") } });
    await ruhe(6);
    expect(await sende(el, aufrufe)).toHaveLength(1);
  });

  it("eine späte Antwort nach dem Fahrzeugwechsel wird verworfen", async () => {
    const spaet = aufschiebbar();
    const { el } = await bereit({
      fahrzeuge: [benziner(1), benziner(2)],
      antworten: { tankungen: (n) => (n.fahrzeug_id === "f1" ? spaet.versprechen : { eintraege: [] }) },
      warteAuf: "Testwagen 2",
    });
    knopf(el, "Testwagen 1").click();
    await ruhe(3);
    knopf(el, "Testwagen 2").click();
    await ruhe(6);
    spaet.aufloesen({ eintraege: [tankung(1, { km: 9000 })] });
    await ruhe(6);
    setze(el, "Kilometerstand", "100");
    await ruhe(3);
    const mit = text(el);
    setze(el, "Kilometerstand", "99999");
    await ruhe(3);
    expect(text(el)).toBe(mit);
  });
});

describe("Prüfung beim Speichern", () => {
  it("der Fokus geht auf das erste fehlerhafte Feld, nicht auf das erste Feld", async () => {
    const { el } = await bereit();
    await fuelle(el, { km: "5000" });
    await speichern(el);
    expect(tiefsterFokus()).toBe(feld(el, "Menge"));
  });

  it("meldet für jedes fehlerhafte Feld einen Fehlertext", async () => {
    const { el } = await bereit();
    await speichern(el);
    for (const name of ["Kilometerstand", "Menge", "Gesamtpreis"]) {
      expect(feld(el, name).getAttribute("aria-invalid"), name).toBe("true");
      expect(fehlertext(feld(el, name)).length, name).toBeGreaterThan(0);
    }
  });

  it.each([
    ["Kilometerstand", "", true],
    ["Kilometerstand", "abc", true],
    ["Kilometerstand", "10000000", true],
    ["Kilometerstand", "12,5", true],
    ["Kilometerstand", "-1", true],
    ["Kilometerstand", "0", false],
    ["Kilometerstand", "9999999", false],
    ["Menge", "", true],
    ["Menge", "0", true],
    ["Menge", "0,00", true],
    ["Menge", "1000", true],
    ["Menge", "abc", true],
    ["Menge", "42,1234", true],
    ["Menge", "0,001", false],
    ["Menge", "999,999", false],
    ["Menge", "42.10", false],
    ["Gesamtpreis", "", true],
    ["Gesamtpreis", "-1", true],
    ["Gesamtpreis", "100000", true],
    ["Gesamtpreis", "99999,995", true],
    ["Gesamtpreis", "abc", true],
    ["Gesamtpreis", "61.45", false],
  ])("%s = %j ist ungültig: %s", async (name, wert, falsch) => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, GUELTIG);
    setze(el, name, wert);
    await speichern(el);
    expect(ungueltig(el).includes(feld(el, name))).toBe(falsch);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(falsch ? 0 : 1);
  });

  it.each([
    ["18:40", true],
    ["18:41", false],
  ])("Uhrzeit %s: gültig=%s (Grenze 10 Minuten nach jetzt)", async (uhrzeit, gueltig) => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, GUELTIG);
    setze(el, "Datum", "2026-12-15");
    setze(el, "Uhrzeit", uhrzeit);
    await speichern(el);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(gueltig ? 1 : 0);
    if (!gueltig) expect(ungueltig(el).length).toBeGreaterThan(0);
  });

  it.each([
    ["2027-03-28", "02:30"],
    ["", "10:00"],
    ["2026-12-15", ""],
  ])("Datum %j, Uhrzeit %j ist ungültig", async (datum, uhrzeit) => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, GUELTIG);
    setze(el, "Datum", datum);
    setze(el, "Uhrzeit", uhrzeit);
    await speichern(el);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
    expect(ungueltig(el).length).toBeGreaterThan(0);
  });
});

describe("Gesendete Werte", () => {
  it("EUR sendet keinen Originalbetrag und keinen Kurs", async () => {
    const { el, aufrufe } = await bereit();
    await sende(el, aufrufe);
    const w = werteVon(aufrufe);
    expect(w.original_betrag_cent ?? null).toBeNull();
    expect(w.kurs_eur ?? null).toBeNull();
  });

  it("Vollgetankt ist standardmäßig an und lässt sich abschalten", async () => {
    const { el, aufrufe } = await bereit();
    expect(istAn(schalter(el, "Vollgetankt"))).toBe(true);
    umschalten(schalter(el, "Vollgetankt"));
    await ruhe(3);
    await sende(el, aufrufe);
    expect(werteVon(aufrufe).voll).toBe(0);
  });

  it.each(["0", "100000"])("führt Preis je Liter ohne Menge, ist der Wert %s als Preis je Liter ungültig", async (je) => {
    const { el, aufrufe } = await bereit();
    setze(el, "Kilometerstand", "5000");
    setze(el, "Preis je Liter", je);
    await speichern(el);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
    expect(ungueltig(el).includes(feld(el, "Preis je Liter"))).toBe(true);
  });

  it("Bordcomputer wird als Text mit Punkt gesendet", async () => {
    const { el, aufrufe } = await bereit();
    setze(el, "Bordcomputer", "7,5");
    await sende(el, aufrufe);
    expect(werteVon(aufrufe).anzeige_verbrauch).toBe("7.5");
  });

  it("Bordcomputer mit drei Nachkommastellen ist ungültig", async () => {
    const { el, aufrufe } = await bereit();
    setze(el, "Bordcomputer", "7,123");
    await sende(el, aufrufe);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
    expect(ungueltig(el).includes(feld(el, "Bordcomputer"))).toBe(true);
  });

  it("Land lässt sich über den Code in Kleinschreibung wählen", async () => {
    const { el, aufrufe } = await bereit();
    await waehle(el, "Land", "at");
    await sende(el, aufrufe);
    expect(werteVon(aufrufe).land).toBe("AT");
  });

  it.each([
    ["Land", "D"],
    ["Land", "DEU"],
    ["Land", "1A"],
    ["Währung", "EU"],
    ["Währung", "EURO"],
  ])("%s = %j passt nicht zur Liste: Hinweis, der Text wird nie gesendet", async (name, wert) => {
    const { el, aufrufe } = await bereit();
    await tippeUndVerlasse(el, name, wert);
    expect(text(el)).toContain("Bitte aus der Liste wählen");
    await sende(el, aufrufe);
    for (const a of aufrufeVon(aufrufe, "tankung_speichern")) {
      expect([a.werte.land, a.werte.waehrung]).not.toContain(wert);
    }
  });

  it("Merker senden ihre Kennungen", async () => {
    const { el, aufrufe } = await bereit();
    for (const name of ["Anzeige geschätzt", "km geschätzt", "Tankinhalt geschätzt", "Bordcomputer zurückgesetzt"]) {
      const s = schalter(el, name);
      expect(s, name).toBeTruthy();
      umschalten(s);
    }
    await ruhe(3);
    await sende(el, aufrufe);
    expect([...werteVon(aufrufe).merker].sort()).toEqual(
      ["anzeige_geschaetzt", "km_geschaetzt", "reset", "tankinhalt_geschaetzt"].sort(),
    );
  });

  it("Tags aus der Liste lassen sich mehrfach wählen", async () => {
    const { el, aufrufe } = await bereit();
    for (const name of AUSWAHL.tags) await waehle(el, "Tags", name);
    await sende(el, aufrufe);
    expect([...werteVon(aufrufe).tags].sort()).toEqual([...AUSWAHL.tags].sort());
  });

  it.each([
    [2000, true],
    [2001, false],
  ])("Kommentar mit %i Zeichen: gültig=%s", async (laenge, gueltig) => {
    const { el, aufrufe } = await bereit();
    setze(el, "Kommentar", "k".repeat(laenge));
    await sende(el, aufrufe);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(gueltig ? 1 : 0);
    if (!gueltig) expect(sichtbarOhneAufklappen(feld(el, "Kommentar"))).toBe(true);
  });
});

describe("Fremdwährung (Gesamtpreis in der Fremdwährung)", () => {
  const original = (fremd.original_betrag_cent / 100).toFixed(2).replace(".", ",");
  const kurs = fremd.kurs_eur.replace(".", ",");

  async function mitFremd(betragText = original, kursText = kurs) {
    const r = await bereit();
    await fuelle(r.el, { km: "5000", liter: "40" });
    await waehle(r.el, "Land", fremd.land);
    await waehle(r.el, "Währung", fremd.waehrung.toLowerCase());
    await ruhe(4);
    setze(r.el, "Gesamtpreis", betragText);
    setze(r.el, "Kurs", kursText);
    await ruhe(4);
    return r;
  }

  it("der Kurs erscheint nur bei anderer Währung", async () => {
    const { el } = await bereit();
    expect(feld(el, "Kurs")).toBeUndefined();
    await waehle(el, "Währung", "CZK");
    await ruhe(4);
    expect(feld(el, "Kurs")).toBeTruthy();
  });

  it("sendet die Werte aus der Testdatei und rechnet den Betrag in Euro selbst", async () => {
    const { el, aufrufe } = await mitFremd();
    expect(text(el)).toContain("60,30");
    await speichern(el);
    expect(werteVon(aufrufe)).toMatchObject({
      land: fremd.land,
      waehrung: fremd.waehrung,
      original_betrag_cent: fremd.original_betrag_cent,
      kurs_eur: fremd.kurs_eur,
      betrag_cent: fremd.betrag_cent,
    });
  });

  it("kaufmännisch gerundet: 1,01 x 0,5 = 51 Cent", async () => {
    const { el, aufrufe } = await mitFremd("1,01", "0,5");
    await speichern(el);
    expect(werteVon(aufrufe).betrag_cent).toBe(51);
  });

  it.each([
    ["", "0,0402"],
    ["1500,00", ""],
    ["1500,00", "abc"],
    ["1500,123", "0,0402"],
    ["1500,00", "0,1234567"],
  ])("Betrag %j mit Kurs %j ist ungültig", async (betrag, k) => {
    const { el, aufrufe } = await mitFremd(betrag, k);
    await speichern(el);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
    expect(ungueltig(el).length).toBeGreaterThan(0);
  });

  it("zurück auf EUR gilt der eingegebene Betrag und es gibt keine Fremdwerte", async () => {
    const { el, aufrufe } = await mitFremd();
    await waehle(el, "Währung", "EUR");
    await ruhe(4);
    setze(el, "Gesamtpreis", "60");
    await speichern(el);
    const w = werteVon(aufrufe);
    expect(w.betrag_cent).toBe(6000);
    expect(w.original_betrag_cent ?? null).toBeNull();
    expect(w.kurs_eur ?? null).toBeNull();
  });
});

describe("Profil der Pflichtfelder", () => {
  it.each([
    ["kommentar", "Kommentar", {}],
    ["anzeige_verbrauch", "Bordcomputer", {}],
    ["kraftstoffsorte", "Kraftstoffsorte", { kraftstoffsorte_standard: null }],
    ["tags", "Tags", {}],
  ])("Pflichtfeld %s ist sichtbar, gekennzeichnet und wird geprüft", async (schluessel, name, extra) => {
    const fz = benziner(1, { ...extra, pflichtfelder: { tankung: [schluessel] } });
    const { el, aufrufe } = await bereit({ fahrzeuge: [fz] });
    const ctrl = feld(el, name);
    expect(ctrl, name).toBeTruthy();
    expect(sichtbarOhneAufklappen(ctrl)).toBe(true);
    if (ctrl.localName !== "fieldset") expect(istPflicht(ctrl)).toBe(true);
    await fuelle(el, GUELTIG);
    await speichern(el);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
    expect(ungueltig(el).length).toBeGreaterThan(0);
  });

  it("ohne Profil und ohne Pflichtfelder lässt sich nur mit den Grundangaben speichern", async () => {
    const fz = benziner(1);
    delete fz.pflichtfelder;
    const { el, aufrufe } = await bereit({ fahrzeuge: [fz] });
    expect(await sende(el, aufrufe)).toHaveLength(1);
  });

  it("Land, Währung und Merker liegen im aufklappbaren Bereich", async () => {
    const { el } = await bereit();
    const details = suche(el, "details");
    expect(details[0].querySelector("summary").textContent).toContain("Land, Währung, Tags, Kommentar");
    expect(sichtbarOhneAufklappen(feld(el, "Land"))).toBe(false);
    for (const n of ["Kilometerstand", "Menge", "Gesamtpreis"]) expect(sichtbarOhneAufklappen(feld(el, n)), n).toBe(true);
    expect(sichtbarOhneAufklappen(schalter(el, "Vollgetankt"))).toBe(true);
  });

  it("ein Fehler im aufklappbaren Bereich klappt ihn auf", async () => {
    const { el } = await bereit();
    await fuelle(el, GUELTIG);
    setze(el, "Kommentar", "k".repeat(2001));
    await speichern(el);
    expect(suche(el, "details")[0].open).toBe(true);
  });
});

describe("Kraftstoffsorte beim Fahrzeugwechsel", () => {
  it("ist mit der Standardsorte des Fahrzeugs vorbelegt, auch wenn sie nicht in der Liste steht", async () => {
    const fz = benziner(1, { kraftstoffsorte_standard: "Altsorte" });
    const { el, aufrufe } = await bereit({ fahrzeuge: [fz] });
    expect(feld(el, "Kraftstoffsorte").value).toBe("Altsorte");
    await sende(el, aufrufe);
    expect(werteVon(aufrufe).kraftstoffsorte).toBe("Altsorte");
  });

  it("ein Fahrzeugwechsel setzt die Sorte neu, solange sie nicht von Hand geändert wurde", async () => {
    const fahrzeuge = [benziner(1), benziner(2, { kraftstoffsorte_standard: "Super E5" })];
    const { el } = await bereit({ fahrzeuge, warteAuf: "Testwagen 2" });
    knopf(el, "Testwagen 1").click();
    await ruhe(5);
    expect(feld(el, "Kraftstoffsorte").value).toBe("Super E10");
    knopf(el, "Testwagen 2").click();
    await ruhe(5);
    expect(feld(el, "Kraftstoffsorte").value).toBe("Super E5");
  });

  it("eine von Hand gewählte Sorte bleibt beim Fahrzeugwechsel", async () => {
    const fahrzeuge = [benziner(1), benziner(2, { kraftstoffsorte_standard: "Super E5" }), benziner(3)];
    const { el } = await bereit({ fahrzeuge, warteAuf: "Testwagen 3" });
    knopf(el, "Testwagen 1").click();
    await ruhe(5);
    setze(el, "Kraftstoffsorte", "Super E5");
    await ruhe(3);
    knopf(el, "Testwagen 3").click();
    await ruhe(5);
    expect(feld(el, "Kraftstoffsorte").value).toBe("Super E5");
  });

  it("Fahrzeugwechsel behält die übrigen Eingaben", async () => {
    const { el } = await bereit({ fahrzeuge: [benziner(1), benziner(2)], warteAuf: "Testwagen 2" });
    knopf(el, "Testwagen 1").click();
    await ruhe(5);
    await fuelle(el, GUELTIG);
    knopf(el, "Testwagen 2").click();
    await ruhe(5);
    expect(feld(el, "Kilometerstand").value).toBe("5000");
    expect(feld(el, "Menge").value).toBe("40");
    expect(feld(el, "Gesamtpreis").value).toBe("60");
  });
});

describe("Hinweise sperren das Speichern nie", () => {
  const nachbarn = {
    tankungen: {
      eintraege: [
        tankung(1, { km: 1000, zeitpunkt: "2026-11-01T10:00:00+01:00" }),
        tankung(2, { km: 2000, zeitpunkt: "2026-11-10T10:00:00+01:00" }),
      ],
    },
  };
  async function textMit(el, werte) {
    await fuelle(el, werte);
    await ruhe(3);
    return text(el);
  }

  it("Kilometerstand unter dem der vorherigen Tankung zeigt einen Hinweis", async () => {
    const { el } = await bereit({ antworten: nachbarn });
    await ruhe(6);
    const niedrig = await textMit(el, { km: "1500" });
    const passend = await textMit(el, { km: "2500" });
    expect(niedrig).not.toBe(passend);
    expect(niedrig).not.toContain("km seit der letzten Tankung");
    expect(passend).toContain("500 km seit der letzten Tankung");
    expect(await textMit(el, { km: "2600" })).toContain("600 km seit der letzten Tankung");
  });

  it("liegen zwei Tankungen nach dem Zeitpunkt, gilt die nächste für den Hinweis", async () => {
    const { el } = await bereit({
      antworten: {
        tankungen: {
          eintraege: [
            ...nachbarn.tankungen.eintraege,
            tankung(3, { km: 3000, zeitpunkt: "2026-11-20T10:00:00+01:00" }),
          ],
        },
      },
    });
    await ruhe(6);
    setze(el, "Datum", "2026-10-01");
    setze(el, "Uhrzeit", "12:00");
    const zu_hoch = await textMit(el, { km: "1500" });
    const passend = await textMit(el, { km: "900" });
    expect(zu_hoch).not.toBe(passend);
  });

  it("Kilometerstand über dem der nächsten Tankung zeigt einen Hinweis (nach Zeitpunkt)", async () => {
    const { el } = await bereit({ antworten: nachbarn });
    await ruhe(6);
    setze(el, "Datum", "2026-11-05");
    setze(el, "Uhrzeit", "12:00");
    const passend = await textMit(el, { km: "1500" });
    expect(await textMit(el, { km: "2500" })).not.toBe(passend);
    expect(await textMit(el, { km: "500" })).not.toBe(passend);
  });

  it("mehr Liter als das Tankvolumen zeigen einen Hinweis", async () => {
    const { el } = await bereit();
    const passend = await textMit(el, { liter: "40" });
    expect(await textMit(el, { liter: "60" })).not.toBe(passend);
  });

  it("trotz aller Hinweise wird gespeichert", async () => {
    const { el, aufrufe } = await bereit({ antworten: nachbarn });
    await ruhe(6);
    expect(await sende(el, aufrufe, { km: "500", liter: "60", preis: "1" })).toHaveLength(1);
  });
});

describe("Erfolg", () => {
  it("zeigt eine Bestätigung mit Litern, Betrag und km, leert das Formular und behält das Fahrzeug", async () => {
    const { el, aufrufe } = await bereit({ antworten: { tankung_speichern: { id: "t99" } } });
    await sende(el, aufrufe, { km: "54321", liter: "42,10", preis: "61,45" });
    const status = suche(el, '[role="status"]');
    expect(status).toHaveLength(1);
    const meldung = text(status[0]);
    expect(meldung).toMatch(/42,1/);
    expect(meldung).toMatch(/61,45/);
    expect(meldung).toMatch(/54\.?321/);
    for (const n of ["Kilometerstand", "Menge", "Gesamtpreis"]) expect(feld(el, n).value).toBe("");
    expect(istGewaehlt(knopf(el, "Testwagen 1"))).toBe(true);
  });

  it("mehrfaches Tippen sendet genau einen Befehl und sperrt die Schaltfläche", async () => {
    const offen = aufschiebbar();
    const { el, aufrufe } = await bereit({ antworten: { tankung_speichern: () => offen.versprechen } });
    await fuelle(el, GUELTIG);
    const taste = knopf(el, "Tankung speichern");
    taste.click();
    taste.click();
    taste.click();
    await ruhe(4);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(1);
    expect(knopf(el, "Tankung speichern").disabled).toBe(true);
    offen.aufloesen({ id: "t1" });
    await ruhe(6);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(1);
  });
});

describe("Eingaben bleiben erhalten", () => {
  async function nachFehler(fehler) {
    const r = await bereit({ antworten: { tankung_speichern: fehler } });
    await sende(r.el, r.aufrufe, { km: "5000", liter: "40,5", preis: "60" });
    return r;
  }

  it.each([
    ["Serverfehler", wirfFehler("invalid_format")],
    ["Sicherungspause", wirfFehler("sicherung_laeuft")],
    ["Verbindungsfehler ohne Code", wirfOhneCode()],
    ["fehlende Berechtigung", wirfFehler("unauthorized")],
  ])("%s: Eingaben bleiben, ein Fehler wird gezeigt", async (_n, fehler) => {
    const { el } = await nachFehler(fehler);
    expect(feld(el, "Kilometerstand").value).toBe("5000");
    expect(feld(el, "Menge").value).toBe("40,5");
    expect(feld(el, "Gesamtpreis").value).toBe("60");
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
  });

  it("nach Verbindungsverlust steht der Hinweis auf die unklare Speicherung", async () => {
    const { el } = await nachFehler(wirfOhneCode());
    expect(text(el)).toContain("Es ist unklar, ob die Tankung gespeichert wurde.");
  });

  async function veraendern(aktion) {
    const r = await bereit();
    await fuelle(r.el, { km: "5000", liter: "40,5", preis: "60" });
    await aktion(r);
    return r;
  }

  it("neues hass-Objekt", async () => {
    const { el } = await veraendern(({ hass, el: e }) => {
      e.hass = { ...hass };
    });
    expect(feld(el, "Kilometerstand").value).toBe("5000");
  });

  it("Wechsel von narrow", async () => {
    const { el } = await veraendern(({ el: e }) => {
      e.narrow = true;
    });
    await ruhe(4);
    expect(feld(el, "Kilometerstand").value).toBe("5000");
  });

  it("Entfernen und Wiedereinsetzen desselben Elements", async () => {
    const { el } = await veraendern(({ el: e }) => {
      e.remove();
      document.body.appendChild(e);
    });
    await ruhe(6);
    expect(feld(el, "Kilometerstand").value).toBe("5000");
  });

  it("Wechsel der Ansicht verwirft die Eingaben", async () => {
    const { el } = await veraendern(({ el: e }) => setzeRoute(e, adr("fahrzeuge")));
    await ruhe(4);
    setzeRoute(el, adr("tanken"));
    await warte(el, (t) => t.includes("Kilometerstand"));
    expect(feld(el, "Kilometerstand").value).toBe("");
  });

  it("ein anderer Benutzer verwirft die Eingaben", async () => {
    const { el } = await veraendern(({ hass, el: e }) => {
      e.hass = { ...hass, user: { id: "u2", is_admin: false } };
    });
    await ruhe(8);
    expect(feld(el, "Kilometerstand")?.value ?? "").toBe("");
  });
});

describe("Weitere Fälle der Prüfung", () => {
  const gueltig = (c) => c.getAttribute("aria-invalid") !== "true";

  it("der Fehler eines Feldes verschwindet, sobald es geändert wird", async () => {
    const { el, aufrufe } = await bereit();
    await speichern(el);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
    expect(gueltig(feld(el, "Kilometerstand"))).toBe(false);
    setze(el, "Kilometerstand", "5000");
    await ruhe(3);
    expect(gueltig(feld(el, "Kilometerstand"))).toBe(true);
    expect(gueltig(feld(el, "Menge"))).toBe(false);
  });

  it("eine Fremdwährungssumme über dem Höchstbetrag wird als Kursfehler abgelehnt", async () => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, { km: "5000", liter: "40" });
    await waehle(el, "Währung", "CHF");
    await ruhe(4);
    setze(el, "Gesamtpreis", "1000,00");
    setze(el, "Kurs", "1000");
    await speichern(el);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
    expect(gueltig(feld(el, "Kurs"))).toBe(false);
  });

  it("eine Pflicht-Kraftstoffsorte darf nicht leer bleiben", async () => {
    const fz = benziner(1, {
      kraftstoffsorte_standard: "",
      pflichtfelder: { tankung: ["kraftstoffsorte"], kostenposten: [], wartung: [] },
    });
    const { el, aufrufe } = await bereit({ fahrzeuge: [fz] });
    await fuelle(el, GUELTIG);
    await speichern(el);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
    expect(gueltig(feld(el, "Kraftstoffsorte"))).toBe(false);
  });

  it.each([
    ["Land", ""],
    ["Land", "D1"],
    ["Währung", ""],
    ["Währung", "EU1"],
  ])("%s %j: das Feld meldet den Fehler und behält die letzte gültige Wahl", async (name, wert) => {
    const { el } = await bereit();
    await tippeUndVerlasse(el, name, wert);
    expect(gueltig(feld(el, name))).toBe(false);
    expect(text(el)).toContain("Bitte aus der Liste wählen");
  });

  it("Fehler ohne Text des Servers zeigt den allgemeinen Hinweis", async () => {
    const { el } = await bereit({ antworten: { tankung_speichern: { __fehler: { code: "ungueltige_daten" } } } });
    await fuelle(el, GUELTIG);
    await speichern(el);
    expect(text(el)).toContain("Interner Fehler");
  });

  it("Absenden des Formulars über die Tastatur sendet nichts", async () => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, GUELTIG);
    const ereignis = new Event("submit", { bubbles: true, cancelable: true });
    suche(el, "form")[0].dispatchEvent(ereignis);
    await ruhe(4);
    expect(ereignis.defaultPrevented).toBe(true);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
  });

  it("die von Hand gewählte Kraftstoffsorte bleibt nach dem Speichern erhalten", async () => {
    const { el } = await bereit();
    await fuelle(el, GUELTIG);
    setze(el, "Kraftstoffsorte", "Super E5");
    await ruhe(3);
    await speichern(el);
    expect(feld(el, "Kraftstoffsorte").value).toBe("Super E5");
  });

  it("kommt mit einer Antwort ohne Einträge zurecht", async () => {
    const { el } = await bereit({ antworten: { tankungen: {} } });
    await ruhe(6);
    expect(text(el)).toContain("Kilometerstand");
  });

  it.each([
    ["Fehler beim Laden", () => wirfFehler("not_found")],
    ["Antwort ohne Einträge", () => ({})],
    ["leere Antwort", () => undefined],
  ])("Verbindung verloren und Prüfung schlägt fehl (%s): es wird erneut gesendet", async (_n, zweite) => {
    let ladungen = 0;
    let erstes = true;
    const { el, aufrufe } = await bereit({
      antworten: {
        tankungen: () => {
          ladungen += 1;
          return ladungen > 1 ? zweite() : { eintraege: [] };
        },
        tankung_speichern: () => {
          if (erstes) {
            erstes = false;
            return wirfOhneCode();
          }
          return { id: "t9" };
        },
      },
    });
    await ruhe(6);
    await fuelle(el, GUELTIG);
    await speichern(el);
    await speichern(el);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(2);
  });
});

describe("Wiederanzeige der Ansicht Tanken", () => {
  async function wiederEinhaengen(el) {
    const ansicht = suche(el, "ccp-tanken")[0];
    const eltern = ansicht.parentNode;
    ansicht.remove();
    eltern.appendChild(ansicht);
    await ruhe(10);
  }
  const zweitesMal = (zweite) => {
    let n = 0;
    return () => {
      n += 1;
      return { eintraege: n === 1 ? [benziner(1)] : zweite };
    };
  };

  it("behält das gewählte Fahrzeug, wenn es weiter vorhanden ist", async () => {
    const { el, aufrufe } = await bereit({ antworten: { fahrzeuge: zweitesMal([benziner(1), benziner(2)]) } });
    await wiederEinhaengen(el);
    expect(aufrufeVon(aufrufe, "fahrzeuge")).toHaveLength(2);
    expect(knopf(el, "Testwagen 1")).toBeTruthy();
  });

  it("verwirft die Wahl, wenn das Fahrzeug nicht mehr vorhanden ist", async () => {
    const { el } = await bereit({ antworten: { fahrzeuge: zweitesMal([benziner(2), benziner(3)]) } });
    await wiederEinhaengen(el);
    expect(feld(el, "Kilometerstand")).toBeUndefined();
    expect(knopf(el, "Testwagen 2")).toBeTruthy();
  });
});

describe("Verbindung beim Speichern verloren (J4)", () => {
  const ZEIT = "2026-12-15T18:30:00+01:00";
  const gespeichert = (extra = {}) =>
    tankung(7, { zeitpunkt: ZEIT, km: 5000, menge_ml: 40000, betrag_cent: 6000, ...extra });

  async function ablauf(zweiteAntwort) {
    let ladungen = 0;
    let erstesMal = true;
    const { el, aufrufe } = await bereit({
      antworten: {
        tankungen: () => {
          ladungen += 1;
          return { eintraege: ladungen > 1 ? zweiteAntwort : [] };
        },
        tankung_speichern: () => {
          if (erstesMal) {
            erstesMal = false;
            return wirfOhneCode();
          }
          return { id: "t8" };
        },
      },
    });
    await ruhe(6);
    await fuelle(el, GUELTIG);
    await speichern(el);
    await speichern(el);
    return { el, aufrufe };
  }
  const reihenfolge = (aufrufe) => aufrufe.map((a) => a.type.replace("car_cost_pilot/", ""));

  it("ein eigener gleicher Eintrag gilt als gespeichert und wird nicht erneut gesendet", async () => {
    const { aufrufe, el } = await ablauf([gespeichert()]);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(1);
    expect(aufrufeVon(aufrufe, "tankungen")).toHaveLength(2);
    expect(suche(el, '[role="status"]').length).toBeGreaterThan(0);
  });

  it("ohne passenden Eintrag wird genau einmal mehr gesendet, nach dem Neuladen", async () => {
    const { aufrufe } = await ablauf([]);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(2);
    const r = reihenfolge(aufrufe);
    expect(r.lastIndexOf("tankungen")).toBeLessThan(r.lastIndexOf("tankung_speichern"));
  });

  it.each([
    ["fremder Erfasser", { erstellt_von: "u2" }],
    ["anderer Kilometerstand", { km: 5001 }],
    ["anderer Betrag", { betrag_cent: 6001 }],
    ["andere Menge", { menge_ml: 40001 }],
    ["anderer Zeitpunkt", { zeitpunkt: "2026-12-15T18:29:00+01:00" }],
  ])("%s: wird erneut gesendet", async (_n, extra) => {
    const { aufrufe } = await ablauf([gespeichert(extra)]);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(2);
  });

  it("sendet nie status, regel_id oder regel_faellig_am", async () => {
    const { el, aufrufe } = await bereit();
    await sende(el, aufrufe);
    expect(alsText(schreibt(aufrufe))).not.toMatch(/status|regel_id|regel_faellig_am/);
  });
});
