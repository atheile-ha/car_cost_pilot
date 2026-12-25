/** @vitest-environment node */
// AP7c Teil B7, Pflichtprüfung 25: Sprachdateien, Sprachwahl, Mehrzahl, Formate. Schnittstelle siehe hilfen-ap7c-b.js.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { datum, betrag } from "../../custom_components/car_cost_pilot/frontend/format.js";
import * as deModul from "../../custom_components/car_cost_pilot/frontend/sprachen/de.js";
import * as enModul from "../../custom_components/car_cost_pilot/frontend/sprachen/en.js";
import { ladeSprache } from "../../custom_components/car_cost_pilot/frontend/sprachen/index.js";
import { setzeSprache, t, uebersetzer } from "../../custom_components/car_cost_pilot/frontend/texte.js";

const FRONTEND = fileURLToPath(new URL("../../custom_components/car_cost_pilot/frontend/", import.meta.url));

const tabelleVon = (modul) => modul.default ?? Object.values(modul).find((v) => v && typeof v === "object");
const de = tabelleVon(deModul);
const en = tabelleVon(enModul);

const platzhalter = (text) => [...String(text).matchAll(/\{([^}]+)\}/g)].map((m) => m[1]).sort();

/** Vergleicht Sprachtabellen mit der ersten: fehlende Schlüssel, überzählige, andere Platzhalter, leere Werte. */
function vergleiche(tabellen) {
  const probleme = [];
  const [bezugName, bezug] = Object.entries(tabellen)[0];
  for (const [name, tabelle] of Object.entries(tabellen)) {
    for (const [k, v] of Object.entries(tabelle)) {
      if (typeof v !== "string" || v.trim() === "") probleme.push(`${name}: leerer Wert ${k}`);
    }
    if (name === bezugName) continue;
    for (const k of Object.keys(bezug)) {
      if (!(k in tabelle)) probleme.push(`${name}: fehlt ${k}`);
      else if (platzhalter(bezug[k]).join() !== platzhalter(tabelle[k]).join()) probleme.push(`${name}: Platzhalter ${k}`);
    }
    for (const k of Object.keys(tabelle)) if (!(k in bezug)) probleme.push(`${name}: überzählig ${k}`);
  }
  return probleme;
}

function quelldateien(ordner) {
  const treffer = [];
  for (const eintrag of fs.readdirSync(ordner, { withFileTypes: true })) {
    const pfad = path.join(ordner, eintrag.name);
    if (eintrag.isDirectory()) {
      if (!["vendor", "sprachen"].includes(eintrag.name)) treffer.push(...quelldateien(pfad));
    } else if (eintrag.name.endsWith(".js")) treffer.push(pfad);
  }
  return treffer;
}

