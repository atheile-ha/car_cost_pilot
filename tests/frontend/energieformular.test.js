// Das gemeinsame Formular für Tankung, Ladevorgang und AdBlue. Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import {
  TANKEN, alleElemente, ansichtOeffnen, benziner, feld, fehlertext, istAn, knopf, ruhe, schalter, setze, suche,
  tankung, text, uhr, uhrZurueck, umschalten, ungueltig,
} from "./hilfen-erfassung.js";
import { vorbereiten } from "./hilfen-ap7b.js";
import { aufraeumen, aufrufeVon } from "./hilfen.js";

const FAHRZEUGE = {
  benzin: {},
  gas: { kraftstoffart: "lpg" },
  hybrid_benzin: { antrieb: "hev" },
  diesel: { kraftstoffart: "diesel", kraftstoffsorte_standard: "Diesel" },
  hybrid_diesel: { antrieb: "hev", kraftstoffart: "diesel" },
  phev_benzin: { antrieb: "phev", akku_netto_wh: 12000 },
  phev_diesel: { antrieb: "phev", kraftstoffart: "diesel", akku_netto_wh: 12000 },
  elektro: { antrieb: "elektro", kraftstoffart: "strom", akku_netto_wh: 60000, tankvolumen_ml: null, kraftstoffsorte_standard: null },
};
const ARTEN = ["Tankung", "Ladevorgang", "AdBlue"];

