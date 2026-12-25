// AP7c Teil B4, Pflichtprüfung 12: Werteachse und Punktmarken. Schnittstelle siehe hilfen-ap7c-b.js.
import { describe, expect, it } from "vitest";
import { punktmodus, werteachse } from "../../custom_components/car_cost_pilot/frontend/bausteine/diagramm.js";
import { istSchoenerSchritt, werteMarken, zufall } from "./hilfen-ap7c-b.js";

const achse = (min, max, hoehe, art) => werteMarken(werteachse(min, max, hoehe, art));
const schrittVon = (marken) => marken[1] - marken[0];
const nachkomma = (zahl) => {
  const text = String(Math.round(zahl * 1e9) / 1e9);
  return text.includes(".") ? text.split(".")[1].length : 0;
};

function pruefeAchse(a, fall) {
  const { marken } = a;
  expect(marken.length, fall).toBeGreaterThanOrEqual(3);
  expect(marken.length, fall).toBeLessThanOrEqual(6);
  const schritt = schrittVon(marken);
  expect(schritt, fall).toBeGreaterThan(0);
  expect(istSchoenerSchritt(schritt), `${fall}: Schritt ${schritt}`).toBe(true);
  for (let i = 1; i < marken.length; i += 1) {
    expect(marken[i] - marken[i - 1], fall).toBeCloseTo(schritt, 9);
  }
  // Beschriftungen mit den nötigen Nachkommastellen sind nie doppelt.
  const stellen = Math.max(...marken.map(nachkomma));
  const beschriftungen = marken.map((m) => m.toFixed(stellen));
  expect(new Set(beschriftungen).size, fall).toBe(marken.length);
  if (a.stellen !== undefined) expect(a.stellen, fall).toBe(stellen);
  return schritt;
}

describe("P12 Schrittweite und Anzahl der Marken", () => {
  it("P12 zufällige Wertebereiche: Schritt 1, 2, 2,5 oder 5 mal Zehnerpotenz, 3 bis 6 Marken, keine gleichen Beschriftungen", () => {
    const z = zufall(7122026);
    for (let i = 0; i < 500; i += 1) {
      const groesse = 10 ** (Math.floor(z() * 8) - 3);
      const max = (0.2 + z() * 9.8) * groesse;
      const min = z() < 0.5 ? max * z() : -max * z();
      const art = z() < 0.5 ? "linien" : "saeulen";
      const hoehe = 120 + Math.floor(z() * 300);
      const a = achse(min, max, hoehe, art);
      const fall = `${art} ${min} bis ${max} bei ${hoehe}`;
      const schritt = pruefeAchse(a, fall);
      expect(a.marken[0], fall).toBeLessThanOrEqual(min + schritt);
      expect(a.marken.at(-1), fall).toBeGreaterThanOrEqual(max - schritt);
    }
  });

  it.each([
    [0, 100, 200],
    [0, 7, 200],
    [0, 0.9, 200],
    [0, 12500, 160],
    [1.45, 1.85, 200],
    [-30, 50, 200],
  ])("P12 Wertebereich %s bis %s: Schritt und Anzahl stimmen", (min, max, hoehe) => {
    pruefeAchse(achse(min, max, hoehe, "linien"), `${min} bis ${max}`);
  });
});

describe("P12 Nullregel und Ausschnitt", () => {
  it("P12 Linie mit Minimum genau bei 40 % des Maximums enthält die 0", () => {
    const { marken } = achse(40, 100, 200, "linien");
    expect(marken[0]).toBe(0);
  });

  it("P12 Linie mit Minimum knapp über 40 % des Maximums zeigt einen engen Ausschnitt ohne 0", () => {
    const { marken } = achse(41, 100, 200, "linien");
    expect(marken[0]).toBeGreaterThan(0);
    expect(marken[0]).toBeLessThanOrEqual(41);
  });

  it("P12 Spritpreis 1,45 bis 1,85 wird nicht bis 0 gestreckt", () => {
    const a = achse(1.45, 1.85, 200, "linien");
    pruefeAchse(a, "Spritpreis");
    expect(a.marken[0]).toBeGreaterThan(1.0);
    expect(a.marken[0]).toBeLessThanOrEqual(1.45);
    expect(a.marken.at(-1)).toBeGreaterThanOrEqual(1.85 - schrittVon(a.marken));
    expect(a.marken.at(-1)).toBeLessThan(2.3);
    expect(Math.max(...a.marken.map(nachkomma))).toBeGreaterThanOrEqual(1);
  });

  it("P12 Säulen beginnen bei 0, auch bei engen Werten", () => {
    const { marken } = achse(1.45, 1.85, 200, "saeulen");
    expect(marken[0]).toBe(0);
    expect(marken.at(-1)).toBeGreaterThanOrEqual(1.85 - schrittVon(marken));
  });

  it("P12 Säulen mit negativen Werten reichen unter 0", () => {
    const { marken } = achse(-10, 50, 200, "saeulen");
    expect(marken[0]).toBeLessThanOrEqual(-10 + schrittVon(marken));
    expect(marken).toContain(0);
  });

  it("P12 negative Werte bis ins Positive: Achse reicht unter 0 und enthält die 0", () => {
    const { marken } = achse(-30, 50, 200, "linien");
    expect(marken[0]).toBeLessThan(0);
    expect(marken).toContain(0);
    expect(marken.at(-1)).toBeGreaterThanOrEqual(50 - schrittVon(marken));
  });

  it("P12 konstante Reihe: Spanne um den Wert mit etwa 5 % nach beiden Seiten", () => {
    const a = achse(2, 2, 200, "linien");
    pruefeAchse(a, "konstant");
    expect(a.marken[0]).toBeLessThanOrEqual(2);
    expect(a.marken.at(-1)).toBeGreaterThanOrEqual(2);
    expect(a.marken[0]).toBeGreaterThan(1.5);
    expect(a.marken.at(-1)).toBeLessThan(2.5);
  });
});

describe("P12 Punktmarken", () => {
  it.each([
    [2, "punkte"],
    [30, "punkte"],
    [60, "punkte"],
    [61, "linie"],
    [500, "linie"],
    [1, "einzel"],
  ])("P12 %s Messpunkte: %s", (anzahl, soll) => {
    expect(punktmodus(anzahl)).toBe(soll);
  });

  it("P12 der Hinweis „Ein Messpunkt“ steht in Deutsch und hat einen englischen Gegenpart", async () => {
    const basis = "../../custom_components/car_cost_pilot/frontend/sprachen/";
    const de = await import(/* @vite-ignore */ `${basis}de.js`);
    const en = await import(/* @vite-ignore */ `${basis}en.js`);
    const tabelle = (m) => m.default ?? Object.values(m).find((v) => v && typeof v === "object");
    const schluessel = Object.entries(tabelle(de)).find(([, v]) => v === "Ein Messpunkt")?.[0];
    expect(schluessel).toBeTruthy();
    expect(String(tabelle(en)[schluessel] ?? "").length).toBeGreaterThan(0);
  });
});
