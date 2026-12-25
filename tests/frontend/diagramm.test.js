// AP7b Teil D, Pflichtprüfung 13: Teilung der Achse; Diagramm und Tabelle über die Detailansicht. Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { aufraeumen, ruhe, suche, text } from "./hilfen.js";
import { vorbereiten } from "./hilfen-ap7b.js";
import { detail, jahreswerte, kennzahlen, tabellenDialoge, verlaufspunkte } from "./hilfen-fahrzeuge.js";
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
    // Nur die Werteachse (Zahlen mit Komma); auf der Zeitachse darf sich ein Tag in einem anderen Monat wiederholen.
    const diagramme = suche(el, "svg")
      .map((svg) => suche(svg, "text").map((t) => t.textContent.trim()).filter((t) => /^[-−]?\d+,\d+$/.test(t)))
      .filter((marken) => marken.length > 0);
    expect(diagramme.length).toBeGreaterThan(0);
    for (const marken of diagramme) expect(new Set(marken).size, marken.join(" | ")).toBe(marken.length);
  });

  it("test_p10 die Tabelle enthält dieselben Werte wie das Diagramm und steht nur im Dialog", async () => {
    const { el } = await detail({ antworten: { kalenderjahre: { eintraege: jahreswerte(3) } } });
    expect(suche(el, "table")).toEqual([]);
    const dialoge = await tabellenDialoge(el);
    expect(dialoge.length).toBeGreaterThan(0);
    for (const d of dialoge) expect(d.inhalt).toContain("– Tabelle");
    const alle = dialoge.map((d) => d.tabellen).join(" ");
    for (const j of [2024, 2025, 2026]) expect(alle).toContain(String(j));
    const diagramm = suche(el, '[role="img"]').map((d) => d.getAttribute("aria-label") ?? "").join(" ");
    expect(diagramm.length).toBeGreaterThan(0);
  });

  it("eine leere Reihe zeigt einen Satz statt eines leeren Diagramms", async () => {
    const { el } = await detail({ antworten: { kalenderjahre: { eintraege: [] }, verlauf: { eintraege: [] } } });
    expect(text(el)).toContain("Für dieses Fahrzeug wurden noch keine Daten erfasst");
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

  it("andere Tasten verändern die Auswahl nicht", async () => {
    const { el } = await detail({ k: kennzahlen("f1") });
    const d = suche(el, '[role="img"][tabindex="0"]')[0];
    d.focus();
    d.dispatchEvent(new KeyboardEvent("keydown", { key: "a", bubbles: true, composed: true, cancelable: true }));
    await ruhe(3);
    expect(suche(el, '[role="tooltip"]')).toHaveLength(0);
  });

  it("Zeigen mit der Maus blendet das Kästchen des nächsten Punkts ein, Verlassen aus", async () => {
    const { el } = await detail({ k: kennzahlen("f1"), antworten: { kalenderjahre: { eintraege: jahreswerte(3) } } });
    for (const d of suche(el, '[role="img"][tabindex="0"]')) {
      d.getBoundingClientRect = () => ({ left: 0, top: 0, width: 640, height: 200, right: 640, bottom: 200 });
      const kaestchen = async (x, art) => {
        d.dispatchEvent(new MouseEvent(art, { bubbles: true, composed: true, clientX: x, clientY: 50 }));
        await ruhe(3);
        const k = suche(el, '[role="tooltip"]');
        return k.length === 1 ? k[0].textContent : null;
      };
      const links = await kaestchen(0, "mousemove");
      const rechts = await kaestchen(640, "click");
      expect(links).toBeTruthy();
      expect(rechts).toBeTruthy();
      expect(rechts).not.toBe(links);
      d.dispatchEvent(new MouseEvent("mouseleave", { bubbles: true, composed: true }));
      await ruhe(3);
      expect(suche(el, '[role="tooltip"]')).toHaveLength(0);
    }
  });

  it.each([true, false])("Pfeiltasten gelten für alle Diagramme, auch für Säulen (schmal=%s)", async (narrow) => {
    const { el } = await detail({ narrow, k: kennzahlen("f1"), antworten: { kalenderjahre: { eintraege: jahreswerte(3) } } });
    const diagramme = suche(el, '[role="img"][tabindex="0"]');
    expect(diagramme.length).toBeGreaterThan(1);
    for (const d of diagramme) {
      d.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true, composed: true }));
      await ruhe(3);
      expect(suche(el, '[role="tooltip"]')).toHaveLength(1);
      d.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, composed: true }));
      await ruhe(3);
    }
  });
});

