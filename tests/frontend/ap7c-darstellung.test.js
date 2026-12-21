// AP7c: Aufklappzeichen (9), Diagrammkopf mit Tabellen-Popup (10) und Kostenband (13). Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { alleElemente, aufraeumen, RECHTE, ruhe, suche, text } from "./hilfen.js";
import { knopf, tiefsterFokus, uhr, uhrZurueck } from "./hilfen-erfassung.js";
import { benziner,detail, kennzahlen, tankungenAntwort, tankungMit } from "./hilfen-fahrzeuge.js";
import { adr, kostenDialog, rahmen, vorbereiten } from "./hilfen-ap7b.js";
import { positionHinzufuegen, kostenSpeichern } from "./hilfen-kosten.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const norm = (s) => s.replace(/[\s ]+/g, " ").trim();

/** Alle Stilregeln, auch in den Schattenbäumen. */
function stile(el) {
  const alle = [el, ...alleElemente(el)];
  const ausElementen = alle.filter((e) => e.localName === "style").map((e) => e.textContent);
  const ausBlaettern = alle
    .flatMap((e) => e.shadowRoot?.adoptedStyleSheets ?? [])
    .flatMap((b) => [...b.cssRules].map((r) => r.cssText));
  return [...ausElementen, ...ausBlaettern].join("\n");
}

const ANSICHTEN = {
  Tankung: async () => (await rahmen({ route: adr("tanken"), rechte: RECHTE.erfassen, warteAuf: "Kilometerstand" })).el,
  Kosten: async () => (await kostenDialog()).el,
  Einstellungen: async () => (await rahmen({ route: adr("verwaltung"), rechte: RECHTE.admin })).el,
  Fahrzeugmaske: async () => maske("Neues Fahrzeug"),
  Besitzmaske: async () => maske("Testwagen 1", "Besitz erfassen"),
};

/** Öffnet in der Fahrzeugverwaltung nacheinander die genannten Schaltflächen. */
async function maske(...folge) {
  const { el } = await rahmen({
    route: adr("verwaltung/fahrzeuge"),
    rechte: RECHTE.admin,
    fahrzeuge: [{ ...benziner(1), besitz: null }],
  });
  await ruhe(8);
  for (const name of folge) {
    knopf(el, name).click();
    await ruhe(8);
  }
  return el;
}

describe("Aufklappzeichen", () => {
  it.each(Object.keys(ANSICHTEN))("test_p09 %s: jede Zusammenfassung trägt das Zeichen und ist per Tastatur erreichbar", async (name) => {
    const el = await ANSICHTEN[name]();
    await ruhe(4);
    const zusammen = suche(el, "summary");
    if (name !== "Einstellungen") expect(zusammen.length).toBeGreaterThan(0);
    for (const s of zusammen) {
      expect(s.firstElementChild?.getAttribute("aria-hidden"), norm(s.textContent)).toBe("true");
      expect(s.getAttribute("tabindex")).not.toBe("-1");
    }
    if (zusammen.length) expect(stile(el)).toMatch(/\[open\][^{}]*\{[^}]*rotate/);
  });

  it("test_p09 ein Fehler im zugeklappten Bereich klappt ihn auf", async () => {
    const { el } = await kostenDialog();
    positionHinzufuegen(el);
    await ruhe(3);
    const bereich = suche(el, "details")[0];
    bereich.open = false;
    kostenSpeichern(el);
    await ruhe(8);
    expect(bereich.open).toBe(true);
  });
});

const VERLAUF = { tankungen: tankungenAntwort([tankungMit(1, 1), tankungMit(2, 20), tankungMit(3, 40)]) };
const tabellenKnoepfe = (el) => suche(el, "button").filter((b) => norm(b.textContent) === "Als Tabelle");

