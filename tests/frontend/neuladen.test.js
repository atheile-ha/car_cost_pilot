// Neuladen der Oberfläche bei neuem Stand und Mindesthöhe in „Hell“ und „Dunkel“. Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TANKEN, ansichtOeffnen, feld, setze } from "./hilfen-erfassung.js";
import { adr, kostenDialog, vorbereiten } from "./hilfen-ap7b.js";
import { aufraeumen, erzeugeHass, oeffne, ruhe, text, warte } from "./hilfen.js";

const EIGENER = "aaaaaaaaaa";
const NEUER = "bbbbbbbbbb";

vi.mock("../../custom_components/car_cost_pilot/frontend/bruecke.js", async (importOriginal) => ({
  ...(await importOriginal()),
  standAus: () => "aaaaaaaaaa",
}));

let neuladen;

beforeEach(() => {
  vorbereiten();
  window.sessionStorage.clear();
  neuladen = vi.fn();
  vi.stubGlobal("location", { ...window.location, href: window.location.href, reload: neuladen });
});

afterEach(() => {
  aufraeumen();
  vi.unstubAllGlobals();
});

async function meldeStand(el, stand) {
  el.panel = { config: { version: "0.7.22", stand } };
  await ruhe(5);
}

const leiste = (el) => text(el).includes("Neue Version verfügbar");

async function formular() {
  const r = await ansichtOeffnen(TANKEN, { warteAuf: "Kilometerstand" });
  return r;
}

describe("Neuladen bei neuem Stand", () => {
  it("test_p2_gleicher Stand: nichts geschieht", async () => {
    const { el } = await formular();
    await meldeStand(el, EIGENER);
    expect(neuladen).not.toHaveBeenCalled();
    expect(leiste(el)).toBe(false);
  });

  it("test_p2_anderer Stand ohne Eingaben: genau einmal neu laden, beim zweiten Mal nur die Leiste", async () => {
    const erstes = await formular();
    await meldeStand(erstes.el, NEUER);
    expect(neuladen).toHaveBeenCalledTimes(1);
    aufraeumen();
    const zweites = await formular();
    await meldeStand(zweites.el, NEUER);
    await warte(zweites.el, (t) => t.includes("Neue Version verfügbar"));
    expect(neuladen).toHaveBeenCalledTimes(1);
    expect(text(zweites.el)).toContain("Neu laden");
  });

  it("test_p2_geändertes Formular: Leiste statt Neuladen, Eingabe bleibt", async () => {
    const { el } = await formular();
    setze(el, "Kilometerstand", "12345");
    await meldeStand(el, NEUER);
    expect(neuladen).not.toHaveBeenCalled();
    expect(leiste(el)).toBe(true);
    expect(feld(el, "Kilometerstand").value).toBe("12345");
  });

  it("test_p2_offener Dialog: Leiste statt Neuladen", async () => {
    const { el } = await kostenDialog();
    await meldeStand(el, NEUER);
    expect(neuladen).not.toHaveBeenCalled();
    expect(leiste(el)).toBe(true);
  });

  it("test_p2_Sitzungsspeicher wirft: Leiste, kein Fehler, kein Neuladen", async () => {
    const wirf = () => {
      throw new Error("gesperrt");
    };
    vi.stubGlobal("sessionStorage", { getItem: wirf, setItem: wirf });
    Object.defineProperty(window, "sessionStorage", { configurable: true, get: wirf });
    const { el } = await formular();
    await meldeStand(el, NEUER);
    expect(neuladen).not.toHaveBeenCalled();
    expect(leiste(el)).toBe(true);
    delete window.sessionStorage;
  });

  it.each([
    ["Wiederverbindung", async (el, hass) => {
      el.hass = { ...hass, connected: false };
      await ruhe(3);
      el.hass = { ...hass, connected: true };
    }],
    ["Sichtbarwerden", async (el) => {
      vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
      document.dispatchEvent(new Event("visibilitychange"));
    }],
  ])("test_p2_Stand wird bei %s aus den Panels von Home Assistant gelesen", async (_name, ausloesen) => {
    const { el, hass } = await formular();
    setze(el, "Kilometerstand", "1");
    hass.panels = { car_cost_pilot: { config: { version: "0.7.22", stand: NEUER } } };
    await ausloesen(el, hass);
    await ruhe(5);
    expect(leiste(el)).toBe(true);
  });

  it("test_p2_Unsichtbarwerden liest den Stand nicht", async () => {
    const { el, hass } = await formular();
    setze(el, "Kilometerstand", "1");
    hass.panels = { car_cost_pilot: { config: { version: "0.7.22", stand: NEUER } } };
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    document.dispatchEvent(new Event("visibilitychange"));
    await ruhe(5);
    expect(leiste(el)).toBe(false);
  });

  it("test_p2_Über zeigt Version und Stand",async () => {
    const { hass } = erzeugeHass({});
    const el = await oeffne(hass, { route: adr("verwaltung") });
    el.panel = { config: { version: "0.7.22", stand: EIGENER } };
    await ruhe(8);
    expect(text(el)).toContain("0.7.22");
    expect(text(el)).toContain(EIGENER);
  });
});

it("test_p2_Stand steht in der Adresse der Oberfläche", async () => {
  const { standAus } = await vi.importActual("../../custom_components/car_cost_pilot/frontend/bruecke.js");
  expect(standAus("https://example.test/car_cost_pilot_static/0.7.22-0123456789/panel.js")).toBe("0123456789");
});

describe("Mindesthöhe", () => {
  it.each([
    ["hell", true],
    ["dunkel", false],
  ])("test_p3_Darstellung %s abweichend vom Theme: ganze Fläche mit Mindesthöhe", async (wahl, themeDunkel) => {
    const { hass } = erzeugeHass({ antworten: { eigene_einstellungen: { darstellung: wahl } }, themes: { darkMode: themeDunkel } });
    const el = await oeffne(hass);
    await ruhe(8);
    expect(el.getAttribute("data-darstellung")).toBe(wahl);
    const css = [el.constructor.styles].flat(5).map((s) => s.cssText).join("\n").replace(/\/\*[\s\S]*?\*\//g, "");
    const regeln = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map(([, s, r]) => [s.trim(), r]);
    const host = regeln.filter(([s]) => s === ":host").map(([, r]) => r).join(";");
    expect(host).toMatch(/min-height:\s*100vh/);
    expect(host).toMatch(/min-height:\s*100dvh/);
    expect(host).toMatch(/background:/);
    const ueberschreibt = regeln.filter(([s, r]) => /^:host\(/.test(s) && !/\s/.test(s) && /(^|;)\s*(min-)?height\s*:/.test(r));
    expect(ueberschreibt).toEqual([]);
  });
});
