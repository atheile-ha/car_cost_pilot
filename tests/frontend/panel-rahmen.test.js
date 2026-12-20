// AP7b Teil B3 (Pflichtprüfung 5): Navigation, Mehr, schmal, dunkel, Adressen, Fahrzeuge mit Tank, Fahrzeugwahl.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { aufraeumen, beobachter, groesse, RECHTE, ruhe, setzeRoute, suche, text } from "./hilfen.js";
import { benziner, knopf, schalter, istAn, umschalten } from "./hilfen-erfassung.js";
import { adr, ansicht, ELEKTRO, fahrzeugKnoepfe, gedrueckt, navTexte, rahmen, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(vorbereiten);
afterEach(aufraeumen);

const MEHR = "../../custom_components/car_cost_pilot/frontend/ansichten/mehr.js";
const NAV_VOLL = ["Fahrzeuge", "Erfassen", "Energie", "Kosten", "Mehr"];

describe("Navigation nach Rechten", () => {
  it.each([
    ["Admin", RECHTE.admin, NAV_VOLL],
    ["nur Erfassen", RECHTE.erfassen, ["Fahrzeuge", "Erfassen", "Energie", "Kosten"]],
    ["nur Finanzdetails", RECHTE.finanz, ["Fahrzeuge", "Energie", "Kosten"]],
    ["Erfassen und Finanzdetails", RECHTE.beides, ["Fahrzeuge", "Erfassen", "Energie", "Kosten", "Offene Posten"]],
    ["nur Verwalten", RECHTE.verwalten, ["Einstellungen"]],
  ])("%s: Einträge in fester Reihenfolge", async (_name, rechte, erwartet) => {
    const { el } = await rahmen({ rechte, route: adr(rechte.erfassen || rechte.finanzdetails ? "fahrzeuge" : "verwaltung") });
    const ist = navTexte(el).map((t) => t.replace(/\s*\(?\d+\)?$/, ""));
    expect(ist).toEqual(erwartet);
  });

  it("am Handy dieselben Einträge wie am PC", async () => {
    const pc = await rahmen({ narrow: false });
    const handy = await rahmen({ narrow: true });
    expect(navTexte(handy.el)).toEqual(navTexte(pc.el));
    expect(navTexte(handy.el).map((t) => t.replace(/\s*\d+$/, ""))).toEqual(NAV_VOLL);
  });

  it("die Adressen der Einträge behalten ihre Kennungen", async () => {
    const { el } = await rahmen({});
    const hrefs = suche(el, "nav a").map((a) => a.getAttribute("href"));
    for (const k of ["fahrzeuge", "tanken", "tankungen", "kosten", "mehr"]) {
      expect(hrefs.some((h) => h === adr(k))).toBe(true);
    }
  });

  it("der Eintrag der aktuellen Ansicht ist markiert", async () => {
    const { el } = await rahmen({ route: adr("kosten") });
    const aktuell = suche(el, "nav a").filter((a) => a.getAttribute("aria-current") === "page");
    expect(aktuell.map((a) => a.textContent.trim())).toEqual(["Kosten"]);
  });
});

describe("Mehr", () => {
  it("listet Offene Posten mit Anzahl und Einstellungen", async () => {
    const offen = (n) => ({ id: `o${n}`, fahrzeug_id: "f1", status: "offen", kategorie: "versicherung", bezeichnung: `Offen ${n}`, betrag_cent: 100, datum: "2026-12-01", tags: [], positionen: null });
    const { el } = await rahmen({
      route: adr("mehr"),
      antworten: { kostenposten: (n) => ({ eintraege: n.status === "offen" ? [offen(1), offen(2), offen(3)] : [] }) },
      warteAuf: "Einstellungen",
    });
    const t = text(el);
    expect(t).toMatch(/Offene Posten\s*\(?\s*3\s*\)?/);
    const hrefs = suche(el, "a").map((a) => a.getAttribute("href"));
    expect(hrefs).toContain(adr("offen"));
    expect(hrefs).toContain(adr("verwaltung"));
  });

  /** Die Ansicht „Mehr“ allein, mit frei gewählten Rechten und einem Ersatz für die Schnittstelle. */
  async function mehrAnsicht(rechte, offenePosten = [1, 2]) {
    await import(MEHR);
    const aufrufe = [];
    const el = document.createElement("ccp-mehr");
    el.sprache = "de";
    el.rechte = rechte;
    el.api = {
      fahrzeuge: async () => ({ eintraege: [{ id: "f1" }, { id: "f2" }] }),
      kostenposten: async (id, status) => {
        aufrufe.push([id, status]);
        return { eintraege: offenePosten };
      },
    };
    document.body.appendChild(el);
    await ruhe(6);
    return { el, aufrufe };
  }

  it.each([
    ["Finanzdetails ohne Verwalten", { erfassen: true, finanzdetails: true, verwalten: false }, ["Offene Posten ( 4 )"]],
    ["Verwalten ohne Finanzdetails", { erfassen: true, finanzdetails: false, verwalten: true }, ["Einstellungen"]],
    ["nur Finanzdetails ohne Erfassen", { erfassen: false, finanzdetails: true, verwalten: false }, []],
    ["beides", { erfassen: true, finanzdetails: true, verwalten: true }, ["Offene Posten ( 4 )", "Einstellungen"]],
  ])("die Ansicht Mehr zeigt bei %s nur erlaubte Einträge", async (_name, rechte, erwartet) => {
    const { el, aufrufe } = await mehrAnsicht(rechte);
    const eintraege = suche(el, "a").map((a) => text(a).trim());
    expect(eintraege).toEqual(erwartet);
    // Ohne beide Rechte wird nichts abgefragt; die Anzahl zählt alle Fahrzeuge.
    expect(aufrufe.length).toBe(erwartet.some((x) => x.startsWith("Offene")) ? 2 : 0);
  });

  it("ein Klick auf einen Eintrag meldet die Adresse, statt die Seite zu laden", async () => {
    const { el } = await mehrAnsicht({ erfassen: true, finanzdetails: true, verwalten: true });
    const gemeldet = [];
    el.addEventListener("ccp-navigieren", (e) => gemeldet.push(e.detail.adresse));
    const klick = new MouseEvent("click", { bubbles: true, cancelable: true });
    suche(el, "a")[1].dispatchEvent(klick);
    expect(klick.defaultPrevented).toBe(true);
    expect(gemeldet).toEqual([adr("verwaltung")]);
  });

  it("zweimaliges Laden der Ansicht löst keinen Fehler aus", async () => {
    await import(MEHR);
    const erste = customElements.get("ccp-mehr");
    vi.resetModules();
    await expect(import(MEHR)).resolves.toBeDefined();
    expect(customElements.get("ccp-mehr")).toBe(erste);
  });

  it.each([
    ["offen", RECHTE.admin],
    ["verwaltung", RECHTE.admin],
    ["mehr", RECHTE.admin],
  ])("auf %s ist Mehr markiert", async (kennung, rechte) => {
    const { el } = await rahmen({ route: adr(kennung), rechte });
    const aktuell = suche(el, "nav a").filter((a) => a.getAttribute("aria-current") === "page");
    expect(aktuell.map((a) => a.textContent.trim())).toEqual(["Mehr"]);
  });

  it("mit nur einer erlaubten Ansicht steht sie direkt in der Navigation und es gibt kein Mehr", async () => {
    const { el } = await rahmen({ rechte: RECHTE.beides });
    const t = navTexte(el);
    expect(t.some((x) => x.startsWith("Offene Posten"))).toBe(true);
    expect(t).not.toContain("Mehr");
  });

  it("ohne beide Ansichten entfällt der Eintrag", async () => {
    const { el } = await rahmen({ rechte: RECHTE.erfassen });
    expect(navTexte(el)).not.toContain("Mehr");
    expect(navTexte(el).some((x) => /Offene Posten|Einstellungen/.test(x))).toBe(false);
  });
});

describe("schmal und dunkel", () => {
  it("narrow von Home Assistant macht alle Ansichten schmal", async () => {
    const { el } = await rahmen({ route: adr("kosten"), narrow: true });
    expect(ansicht(el, "ccp-kosten").schmal).toBe(true);
  });

  it("ohne narrow und ohne Messung ist die Ansicht nicht schmal", async () => {
    const { el } = await rahmen({ route: adr("kosten") });
    expect(ansicht(el, "ccp-kosten").schmal).toBeFalsy();
  });

  it.each([
    [759, true],
    [760, false],
    [400, true],
    [1200, false],
  ])("gemessene Breite %i px: schmal=%s", async (breite, schmal) => {
    const { el } = await rahmen({ route: adr("kosten") });
    await groesse(breite);
    expect(Boolean(ansicht(el, "ccp-kosten").schmal)).toBe(schmal);
  });

  it("die Breite wirkt in beide Richtungen", async () => {
    const { el } = await rahmen({ route: adr("kosten") });
    await groesse(500);
    expect(ansicht(el, "ccp-kosten").schmal).toBe(true);
    await groesse(900);
    expect(ansicht(el, "ccp-kosten").schmal).toBeFalsy();
  });

  it("der Beobachter wird beim Entfernen abgemeldet", async () => {
    const { el } = await rahmen({});
    expect(beobachter.liste.length).toBeGreaterThan(0);
    el.remove();
    await ruhe(2);
    expect(beobachter.getrennt).toBeGreaterThan(0);
  });

  it.each([
    [true, true],
    [false, false],
    [undefined, false],
  ])("hass.themes.darkMode=%s: dunkel=%s", async (dunkelWert, erwartet) => {
    const hass = dunkelWert === undefined ? {} : { themes: { darkMode: dunkelWert } };
    const { el } = await rahmen({ hass });
    expect(el.hasAttribute("dunkel") || el.dunkel === true).toBe(erwartet);
  });
});

describe("Adressen", () => {
  it("der erste Teil ist die Kennung, der Rest geht als Unterpfad an die Ansicht", async () => {
    const { el } = await rahmen({ route: `${adr("fahrzeuge")}/f1/besitz` });
    expect(ansicht(el, "ccp-fahrzeuge")).toBeTruthy();
    expect(ansicht(el, "ccp-fahrzeuge").unterpfad).toBe("f1/besitz");
  });

  it("andere Ansichten ignorieren den Unterpfad", async () => {
    const { el } = await rahmen({ route: `${adr("kosten")}/irgendwas` });
    expect(ansicht(el, "ccp-kosten")).toBeTruthy();
  });

  it("eine unbekannte Kennung zeigt die Startansicht", async () => {
    const { el } = await rahmen({ route: adr("gibtesnicht") });
    expect(ansicht(el, "ccp-fahrzeuge")).toBeTruthy();
  });

  it("eine nicht erlaubte Kennung zeigt die Ansicht nicht", async () => {
    const { el } = await rahmen({ route: adr("verwaltung"), rechte: RECHTE.erfassen });
    expect(ansicht(el, "ccp-verwaltung")).toBeUndefined();
  });

  it.each([
    ["Handy mit Erfassen", RECHTE.erfassen, true, "ccp-tanken"],
    ["PC mit Erfassen", RECHTE.erfassen, false, "ccp-fahrzeuge"],
    ["Handy ohne Erfassen", RECHTE.finanz, true, "ccp-fahrzeuge"],
  ])("Startansicht: %s", async (_n, rechte, narrow, tag) => {
    const { el } = await rahmen({ route: "/car_cost_pilot", rechte, narrow });
    expect(ansicht(el, tag)).toBeTruthy();
  });
});

describe("Fahrzeuge mit Tank", () => {
  const flotte = [benziner(1), benziner(2, ELEKTRO), benziner(3)];

  it.each(["tanken", "tankungen"])("%s bietet keine Elektrofahrzeuge an", async (kennung) => {
    const { el } = await rahmen({ route: adr(kennung), fahrzeuge: flotte });
    const namen = fahrzeugKnoepfe(el);
    expect(namen).toContain("Testwagen 1");
    expect(namen).toContain("Testwagen 3");
    expect(namen.some((n) => n.includes("Testwagen 2"))).toBe(false);
  });

  it.each(["tanken", "tankungen"])("%s ohne Fahrzeug mit Tank meldet es", async (kennung) => {
    const { el } = await rahmen({ route: adr(kennung), fahrzeuge: [benziner(2, ELEKTRO)] });
    expect(text(el)).toContain("Kein Fahrzeug zum Tanken.");
  });

  it("Kosten bietet das Elektrofahrzeug an", async () => {
    const { el } = await rahmen({ route: adr("kosten"), fahrzeuge: flotte });
    expect(fahrzeugKnoepfe(el).some((n) => n.includes("Testwagen 2"))).toBe(true);
  });

  it("war zuletzt ein Elektrofahrzeug gewählt, gilt in Energie das erste mit Tank", async () => {
    const { el } = await rahmen({ route: adr("kosten"), fahrzeuge: flotte });
    knopf(el, "Testwagen 2").click();
    await ruhe(4);
    setzeRoute(el, adr("tankungen"));
    await ruhe(8);
    expect(gedrueckt(el, "Testwagen 1")).toBe(true);
  });
});

describe("Merken der Fahrzeugwahl", () => {
  const flotte = [benziner(1), benziner(2), benziner(3)];

  it("gibt das zuletzt gewählte Fahrzeug an Energie und Kosten, nicht an Erfassen", async () => {
    const { el } = await rahmen({ route: adr("kosten"), fahrzeuge: flotte });
    knopf(el, "Testwagen 3").click();
    await ruhe(4);
    setzeRoute(el, adr("tankungen"));
    await ruhe(8);
    expect(gedrueckt(el, "Testwagen 3")).toBe(true);
    setzeRoute(el, adr("tanken"));
    await ruhe(8);
    expect(fahrzeugKnoepfe(el).length).toBe(3);
    expect(["Testwagen 1", "Testwagen 2", "Testwagen 3"].some((n) => gedrueckt(el, n))).toBe(false);
    setzeRoute(el, adr("kosten"));
    await ruhe(8);
    expect(gedrueckt(el, "Testwagen 3")).toBe(true);
  });

  it("beim Benutzerwechsel wird die Wahl vergessen", async () => {
    const { el, hass } = await rahmen({ route: adr("kosten"), fahrzeuge: flotte });
    knopf(el, "Testwagen 3").click();
    await ruhe(4);
    el.hass = { ...hass, user: { id: "u2", is_admin: false } };
    await ruhe(8);
    setzeRoute(el, adr("tankungen"));
    await ruhe(8);
    expect(gedrueckt(el, "Testwagen 3")).toBe(false);
  });
});

describe("Inaktive Fahrzeuge", () => {
  const flotte = [benziner(1), benziner(2, {}, { ende: "2025-01-01" })];

  it.each(["tanken", "tankungen", "kosten", "fahrzeuge"])("%s blendet sie standardmäßig aus", async (kennung) => {
    const { el } = await rahmen({ route: adr(kennung), fahrzeuge: [...flotte, benziner(3)] });
    expect(text(el)).not.toContain("Testwagen 2");
  });

  it("der Schalter unter Fahrzeuge zeigt sie dort und in der Auswahl der anderen Ansichten", async () => {
    const { el } = await rahmen({ route: adr("fahrzeuge"), fahrzeuge: [...flotte, benziner(3)] });
    const s = schalter(el, "Inaktive Fahrzeuge anzeigen");
    expect(s).toBeTruthy();
    expect(istAn(s)).toBe(false);
    umschalten(s);
    await ruhe(8);
    expect(text(el)).toContain("Testwagen 2");
    setzeRoute(el, adr("kosten"));
    await ruhe(8);
    expect(fahrzeugKnoepfe(el).some((n) => n.includes("Testwagen 2") && n.includes("(inaktiv)"))).toBe(true);
  });

  it("ein gerade gewähltes inaktives Fahrzeug bleibt in der Auswahl", async () => {
    const { el } = await rahmen({ route: adr("fahrzeuge"), fahrzeuge: [...flotte, benziner(3)] });
    umschalten(schalter(el, "Inaktive Fahrzeuge anzeigen"));
    await ruhe(8);
    setzeRoute(el, adr("kosten"));
    await ruhe(8);
    knopf(el, "Testwagen 2").click();
    await ruhe(6);
    setzeRoute(el, adr("fahrzeuge"));
    await ruhe(6);
    umschalten(schalter(el, "Inaktive Fahrzeuge anzeigen"));
    await ruhe(8);
    setzeRoute(el, adr("kosten"));
    await ruhe(8);
    expect(fahrzeugKnoepfe(el).some((n) => n.includes("Testwagen 2"))).toBe(true);
  });
});
