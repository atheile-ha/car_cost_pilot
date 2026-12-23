// Fahrzeugübersicht und Detailansicht: Anlegen aus der Übersicht, laufender Vertrag, Kilometerangaben.
// Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RECHTE, aufraeumen, aufrufeVon, ruhe, suche, text } from "./hilfen.js";
import { feld, knopf, setze, uhr, uhrZurueck, waehle } from "./hilfen-erfassung.js";
import { sende, setzeSteuer, vorbereiten } from "./hilfen-ap7b.js";
import { benziner, detail, kachel, kennzahlen } from "./hilfen-fahrzeuge.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  aufraeumen();
  uhrZurueck();
});

/** Zahlen und Zwischenräume einheitlich, Datum ohne führende Nullen. */
const lesbar = (el) => text(el).replace(/\b0(\d)\./g, "$1.");

async function waehleAus(el, name, wahl) {
  const f = feld(el, name);
  if (f?.tagName === "SELECT") setzeSteuer(f, [...f.options].find((o) => o.textContent.trim() === wahl).value);
  else if (f && f.type !== "radio") await waehle(el, name, wahl);
  else knopf(el, wahl).click();
  await ruhe(6);
}

describe("Übersicht: Fahrzeug anlegen", () => {
  it.each([
    ["nur Erfassen", RECHTE.erfassen],
    ["Erfassen und Finanzdetails", RECHTE.beides],
  ])("test_p10 AB-57 %s: kein „+ Fahrzeug“", async (_n, rechte) => {
    const { el } = await kachel({ rechte, warteAuf: "Testwagen 1" });
    expect(knopf(el, "+ Fahrzeug")).toBeFalsy();
  });

  it("test_p10 AB-57 Admin legt an Ort und Stelle an; danach lädt die Übersicht neu", async () => {
    const { el, aufrufe } = await kachel({ warteAuf: "Testwagen 1", antworten: { fahrzeug_speichern: { id: "neu" } } });
    knopf(el, "+ Fahrzeug").click();
    await ruhe(8);
    expect(suche(el, "ccp-dialog").length).toBeGreaterThan(0);
    expect(feld(el, "Name")).toBeTruthy();
    expect(text(el)).toContain("Inaktive Fahrzeuge anzeigen");

    setze(el, "Name", "Probewagen");
    setze(el, "Hersteller", "Muster");
    setze(el, "Modell", "M1");
    await waehleAus(el, "Antrieb", "Verbrenner");
    await waehleAus(el, "Kraftstoffart", "Diesel");
    setze(el, "Tankvolumen", "50");
    const vorher = aufrufeVon(aufrufe, "fahrzeuge").length;
    knopf(el, "Speichern").click();
    await ruhe(20);
    expect(aufrufeVon(aufrufe, "fahrzeug_speichern")).toHaveLength(1);
    expect(aufrufeVon(aufrufe, "fahrzeuge").length).toBeGreaterThan(vorher);
  });
});

const LEASING = { art: "leasing_miete", rate_cent: 29900, kaufpreis_cent: null };
const ENDEWORTE = ["Geplante Rückgabe", "Geplantes Ende", "Zurückgegeben am", "Verkauft am"];

describe("Detailansicht: laufender Vertrag", () => {
  it.each([
    ["Leasing mit geplantem Ende", { ...LEASING, ende: "2028-09-30", ende_geplant: 1 }, "Geplante Rückgabe", "30.9.2028", true],
    ["beendetes Leasing", { ...LEASING, ende: "2026-06-30", ende_geplant: 0 }, "Zurückgegeben am", "30.6.2026", false],
    ["Kauf mit geplantem Ende", { ende: "2028-09-30", ende_geplant: 1 }, "Geplantes Ende", "30.9.2028", true],
    ["verkauftes Fahrzeug", { ende: "2026-06-30", ende_geplant: 0, verkaufspreis_cent: 900000 }, "Verkauft am", "30.6.2026", false],
  ])("test_p10 AB-86 %s", async (_n, besitz, wort, datum, inBesitz) => {
    const { el } = await detail({
      fahrzeuge: [benziner(1, {}, besitz)],
      k: kennzahlen("f1", { beendet: !inBesitz }),
      warteAuf: "Testwagen 1",
    });
    const t = lesbar(el);
    expect(t).toContain(wort);
    expect(t).toContain(datum);
    for (const anderes of ENDEWORTE.filter((w) => w !== wort)) expect(t, anderes).not.toContain(anderes);
    expect(t.includes("In Besitz")).toBe(inBesitz);
  });

  it.each([
    ["jahr", "15.000 km je Jahr", "in der Laufzeit"],
    ["laufzeit", "15.000 km in der Laufzeit", "km je Jahr"],
  ])("test_p10 AB-87 vereinbarte Laufleistung mit Bezug %s", async (bezug, erwartet, anderes) => {
    const besitz = { ...LEASING, ende: "2028-09-30", ende_geplant: 1, vereinbarte_laufleistung_km: 15000, laufleistung_bezug: bezug };
    const { el } = await detail({ fahrzeuge: [benziner(1, {}, besitz)], warteAuf: "Testwagen 1" });
    expect(text(el)).toContain(erwartet);
    expect(text(el)).not.toContain(anderes);
  });

  it("test_p10 AB-87 der Leasing-Hinweis nennt die fehlende Nachzahlung in Worten", async () => {
    const k = kennzahlen("f1", { hinweise: [{ code: "nachzahlung_nicht_berechnet", bezug_id: null }] });
    const { el } = await detail({ fahrzeuge: [benziner(1, {}, LEASING)], k, warteAuf: "Testwagen 1" });
    expect(text(el)).toContain("Ohne erwartete Nachzahlung für Mehr- oder Minderkilometer");
    expect(text(el)).not.toContain("nachzahlung_nicht_berechnet");
  });

  it("test_p10 Kilometer stehen ohne Nachkommastellen", async () => {
    const km = {
      km_beginn: 42000.4,
      km_aktuell: 62000.6,
      gefahren: 20000.2,
      fahrleistung_tag: 40.193,
      fahrleistung_monat: 1222.509,
      fahrleistung_jahr: 14670.104,
      prognose_ende: 98765.432,
    };
    const besitz = { ...LEASING, ende: "2028-09-30", ende_geplant: 1, vereinbarte_laufleistung_km: 45000, laufleistung_bezug: "laufzeit" };
    const { el } = await detail({ fahrzeuge: [benziner(1, {}, besitz)], k: kennzahlen("f1", { km }), warteAuf: "Testwagen 1" });
    const t = text(el);
    expect(t).toContain("14.670");
    expect(t.match(/\d,\d+ ?km\b/g) ?? []).toEqual([]);
  });
});
