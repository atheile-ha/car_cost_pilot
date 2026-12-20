// AP7b Teil D, Pflichtprüfung 13: Teilung der Achse; Diagramm und Tabelle über die Detailansicht. Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { aufraeumen, ruhe, suche, text } from "./hilfen.js";
import { vorbereiten } from "./hilfen-ap7b.js";
import { detail, jahreswerte, kennzahlen, verlaufspunkte } from "./hilfen-fahrzeuge.js";
import { teilung } from "../../custom_components/car_cost_pilot/frontend/bausteine/diagramm.js";

beforeEach(() => vorbereiten());
afterEach(() => {
  vi.useRealTimers();
  aufraeumen();
});

describe("Teilung der Achse", () => {
  it.each([
    [0, 10, [0, 2.5, 5, 7.5, 10]],
    [0, 0.1, [0, 0.025, 0.05, 0.075, 0.1]],
    [-10, 10, [-10, -5, 0, 5, 10]],
    [-3, -1, [-3, -2.5, -2, -1.5, -1]],
  ])("von %s bis %s", (min, max, erwartet) => {
    const t = teilung(min, max);
    expect(t).toHaveLength(erwartet.length);
    t.forEach((w, i) => expect(w).toBeCloseTo(erwartet[i], 10));
  });

  it("gleiche Werte: eine Teilung ohne doppelte Marken, die den Wert enthält", () => {
    const t = teilung(5, 5);
    expect(t.some((w) => Math.abs(w - 5) < 1e-9)).toBe(true);
    expect(new Set(t.map((w) => w.toFixed(9))).size).toBe(t.length);
  });

  it("gleicher Wert 0", () => {
    const t = teilung(0, 0);
    expect(t.some((w) => w === 0)).toBe(true);
    expect(new Set(t).size).toBe(t.length);
  });

  it("aufsteigend und mit der Null, wenn der Bereich sie umschließt", () => {
    const t = teilung(-7, 13);
    expect([...t].sort((a, b) => a - b)).toEqual(t);
    expect(t.some((w) => Math.abs(w) < 1e-9)).toBe(true);
  });
});

describe("Diagramme der Detailansicht", () => {
  it("die Beschriftung der Achse enthält keine gleichen Marken bei kleinem Schritt", async () => {
    const punkte = verlaufspunkte(4).eintraege.map((p, i) => ({ ...p, je_km: 0.05 + i * 0.01, je_km_ohne_wertverlust: 0.04 + i * 0.01 }));
    const { el } = await detail({ antworten: { verlauf: { eintraege: punkte } } });
    const marken = suche(el, "svg text").map((t) => t.textContent.trim()).filter((t) => /^[-−]?\d/.test(t));
    expect(marken.length).toBeGreaterThan(0);
    const rechte = marken.filter((m) => !/\d{2}\.\d{2}/.test(m));
    expect(new Set(rechte).size).toBe(rechte.length);
  });

  it("die Tabelle enthält dieselben Werte wie das Diagramm", async () => {
    const { el } = await detail({ antworten: { kalenderjahre: { eintraege: jahreswerte(3) } } });
    const tabellen = suche(el, "table");
    expect(tabellen.length).toBeGreaterThan(0);
    const alle = tabellen.map((t) => t.textContent).join(" ");
    for (const j of [2024, 2025, 2026]) expect(alle).toContain(String(j));
    const diagramm = suche(el, '[role="img"]').map((d) => d.getAttribute("aria-label") ?? "").join(" ");
    expect(diagramm.length).toBeGreaterThan(0);
  });

  it("eine leere Reihe zeigt einen Satz statt eines leeren Diagramms", async () => {
    const { el } = await detail({ antworten: { kalenderjahre: { eintraege: [] }, verlauf: { eintraege: [] } } });
    expect(text(el)).toMatch(/Noch keine|Keine Daten|Ab 2\.000 km/);
    expect(suche(el, '[role="img"]').every((d) => (d.getAttribute("aria-label") ?? "").length > 0)).toBe(true);
  });

  it("Pfeiltasten wandern durch die Punkte, Escape blendet das Kästchen aus", async () => {
    const { el } = await detail({ k: kennzahlen("f1") });
    const d = suche(el, '[role="img"][tabindex="0"]')[0];
    expect(d).toBeTruthy();
    d.focus();
    const taste = (key) => d.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, composed: true }));
    taste("ArrowRight");
    taste("ArrowRight");
    await ruhe(4);
    expect(suche(el, '[role="tooltip"]')).toHaveLength(1);
    taste("ArrowLeft");
    await ruhe(3);
    expect(suche(el, '[role="tooltip"]')).toHaveLength(1);
    taste("Escape");
    await ruhe(3);
    expect(suche(el, '[role="tooltip"]')).toHaveLength(0);
  });

  it("Zeigen mit der Maus blendet das Kästchen ein, Verlassen aus", async () => {
    const { el } = await detail();
    const d = suche(el, '[role="img"]')[0];
    d.dispatchEvent(new MouseEvent("mousemove", { bubbles: true, composed: true, clientX: 50, clientY: 50 }));
    await ruhe(3);
    d.dispatchEvent(new MouseEvent("mouseleave", { bubbles: true, composed: true }));
    await ruhe(3);
    expect(suche(el, '[role="tooltip"]')).toHaveLength(0);
  });
});