describe("Diagrammkopf und Tabellen-Popup", () => {
  it("test_p10 AB-02 „Als Tabelle“ steht im Kopf vor jedem Diagramm, darunter steht keine mehr", async () => {
    const { el } = await detail({ antworten: VERLAUF });
    const knoepfe = tabellenKnoepfe(el);
    const folge = alleElemente(el)
      .filter((e) => knoepfe.includes(e) || (e.getAttribute?.("role") === "img" && e.localName !== "button"))
      .map((e) => (knoepfe.includes(e) ? "knopf" : "bild"));
    expect(knoepfe.length).toBeGreaterThanOrEqual(3);
    expect(folge[0]).toBe("knopf");
    expect(folge.at(-1)).toBe("bild");
    expect(suche(el, "summary").filter((s) => s.textContent.includes("Als Tabelle"))).toEqual([]);
  });

  it("test_p10 jeder Knopf öffnet den Dialog „… – Tabelle“, der Fokus kehrt zurück", async () => {
    const { el } = await detail({ antworten: VERLAUF });
    for (const k of tabellenKnoepfe(el)) {
      k.focus();
      k.click();
      await ruhe(6);
      const dialog = suche(el, "ccp-dialog").at(-1);
      expect(text(dialog)).toContain("– Tabelle");
      expect(suche(dialog, "table").length).toBeGreaterThan(0);
      dialog.dispatchEvent(new CustomEvent("ccp-schliessen", { bubbles: true, composed: true }));
      await ruhe(6);
      expect(tiefsterFokus()).toBe(k);
    }
  });
});

const kat = (cent) => ({ gezahlt_cent: cent, angerechnet_cent: cent });

/** 20.000 km; Gesamtfeld bewusst verschieden von der Summe der Anteile. */
function bandZahlen(kategorien = {}) {
  const basis = kennzahlen();
  return kennzahlen("f1", {
    kosten: {
      ...basis.kosten,
      kategorien: {
        versicherung: kat(60000),
        tanken: kat(150000),
        pflege: kat(1000),
        wartung: kat(30000),
        sonstiges: kat(0),
        einnahme: kat(-10000),
        ...kategorien,
      },
      gesamt_cent: 840003,
      gesamt_ohne_wertverlust_cent: 240007,
    },
  });
}

const zeilen = (el) =>
  suche(el, "li, [role=listitem], tr, [role=row]")
    .filter((z) => !z.closest("ccp-dialog, nav"))
    .filter((z) => /%|Gesamt/.test(z.textContent));
const zeile = (el, name) => zeilen(el).find((z) => z.textContent.includes(name));
const ORDNUNG = ["Wertverlust", "Kraftstoff", "Versicherung", "Wartung", "Pflege"];
const band = (el) => suche(el, '[aria-label="Zusammensetzung der Kosten"]')[0];
const segment = (el, name) =>
  alleElemente(band(el)).find((e) =>
    [e.getAttribute?.("title"), e.getAttribute?.("aria-label")].some((t) => t?.includes(name)),
  );

async function zeigen(ziel) {
  for (const n of ["pointerover", "pointerenter", "mouseover", "mouseenter", "focusin", "focus"]) {
    ziel.dispatchEvent(new Event(n, { bubbles: !n.endsWith("enter") && n !== "focus", composed: true }));
  }
  await ruhe(3);
}