beforeEach(() => {
  vorbereiten();
  window.history.pushState(null, "", TANKEN);
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const artKnoepfe = (el) =>
  suche(el, "button[aria-pressed], [role=radio], [role=tab]")
    .map((b) => b.textContent.trim())
    .filter((t) => ARTEN.includes(t));

async function oeffneForm(art, { fahrzeug = "benzin", tankungen = [], ladungen = [] } = {}) {
  const r = await ansichtOeffnen(TANKEN, {
    antworten: {
      fahrzeuge: { eintraege: [benziner(1, FAHRZEUGE[fahrzeug])] },
      tankungen: { eintraege: tankungen },
      ladungen: { eintraege: ladungen },
      tankung_speichern: { id: "n1" },
      ladung_speichern: { id: "n2" },
      adblue_speichern: { id: "n3" },
    },
    warteAuf: "Kilometerstand",
  });
  if (art && artKnoepfe(r.el).includes(art)) {
    knopf(r.el, art).click();
    await ruhe(6);
  }
  return r;
}

const ladung = (extra = {}) => ({
  id: "l1", fahrzeug_id: "f1", start: "2026-11-05T10:00:00+01:00", km: 2000, wh_gemessen: 20000, betrag_cent: 800,
  soc_vor: null, soc_nach: 100, erstellt_von: "u1", tags: [], ...extra,
});

const steuer = (el, name) => (name.startsWith("Voll") || name.startsWith("AdBlue mit") ? schalter(el, name) : feld(el, name));

/** Namen in der Reihenfolge, in der ihre Steuerelemente im Dokument stehen. */
function inReihenfolge(el, namen) {
  const alle = alleElemente(el);
  for (const n of namen) expect(steuer(el, n), n).toBeTruthy();
  return [...namen].sort((a, b) => alle.indexOf(steuer(el, a)) - alle.indexOf(steuer(el, b)));
}

const paar = (el, ...namen) => namen.map((n) => feld(el, n));

describe("Arten je Fahrzeug", () => {
  it.each([
    ["benzin", []],
    ["gas", []],
    ["hybrid_benzin", []],
    ["diesel", ["Tankung", "AdBlue"]],
    ["hybrid_diesel", ["Tankung", "AdBlue"]],
    ["phev_benzin", ["Tankung", "Ladevorgang"]],
    ["phev_diesel", ["Tankung", "Ladevorgang", "AdBlue"]],
    ["elektro", []],
  ])("test_p7_%s", async (fahrzeug, erwartet) => {
    const { el } = await oeffneForm(null, { fahrzeug });
    expect(artKnoepfe(el)).toEqual(erwartet);
    expect(feld(el, "Ladeart") !== undefined).toBe(fahrzeug === "elektro");
  });
});

describe("Feste Plätze", () => {
  const ENDE = ["Datum", "Uhrzeit"];
  it.each([
    ["Ladevorgang", "elektro", ["Kilometerstand", "Menge", "Preis je", "Gesamtpreis", "Ladeart", "Vollgeladen", "Ladestand vorher", "Ladestand nachher", ...ENDE]],
    ["Tankung", "diesel", ["Kilometerstand", "Menge", "Preis je", "Gesamtpreis", "Kraftstoffsorte", "Vollgetankt", "Bordcomputer", "AdBlue mitgetankt", ...ENDE]],
    ["AdBlue", "diesel", ["Kilometerstand", "Menge", "Gesamtpreis", ...ENDE, "Kommentar"]],
  ])("test_p7_Reihenfolge %s", async (art, fahrzeug, namen) => {
    const { el } = await oeffneForm(art, { fahrzeug });
    expect(inReihenfolge(el, namen)).toEqual(namen);
  });

  it("test_p7_AdBlue zeigt nur seine Felder", async () => {
    const { el } = await oeffneForm("AdBlue", { fahrzeug: "diesel" });
    for (const n of ["Preis je", "Kraftstoffsorte", "Bordcomputer", "Land", "Währung", "Ladeart"]) expect(feld(el, n), n).toBeUndefined();
    expect(schalter(el, "Vollgetankt")).toBeUndefined();
  });

  it("test_p7_Vollgetankt aus: Füllstände an die Stelle des Bordcomputers, Schalter bleibt, zweimal tippen stellt her", async () => {
    const { el } = await oeffneForm("Tankung");
    const s = schalter(el, "Vollgetankt");
    const davor = alleElemente(el).indexOf(s);
    umschalten(s);
    await ruhe(4);
    expect(schalter(el, "Vollgetankt")).toBe(s);
    expect(alleElemente(el).indexOf(s)).toBe(davor);
    expect(feld(el, "Bordcomputer")).toBeUndefined();
    const namen = ["Vollgetankt", "Füllstand vorher", "Füllstand nachher", "Datum"];
    expect(inReihenfolge(el, namen)).toEqual(namen);
    umschalten(s);
    await ruhe(4);
    expect(istAn(schalter(el, "Vollgetankt"))).toBe(true);
    expect(feld(el, "Bordcomputer")).toBeTruthy();
    expect(feld(el, "Füllstand vorher")).toBeUndefined();
  });

  it("test_p7_AdBlue mitgetankt: Menge und Betrag AdBlue vor Datum", async () => {
    const { el } = await oeffneForm("Tankung", { fahrzeug: "diesel" });
    umschalten(schalter(el, "AdBlue mitgetankt"));
    await ruhe(4);
    const namen = ["Bordcomputer", "Menge AdBlue", "Betrag AdBlue", "Datum"];
    expect(inReihenfolge(el, namen)).toEqual(namen);
  });
});

describe("Stand vorher und nachher", () => {
  it.each([
    ["Tankung", "benzin", "Vollgetankt", "Füllstand"],
    ["Ladevorgang", "elektro", null, "Ladestand"],
  ])("test_p7_%s: Prüfung beim Tippen, eine Fehlerzeile für beide Felder", async (art, fahrzeug, aus, name) => {
    const { el, aufrufe } = await oeffneForm(art, { fahrzeug });
    if (aus) {
      umschalten(schalter(el, aus));
      await ruhe(4);
    }
    setze(el, `${name} vorher`, "80");
    setze(el, `${name} nachher`, "20");
    await ruhe(4);
    const [vor, nach] = paar(el, `${name} vorher`, `${name} nachher`);
    expect([vor, nach].map((f) => f.getAttribute("aria-invalid"))).toEqual(["true", "true"]);
    const meldung = fehlertext(vor);
    expect(meldung).not.toBe("");
    expect(fehlertext(nach)).toBe(meldung);
    expect(text(el).split(meldung)).toHaveLength(2);
    setze(el, `${name} nachher`, "90");
    await ruhe(4);
    expect(ungueltig(el)).toEqual([]);
    expect(aufrufeVon(aufrufe, "tankung_speichern").concat(aufrufeVon(aufrufe, "ladung_speichern"))).toEqual([]);
  });
});

describe("Kilometerstand über Tankungen und Ladungen", () => {
  it.each([
    ["Ladevorgang", 3000, 2000, "3100", "100"],
    ["Ladevorgang", 3000, 2000, "500", "3.000"],
    ["Tankung", 1000, 2000, "2100", "100"],
    ["Tankung", 1000, 2000, "500", "2.000"],
  ])("test_p7_%s: Tankung %s km, Ladung %s km, Eingabe %s nennt %s", async (art, kmT, kmL, eingabe, erwartet) => {
    const { el } = await oeffneForm(art, {
      fahrzeug: "phev_benzin",
      tankungen: [tankung(1, { km: kmT, zeitpunkt: kmT > kmL ? "2026-11-10T10:00:00+01:00" : "2026-11-01T10:00:00+01:00" })],
      ladungen: [ladung({ km: kmL })],
    });
    setze(el, "Kilometerstand", eingabe);
    await ruhe(4);
    expect(fehlertext(feld(el, "Kilometerstand"))).toContain(`${erwartet} km`);
  });
});

async function ausfuellen(el, werte) {
  for (const [name, wert] of Object.entries(werte)) setze(el, name, wert);
  await ruhe(3);
}
const STROM = { Kilometerstand: "1500", Menge: "20", Gesamtpreis: "8" };
async function sichern(el) {
  const formular = suche(el, "ccp-tanken")[0];
  suche(formular, "button").find((b) => /speichern/i.test(b.textContent)).click();
  await ruhe(8);
}
const geschrieben = (aufrufe) => aufrufe.filter((a) => /(_speichern|_loeschen)$/.test(a.type));

describe("Speichern", () => {
  it.each([
    ["anfangs aus: kein Ladestand 100", false, undefined],
    ["an: Ladestand nachher 100", true, 100],
  ])("test_p7_Vollgeladen %s", async (_titel, an, soc) => {
    const { el, aufrufe } = await oeffneForm("Ladevorgang", { fahrzeug: "elektro" });
    expect(istAn(schalter(el, "Vollgeladen"))).toBe(false);
    if (an) umschalten(schalter(el, "Vollgeladen"));
    await ausfuellen(el, STROM);
    await sichern(el);
    const gesendet = geschrieben(aufrufe);
    expect(gesendet).toHaveLength(1);
    expect(gesendet[0].type).toBe("car_cost_pilot/ladung_speichern");
    expect(gesendet[0].werte.soc_nach).toBe(soc);
    expect(window.location.pathname).toBe("/car_cost_pilot/tankungen/f1");
  });

  it("test_p7_Tankung: danach Wechsel zu „Energie“ des Fahrzeugs", async () => {
    window.history.pushState(null, "", TANKEN);
    const { el } = await oeffneForm("Tankung");
    await ausfuellen(el, STROM);
    await sichern(el);
    expect(window.location.pathname).toBe("/car_cost_pilot/tankungen/f1");
  });

  it("test_p7_AdBlue sendet genau einen Befehl", async () => {
    const { el, aufrufe } = await oeffneForm("AdBlue", { fahrzeug: "diesel" });
    await ausfuellen(el, { Kilometerstand: "1500", Menge: "10", Gesamtpreis: "15" });
    await sichern(el);
    const gesendet = geschrieben(aufrufe);
    expect(gesendet.map((a) => a.type)).toEqual(["car_cost_pilot/adblue_speichern"]);
    expect(gesendet[0]).toMatchObject({ fahrzeug_id: "f1", km: 1500, menge_ml: 10000, betrag_cent: 1500 });
  });

  it("test_p7_AdBlue gespeichert: Meldung mit Verweis auf „Kosten“", async () => {
    const { el } = await oeffneForm("AdBlue", { fahrzeug: "diesel" });
    await ausfuellen(el, { Kilometerstand: "1500", Menge: "10", Gesamtpreis: "15" });
    await sichern(el);
    expect(text(el)).toContain("AdBlue gespeichert");
    const formular = suche(el, "ccp-tanken")[0];
    const verweis = suche(formular, "a, button").find((e) => e.textContent.trim().includes("Kosten"));
    expect(verweis, "Verweis auf Kosten").toBeTruthy();
    verweis.click();
    await ruhe(8);
    expect(window.location.pathname).toContain("/car_cost_pilot/kosten");
  });
});

describe("Ohne Fahrzeug", () => {
  it("test_p7_ohne_fahrzeug_steht_ein_hinweis_statt_des_formulars", async () => {
    const { el } = await ansichtOeffnen(TANKEN, { antworten: { fahrzeuge: { eintraege: [] } } });
    await ruhe(10);
    expect(text(el)).toContain("Kein Fahrzeug zum Tanken.");
    expect(feld(el, "Menge")).toBeUndefined();
  });
});
