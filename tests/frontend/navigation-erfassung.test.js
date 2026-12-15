// AP7a C1: Navigation, Startansicht und Eigenschaften der Ansichten.
import { afterEach, describe, expect, it, vi } from "vitest";
import { aufraeumen, aufrufeVon, aufruftypen, navLinks, RECHTE, warte, alleElemente, ruhe, text } from "./hilfen.js";
import { ansichtOeffnen, schreibt, TANKEN, TANKUNGEN } from "./hilfen-erfassung.js";

afterEach(aufraeumen);

const TITEL = ["Tanken", "Tankungen", "Fahrzeuge", "Verwaltung"];

const MATRIX = [
  ["admin", ["Tanken", "Tankungen", "Fahrzeuge", "Verwaltung"]],
  ["erfassen", ["Tanken", "Tankungen", "Fahrzeuge"]],
  ["finanz", ["Tankungen", "Fahrzeuge"]],
  ["beides", ["Tanken", "Tankungen", "Fahrzeuge"]],
  ["verwalten", ["Fahrzeuge", "Verwaltung"]],
  ["ohne", ["Fahrzeuge"]],
];

function titel(el) {
  return navLinks(el).map((a) => a.textContent.replace(/\s+/g, " ").trim());
}

describe("Navigation nach Rechten", () => {
  it.each(MATRIX)("Rechte %s zeigen die Links in fester Reihenfolge", async (name, erwartet) => {
    const { el } = await ansichtOeffnen("/car_cost_pilot/fahrzeuge", { rechte: RECHTE[name] });
    const gefunden = titel(el).filter((t) => TITEL.some((x) => t.includes(x)));
    expect(gefunden.map((t) => TITEL.find((x) => t.includes(x)))).toEqual(erwartet);
  });

  it("zeigt keine Einträge für Kosten oder Offene Posten", async () => {
    const { el } = await ansichtOeffnen("/car_cost_pilot/fahrzeuge", { rechte: RECHTE.admin });
    const alle = titel(el).join(" | ");
    expect(alle).not.toMatch(/Kosten|Offene/);
  });
});

describe("Startansicht", () => {
  it.each([
    [false, "erfassen", "Fahrzeuge"],
    [true, "erfassen", "Tanken"],
    [true, "finanz", "Fahrzeuge"],
    [false, "admin", "Fahrzeuge"],
    [true, "beides", "Tanken"],
  ])("narrow=%s, Rechte %s -> %s", async (narrow, rechte, erwartet) => {
    const ersetzen = vi.spyOn(history, "replaceState");
    const { el } = await ansichtOeffnen("/car_cost_pilot", { rechte: RECHTE[rechte], narrow });
    await ruhe(4);
    const aktiv = navLinks(el).filter((a) => a.getAttribute("aria-current") === "page");
    expect(aktiv).toHaveLength(1);
    expect(aktiv[0].textContent).toContain(erwartet);
    const ziel = erwartet === "Tanken" ? "tanken" : "fahrzeuge";
    expect(ersetzen.mock.calls.some((c) => String(c[2]).endsWith(`/${ziel}`))).toBe(true);
  });

  it("eine gültige Kennung bleibt auch bei narrow erhalten", async () => {
    const { el } = await ansichtOeffnen("/car_cost_pilot/fahrzeuge", { rechte: RECHTE.erfassen, narrow: true });
    const aktiv = navLinks(el).filter((a) => a.getAttribute("aria-current") === "page");
    expect(aktiv[0].textContent).toContain("Fahrzeuge");
  });
});

describe("Eigenschaften der Ansichten", () => {
  it.each([TANKEN, TANKUNGEN])("%s erhält rechte, benutzer und zeitzone, nie hass", async (route) => {
    const { el } = await ansichtOeffnen(route, { rechte: RECHTE.beides });
    await ruhe(4);
    const ansichten = alleElemente(el).filter((e) => e.localName.startsWith("ccp-") && "rechte" in e);
    expect(ansichten.length).toBeGreaterThan(0);
    for (const a of ansichten) {
      expect(a.rechte).toEqual(RECHTE.beides);
      expect(a.benutzer).toBe("u1");
      expect(a.zeitzone).toBe("Europe/Berlin");
    }
    for (const e of alleElemente(el)) {
      expect(e.hass, e.localName).toBeUndefined();
    }
  });
});

describe("Direktaufruf ohne Recht", () => {
  it("Tanken ohne erfassen fällt auf Fahrzeuge zurück und lädt keine Tankungen", async () => {
    const { el, aufrufe } = await ansichtOeffnen(TANKEN, { rechte: RECHTE.finanz });
    await ruhe(6);
    const aktiv = navLinks(el).filter((a) => a.getAttribute("aria-current") === "page");
    expect(aktiv[0].textContent).toContain("Fahrzeuge");
    expect(aufruftypen(aufrufe)).not.toContain("tankungen");
    expect(schreibt(aufrufe)).toEqual([]);
  });

  it("Tankungen mit nur finanzdetails lädt keine Auswahllisten und schreibt nichts", async () => {
    const { el, aufrufe } = await ansichtOeffnen(TANKUNGEN, { rechte: RECHTE.finanz });
    await warte(el, (t) => t.includes("Testwagen"));
    await ruhe(4);
    expect(aufruftypen(aufrufe)).not.toContain("auswahllisten");
    expect(schreibt(aufrufe)).toEqual([]);
  });

  it("Tankungen ohne beide Rechte fällt auf Fahrzeuge zurück", async () => {
    const { el, aufrufe } = await ansichtOeffnen(TANKUNGEN, { rechte: RECHTE.ohne });
    await ruhe(6);
    const aktiv = navLinks(el).filter((a) => a.getAttribute("aria-current") === "page");
    expect(aktiv[0].textContent).toContain("Fahrzeuge");
    expect(aufrufeVon(aufrufe, "tankungen")).toEqual([]);
  });

  it("Tankungen für Benutzer mit nur verwalten ist nicht erreichbar", async () => {
    const { el } = await ansichtOeffnen(TANKUNGEN, { rechte: RECHTE.verwalten });
    await ruhe(6);
    expect(titel(el).some((t) => t.includes("Tankungen"))).toBe(false);
    expect(text(el)).not.toContain("Weitere anzeigen");
  });
});