describe("Kostenband", () => {
  it("test_p13 AB-03 die Legende folgt der Größe, Zeilen ohne Kosten fehlen, Einnahmen stehen abgesetzt", async () => {
    const { el } = await detail({ k: bandZahlen() });
    const namen = zeilen(el)
      .map((z) => ORDNUNG.find((n) => z.textContent.includes(n)))
      .filter(Boolean);
    expect(namen).toEqual(ORDNUNG);
    for (const fehlt of ["Sonstiges", "Behörde", "Leasing", "Dienstwagen"]) expect(zeile(el, fehlt), fehlt).toBeUndefined();
    const t = text(el);
    expect(t).toContain("Einnahmen (nicht im Balken)");
    expect(t.indexOf("Einnahmen (nicht im Balken)")).toBeGreaterThan(t.indexOf("Pflege"));
    expect(segment(el, "Einnahme")).toBeUndefined();
  });

  it("test_p13 AB-04 „Je km“ zeigt zwei Nachkommastellen und den Anteil in Prozent", async () => {
    const { el } = await detail({ k: bandZahlen() });
    expect(norm(zeile(el, "Kraftstoff").textContent)).toMatch(/7,50/);
    expect(norm(zeile(el, "Pflege").textContent)).toMatch(/0,05/);
    for (const n of ORDNUNG) expect(zeile(el, n).textContent, n).toContain("%");
    expect(norm(text(el))).toContain("43,3 Cent je Kilometer");
    expect(norm(zeile(el, "Gesamt").textContent)).toContain("43,3");
  });

  it("test_p13 der Umschalter „Gesamt“ wechselt Zahl, Zeilen, Einheit und Tabelle", async () => {
    const { el } = await detail({ k: bandZahlen() });
    const jeKm = knopf(el, "Je km");
    const gesamt = knopf(el, "Gesamt");
    expect(jeKm.getAttribute("aria-pressed") ?? jeKm.getAttribute("aria-checked")).toBe("true");
    const reihenfolge = alleElemente(el);
    expect(reihenfolge.indexOf(gesamt)).toBeLessThan(reihenfolge.indexOf(tabellenKnoepfe(el)[0]));
    gesamt.click();
    await ruhe(6);
    expect(norm(text(el))).toMatch(/8\.400,03 ?€/);
    expect(text(el)).not.toContain("Cent je Kilometer");
    expect(norm(zeile(el, "Kraftstoff").textContent)).toMatch(/1\.500,00 ?€/);
    tabellenKnoepfe(el)[0].click();
    await ruhe(6);
    expect(norm(text(suche(el, "ccp-dialog").at(-1)))).toContain("1.500,00");
  });

  it("test_p13 „Gesamt“ ohne Wertverlust nimmt das passende Gesamtfeld", async () => {
    const { el } = await detail({ k: bandZahlen() });
    knopf(el, "Ohne Wertverlust").click();
    await ruhe(4);
    knopf(el, "Gesamt").click();
    await ruhe(6);
    expect(norm(text(el))).toMatch(/2\.400,07 ?€/);
    expect(zeile(el, "Wertverlust")).toBeUndefined();
  });

  it("test_p13 Leasing zeigt statt des Wertverlusts die Zeile Leasing", async () => {
    const fahrzeuge = [benziner(1, {}, { art: "leasing_miete", rate_cent: 29900, kaufpreis_cent: null })];
    const { el } = await detail({ fahrzeuge, k: bandZahlen({ leasing_miete: kat(400000) }) });
    expect(zeile(el, "Leasing")).toBeTruthy();
    expect(zeile(el, "Wertverlust")).toBeUndefined();
  });

  it("test_p13 Segment und Zeile heben sich gegenseitig hervor; Tooltip und Mindestbreite", async () => {
    const { el } = await detail({ k: bandZahlen() });
    const s = segment(el, "Pflege");
    expect(s, "Segment mit Tooltip").toBeTruthy();
    expect(s.getAttribute("title") ?? s.getAttribute("aria-label")).toMatch(/0,05/);
    expect(s.style.minWidth === "4px" || /min-width:\s*4px/.test(stile(el))).toBe(true);
    expect(norm(s.textContent)).toBe("");
    const zeileVorher = zeile(el, "Pflege").outerHTML;
    await zeigen(segment(el, "Pflege"));
    expect(zeile(el, "Pflege").outerHTML).not.toBe(zeileVorher);
    aufraeumen();
    const neu = await detail({ k: bandZahlen() });
    const vorher = band(neu.el).outerHTML;
    await zeigen(zeile(neu.el, "Pflege"));
    expect(band(neu.el).outerHTML).not.toBe(vorher);
  });
});
