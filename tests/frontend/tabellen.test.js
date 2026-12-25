// „Als Tabelle“: Kosten je Kalenderjahr mit Jahren in Spalten, ein gemeinsamer Aufruf für Band und Diagramme.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, ruhe, suche, text } from "./hilfen.js";
import { vorbereiten } from "./hilfen-ap7b.js";
import { detail } from "./hilfen-fahrzeuge.js";

beforeEach(vorbereiten);
afterEach(aufraeumen);

const JAHRE = ["2022", "2023", "2024", "2025", "2026"];
/** Deutsche Zahl aus einem Anzeigetext. */
const zahl = (s) => Number(s.replace(/[^\d,-]/g, "").replace(",", "."));
const zellen = (zeile) => [...zeile.cells].map((z) => z.textContent.trim());
const alsTabelleKnoepfe = (w) => suche(w, "button").filter((b) => b.textContent.trim() === "Als Tabelle");

async function jahresdiagramm() {
  const { el } = await detail();
  await ruhe(10);
  const diagramm = suche(el, "ccp-diagramm").find((d) => /Kalenderjahr/.test(text(d)));
  expect(diagramm, "Diagramm „Kosten je Kalenderjahr“").toBeTruthy();
  return { el, diagramm };
}

async function jahrestabelle() {
  const teile = await jahresdiagramm();
  alsTabelleKnoepfe(teile.diagramm)[0].click();
  await ruhe(8);
  const tabelle = suche(teile.diagramm, "table")[0];
  expect(tabelle, "Tabelle im Dialog").toBeTruthy();
  const [kopf, ...zeilen] = [...tabelle.rows];
  return { ...teile, tabelle, kopf, zeilen };
}

/** Werte der Wertanzeige des Diagramms je Punkt: { Reihenname: Zahl }. */
async function diagrammwerte(diagramm) {
  const bild = suche(diagramm, "svg").find((s) => s.getAttribute("tabindex") === "0");
  const punkte = [];
  for (let i = 0; i < JAHRE.length; i++) {
    bild.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    await diagramm.updateComplete;
    const tipp = suche(diagramm, '[role="tooltip"]')[0];
    const zeilen = [...tipp.querySelectorAll("div")].map((d) => d.textContent.trim());
    punkte.push({
      jahr: tipp.querySelector("b").textContent.trim(),
      werte: Object.fromEntries(zeilen.filter((z) => z.includes(":")).map((z) => [z.split(":")[0], zahl(z.split(":")[1])])),
    });
  }
  return punkte;
}

describe("Kosten je Kalenderjahr als Tabelle", () => {
  it("test_p6_jahre_stehen_in_den_spalten_und_kategorien_in_den_zeilen", async () => {
    const { kopf, zeilen } = await jahrestabelle();
    const titel = zellen(kopf);
    expect(titel[0]).toBe("Kategorie");
    expect(titel.slice(1).map((s) => s.slice(0, 4))).toEqual(JAHRE);
    for (const s of titel.slice(1)) expect(s).toContain("€");
    for (const z of zeilen) {
      expect(z.cells).toHaveLength(titel.length);
      expect(zellen(z)[0]).not.toMatch(/^20\d\d/);
    }
    expect(zellen(zeilen.at(-1))[0]).toBe("Gesamt");
  });

  it("test_p6_werte_und_summen_je_jahr", async () => {
    const { zeilen } = await jahrestabelle();
    const werte = zeilen.map((z) => zellen(z).slice(1).map(zahl));
    const reihen = werte.slice(0, -1);
    // Tanken, Versicherung, Wartung und Wertverlust aus den erfundenen Jahreswerten.
    expect(reihen).toHaveLength(4);
    expect(reihen).toContainEqual([1000, 1010, 1020, 1030, 1040]);
    expect(reihen).toContainEqual([600, 600, 600, 600, 600]);
    expect(reihen).toContainEqual([200, 200, 200, 200, 200]);
    expect(reihen).toContainEqual([3000, 3000, 3000, 3000, 3000]);
    expect(werte.at(-1)).toEqual([4800, 4810, 4820, 4830, 4840]);
  });

  it("test_p6_gleiche_werte_wie_im_diagramm", async () => {
    const { diagramm, zeilen } = await jahrestabelle();
    const punkte = await diagrammwerte(diagramm);
    expect(punkte.map((p) => p.jahr)).toEqual(JAHRE);
    punkte.forEach((p, i) => {
      const spalte = Object.fromEntries(zeilen.slice(0, -1).map((z) => [zellen(z)[0], zahl(zellen(z)[i + 1])]));
      expect(spalte).toEqual(p.werte);
    });
  });

  it("test_p6_erste_spalte_bleibt_beim_rollen_stehen", async () => {
    const { diagramm, tabelle } = await jahrestabelle();
    expect(tabelle.closest("[data-rollt]")).toBeTruthy();
    const regeln = diagramm.constructor.elementStyles
      .map((s) => s.cssText)
      .join("\n")
      .matchAll(/([^{}]+)\{([^{}]*)\}/g);
    const haftend = [...regeln]
      .filter(([, , inhalt]) => /position:\s*sticky/.test(inhalt) && /(?<![-\w])left:\s*0/.test(inhalt))
      .map(([, auswahl]) => auswahl.replace(/\/\*[\s\S]*?\*\//g, "").trim());
    for (const zeile of tabelle.rows) {
      expect(haftend.some((a) => zeile.cells[0].matches(a)), zeile.cells[0].textContent).toBe(true);
      expect(haftend.some((a) => zeile.cells[1].matches(a))).toBe(false);
    }
  });
});

describe("„Als Tabelle“ ist überall derselbe Aufruf", () => {
  it("test_p6_band_und_diagramme_nutzen_dieselbe_form", async () => {
    const { el } = await detail();
    await ruhe(10);
    const traeger = [...suche(el, "ccp-kostenband"), ...suche(el, "ccp-diagramm")];
    expect(suche(el, "ccp-kostenband").length).toBeGreaterThan(0);
    expect(suche(el, "ccp-diagramm").length).toBeGreaterThan(1);
    const formen = new Set();
    for (const t of traeger) {
      const knoepfe = alsTabelleKnoepfe(t);
      expect(knoepfe, t.tagName).toHaveLength(1);
      const [k] = knoepfe;
      formen.add(JSON.stringify([...k.attributes].map((a) => [a.name, a.value]).sort()));
      // Steht vor der Grafik, also oben.
      const grafik = suche(t, "svg")[0];
      if (grafik) expect(k.compareDocumentPosition(grafik) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    expect([...formen]).toHaveLength(1);
    // Kein weiterer, abweichender Aufruf außerhalb dieser Bausteine.
    expect(alsTabelleKnoepfe(el)).toHaveLength(traeger.length);
  });
});