describe("P25 Sprachdateien", () => {
  it("P25 de und en haben dieselben Schlüssel und Platzhalter, keine leeren Werte", () => {
    expect(Object.keys(de).length).toBeGreaterThan(30);
    expect(vergleiche({ de, en })).toEqual([]);
  });

  it("P25 ein absichtlich entfernter englischer Text wird gemeldet", () => {
    const schluessel = Object.keys(en)[0];
    const kaputt = { ...en };
    delete kaputt[schluessel];
    expect(vergleiche({ de, en: kaputt })).toEqual([`en: fehlt ${schluessel}`]);
  });

  it("P25 ein abweichender Platzhalter und ein leerer Wert werden gemeldet", () => {
    const mit = Object.keys(de).find((k) => /\{[^}]+\}/.test(de[k]));
    expect(mit).toBeTruthy();
    const kaputt = { ...en, [mit]: en[mit].replace(/\{[^}]+\}/g, "{falsch}") };
    expect(vergleiche({ de, en: kaputt })).toEqual([`en: Platzhalter ${mit}`]);
    const leer = { ...en, [mit]: " " };
    expect(vergleiche({ de, en: leer }).some((p) => p.includes("leerer Wert"))).toBe(true);
  });

  it("P25 alle in den Komponenten benutzten Schlüssel gibt es in jeder Sprache", () => {
    const benutzt = new Set();
    for (const datei of quelldateien(FRONTEND)) {
      const inhalt = fs.readFileSync(datei, "utf8");
      for (const m of inhalt.matchAll(/(?<![\w.])t\(\s*["'`]([A-Za-z0-9_.-]+)["'`]/g)) benutzt.add(m[1]);
    }
    expect(benutzt.size).toBeGreaterThan(20);
    for (const [name, tabelle] of Object.entries({ de, en })) {
      const fehlend = [...benutzt].filter(
        (k) => !(k in tabelle) && !((`${k}.eins`) in tabelle && (`${k}.andere`) in tabelle),
      );
      expect(fehlend, name).toEqual([]);
    }
  });
});

describe("P25 Sprachwahl", () => {
  it.each([
    ["de", "de"],
    ["de-AT", "de"],
    ["en", "en"],
    ["en-GB", "en"],
    ["fr", "en"],
    [undefined, "en"],
    ["", "en"],
  ])("P25 hass.language %s ergibt %s", async (language, soll) => {
    const wahl = await ladeSprache(language);
    expect(wahl.code).toBe(soll);
    expect(Object.keys(wahl.tabelle).length).toBeGreaterThan(30);
  });

  it.each(["de_DE", "../de"])("P25 die unbrauchbare Angabe %s ergibt Englisch", async (language) => {
    const wahl = await ladeSprache(language);
    expect(wahl.code).toBe("en");
    expect(Object.keys(wahl.tabelle).length).toBeGreaterThan(30);
  });
});

describe("P25 Texte und Mehrzahl", () => {
  const tabelle = {
    gruss: "Hallo {name}, willkommen {name}",
    "fahrzeug.eins": "{n} Fahrzeug",
    "fahrzeug.andere": "{n} Fahrzeuge",
  };

  it("P25 Platzhalter werden ersetzt", () => {
    setzeSprache({ code: "de", tabelle });
    expect(t("gruss", { name: "Max" })).toBe("Hallo Max, willkommen Max");
  });

  it("P25 Mehrzahl folgt Intl.PluralRules der Sprache", () => {
    setzeSprache({ code: "de", tabelle });
    expect(t("fahrzeug", { n: 1 })).toBe("1 Fahrzeug");
    expect(t("fahrzeug", { n: 0 })).toBe("0 Fahrzeuge");
    expect(t("fahrzeug", { n: 2 })).toBe("2 Fahrzeuge");
    setzeSprache({ code: "en", tabelle: { "car.eins": "{n} car", "car.andere": "{n} cars" } });
    expect(t("car", { n: 1 })).toBe("1 car");
    expect(t("car", { n: 5 })).toBe("5 cars");
  });

  it("P25 ein vorhandener Schlüssel ergibt den Text der gewählten Sprache", async () => {
    const schluessel = Object.keys(de).find((k) => !/[{.]/.test(k) && !/\{/.test(de[k]) && de[k] !== en[k]);
    expect(schluessel).toBeTruthy();
    setzeSprache(await ladeSprache("de"));
    expect(t(schluessel)).toBe(de[schluessel]);
    setzeSprache(await ladeSprache("en-GB"));
    expect(t(schluessel)).toBe(en[schluessel]);
  });

  it("P25 der Übersetzer für die gewählte Sprache liefert ihre Texte", async () => {
    const schluessel = Object.keys(de).find((k) => !/[{.]/.test(k) && !/\{/.test(de[k]) && de[k] !== en[k]);
    setzeSprache(await ladeSprache("en-GB"));
    expect(uebersetzer("en")(schluessel)).toBe(en[schluessel]);
    expect(uebersetzer("de")(schluessel)).toBe(de[schluessel]);
    setzeSprache(await ladeSprache("de"));
    expect(uebersetzer("de")(schluessel)).toBe(de[schluessel]);
    expect(uebersetzer("en")(schluessel)).toBe(en[schluessel]);
  });
});

describe("P25 Formate folgen der Sprache", () => {
  it("P25 Betrag in Deutsch und Englisch", () => {
    expect(betrag(123456, "de")).toContain("1.234,56");
    expect(betrag(123456, "en")).toContain("1,234.56");
  });

  it("P25 Datum in Deutsch und Englisch", () => {
    expect(datum("2026-03-05", "de")).toContain("05.03.2026");
    expect(datum("2026-03-05", "en")).toContain("Mar 5, 2026");
  });
});
