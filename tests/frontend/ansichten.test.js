// AP6 Teil C, nach AP7b Teil D und E: Maskierung und Texte bleiben.
// Ersetzt: Fahrzeuge, Zustand, Beträge, Datum durch fahrzeuge-kachel.test.js und fahrzeug-detail.test.js,
// Verwaltung durch einstellungen.test.js.
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { RECHTE, aufraeumen, alleElemente, besitz, erzeugeHass, fahrzeug, oeffne, text, warte, wirfFehler } from "./hilfen.js";
import { vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => vorbereiten());
beforeAll(() => {
  process.env.TZ = "America/New_York";
});
afterEach(() => {
  vi.useRealTimers();
  aufraeumen();
});

async function zeige(f, optionen = {}) {
  const { hass, aufrufe } = erzeugeHass({
    antworten: { fahrzeuge: { eintraege: Array.isArray(f) ? f : [f] } },
    config: { time_zone: "America/New_York" },
    ...optionen,
  });
  const el = await oeffne(hass);
  await warte(el, (t) => t.includes("Testwagen") || t.includes("<"));
  return { el, aufrufe, hass };
}

const SCHAD = "<img src=x onerror=window.__ausgefuehrt=1>";
const SKRIPT = "<script>window.__ausgefuehrt=1</script>";

describe("Maskierung", () => {
  it.each([
    ["Name", { name: SCHAD }],
    ["Name als Skript", { name: SKRIPT }],
    ["Hersteller", { name: "Testwagen", hersteller: SCHAD }],
    ["Modell", { name: "Testwagen", modell: SKRIPT }],
    ["Kennzeichen", { name: "Testwagen", kennzeichen: SCHAD }],
  ])("%s wird als Text angezeigt", async (_n, felder) => {
    const { el } = await zeige(fahrzeug(1, besitz(), felder));
    const wert = Object.values(felder).find((v) => v.startsWith("<"));
    expect(text(el)).toContain(wert);
    expect(alleElemente(el).filter((e) => ["img", "script"].includes(e.localName))).toEqual([]);
    expect(window.__ausgefuehrt).toBeUndefined();
  });

  it("Servertext eines Fehlers wird als Text angezeigt", async () => {
    const { hass } = erzeugeHass({
      antworten: { fahrzeuge: wirfFehler("invalid_format", SKRIPT) },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes(SKRIPT));
    expect(alleElemente(el).filter((e) => ["img", "script"].includes(e.localName))).toEqual([]);
  });
});

describe("Texte", () => {
  it("de und en haben dieselben Schlüssel", async () => {
    const texte = await import("../../custom_components/car_cost_pilot/frontend/texte.js");
    expect(Object.keys(texte.en).sort()).toEqual(Object.keys(texte.de).sort());
    for (const schluessel of Object.keys(texte.de)) {
      expect(String(texte.en[schluessel]).length).toBeGreaterThan(0);
    }
  });

  it("Sprache beginnend mit de wählt Deutsch, sonst Englisch", async () => {
    const { hass } = erzeugeHass({ rechte: RECHTE.ohne, language: "de-AT" });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Kein Zugriff. Ein Administrator kann dich freischalten."));
    el.remove();
    const englisch = erzeugeHass({ rechte: RECHTE.ohne, language: "fr" });
    const el2 = await oeffne(englisch.hass);
    await warte(el2, (t) => t.length > 5 && !t.includes("Kein Zugriff"));
  });
});