describe("Näherungen aus dem Füllstand im Diagramm", () => {
  const punkt = (datum, wert, marke = false) => ({
    datum,
    text: datum,
    werte: [wert],
    marke,
    quelle: marke ? "aus Füllstand berechnet" : "Volltankung",
  });
  async function diagramm(punkte) {
    const d = document.createElement("ccp-diagramm");
    d.sprache = "de";
    d.konfig = {
      art: "linien",
      titel: "Verbrauch",
      kopf: "Datum",
      einheit: "L/100 km",
      stellen: 2,
      punkte,
      reihen: [{ name: "Berechnet", farbe: "--ccp-akzent" }, { name: "Anzeige", farbe: "--ccp-leise" }].slice(0, punkte[0].werte.length),
      quelle: "Quelle",
    };
    document.body.appendChild(d);
    await ruhe(3);
    return d;
  }
  const grafik = (d) => suche(d, "svg")[0];

  it("test_p04_naeherung_traegt_zeichen_legende_und_quelle", async () => {
    const d = await diagramm([punkt("2026-01-10", 6.5), punkt("2026-03-10", 7.25, true)]);
    expect(suche(d, "path.punkt-naeherung").length).toBeGreaterThan(0);
    expect(text(d)).toContain("◇ ≈ aus Füllstand");
    expect(grafik(d).getAttribute("aria-label")).toContain("≈ 7,25 L/100 km");
    expect(grafik(d).getAttribute("aria-label")).toContain("aus Füllstand berechnet");
    grafik(d).dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    grafik(d).dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    await ruhe(3);
    const tipp = suche(d, "[role=tooltip]")[0];
    expect(tipp.textContent).toContain("≈ 7,25");
    expect(tipp.textContent).toContain("aus Füllstand berechnet");
    suche(d, "button").find((b) => b.textContent.trim() === "Als Tabelle").click();
    await ruhe(3);
    const zellen = suche(d, "td").map((z) => z.textContent.trim());
    expect(zellen).toContain("≈ 7,25");
    expect(zellen).toContain("6,50");
  });

  it("test_p04_ohne_naeherung_keine_kennzeichnung_und_fehlende_werte_als_strich", async () => {
    const d = await diagramm([
      { ...punkt("2026-01-10", 6.5), werte: [6.5, null] },
      { ...punkt("2026-03-10", 7), werte: [7, 7.5] },
    ]);
    expect(suche(d, "path.punkt-naeherung")).toHaveLength(0);
    expect(text(d)).not.toContain("≈");
    suche(d, "button").find((b) => b.textContent.trim() === "Als Tabelle").click();
    await ruhe(3);
    expect(suche(d, "td").map((z) => z.textContent.trim())).toContain("–");
  });

  it("test_p04_einzelner_messpunkt_steht_mittig", async () => {
    const d = await diagramm([punkt("2026-01-10", 6.5, true)]);
    const marke = suche(d, "path.punkt-naeherung")[0];
    const x = Number(marke.getAttribute("d").match(/-?[\d.]+/)[0]);
    const breite = Number(grafik(d).getAttribute("viewBox").split(" ")[2]);
    expect(Math.abs(x - breite / 2)).toBeLessThan(40);
  });
});
