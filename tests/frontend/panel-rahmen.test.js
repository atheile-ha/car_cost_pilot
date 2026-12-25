// AP7b Teil B3 und AP7c B5 (Pflichtprüfungen 19 und 20): Navigation, schmal, dunkel, Adressen, Fahrzeuge mit Tank, Fahrzeugwahl.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufschiebbar, beobachter,groesse, RECHTE, ruhe, setzeRoute, suche, text, wirfFehler } from "./hilfen.js";
import { benziner, knopf, schalter, istAn, umschalten } from "./hilfen-erfassung.js";
import { adr, ansicht, ELEKTRO, fahrzeugKnoepfe, gedrueckt, navTexte, rahmen, vorbereiten } from "./hilfen-ap7b.js";
import { offen } from "./hilfen-kosten.js";

beforeEach(vorbereiten);
afterEach(aufraeumen);

const NAV_VOLL = ["Fahrzeuge", "Erfassen", "Energie", "Kosten", "Einstellungen"];

describe("Navigation nach Rechten", () => {
  it.each([
    ["Admin", RECHTE.admin, NAV_VOLL],
    ["nur Erfassen", RECHTE.erfassen, NAV_VOLL],
    ["nur Finanzdetails", RECHTE.finanz, ["Fahrzeuge", "Energie", "Kosten", "Einstellungen"]],
    ["Erfassen und Finanzdetails", RECHTE.beides, NAV_VOLL],
    ["nur Verwalten", RECHTE.verwalten, ["Einstellungen"]],
  ])("test_p20 %s: Einträge in fester Reihenfolge, ohne Mehr und Offene Posten", async (_name, rechte, erwartet) => {
    const { el } = await rahmen({ rechte, route: adr(rechte.erfassen || rechte.finanzdetails ? "fahrzeuge" : "verwaltung") });
    expect(navTexte(el)).toEqual(erwartet);
  });

  it("am Handy dieselben Einträge wie am PC", async () => {
    const pc = await rahmen({ narrow: false });
    const handy = await rahmen({ narrow: true });
    expect(navTexte(handy.el)).toEqual(navTexte(pc.el));
    expect(navTexte(handy.el)).toEqual(NAV_VOLL);
  });

  it("die Adressen der Einträge behalten ihre Kennungen", async () => {
    const { el } = await rahmen({});
    const hrefs = suche(el, "nav a").map((a) => a.getAttribute("href"));
    expect(hrefs).toEqual(["fahrzeuge", "tanken", "tankungen", "kosten", "verwaltung"].map(adr));
  });

  it("test_p20 die alte Adresse mehr führt auf die Startansicht", async () => {
    const { el } = await rahmen({ route: adr("mehr") });
    expect(ansicht(el, "ccp-fahrzeuge")).toBeTruthy();
    expect(ansicht(el, "ccp-mehr")).toBeUndefined();
  });

  it("test_p20 Offene Posten bleibt eine Ansicht außerhalb der Navigation und markiert Kosten", async () => {
    const { el } = await rahmen({ route: adr("offen"), rechte: RECHTE.beides });
    expect(ansicht(el, "ccp-offen")).toBeTruthy();
    const aktuell = suche(el, "nav a").filter((a) => a.getAttribute("aria-current") === "page");
    expect(aktuell.map((a) => a.getAttribute("href"))).toEqual([adr("kosten")]);
  });

  it("der Eintrag der aktuellen Ansicht ist markiert", async () => {
    const { el } = await rahmen({ route: adr("kosten") });
    const aktuell = suche(el, "nav a").filter((a) => a.getAttribute("aria-current") === "page");
    expect(aktuell.map((a) => a.textContent.trim())).toEqual(["Kosten"]);
  });
});

describe("Hinweis auf offene Posten am Eintrag Kosten", () => {
  const HINWEIS = "Offene Posten vorhanden";
  const kostenLink = (el) => suche(el, "nav a").find((a) => a.getAttribute("href") === adr("kosten"));
  const mitOffenen = { kostenposten: (n) => ({ eintraege: n.status === "offen" ? [offen(1)] : [] }) };

  it("test_p19 mit offenem Posten trägt der Reiter keinen Hinweis (AB-42)", async () => {
    const { el } = await rahmen({ rechte: RECHTE.beides, antworten: mitOffenen });
    expect(kostenLink(el).textContent.trim()).toBe("Kosten");
    expect(kostenLink(el).textContent).not.toContain(HINWEIS);
  });

  it.each([
    ["ohne offenen Posten", RECHTE.beides, {}],
    ["nur mit Erfassen", RECHTE.erfassen, mitOffenen],
    ["nur mit Finanzdetails", RECHTE.finanz, mitOffenen],
    ["bei fehlgeschlagenem Abruf", RECHTE.beides, { kostenposten: wirfFehler("unbekannt", "x") }],
  ])("test_p19 %s: kein Hinweis und keine Fehlermeldung", async (_name, rechte, antworten) => {
    const { el } = await rahmen({ rechte, antworten });
    expect(kostenLink(el).textContent.trim()).toBe("Kosten");
    expect(text(el)).not.toContain(HINWEIS);
    expect(suche(el, '[role="alert"]')).toEqual([]);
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

  // Eigene Farben nur bei Abweichung vom Thema von Home Assistant.
  it.each([
    ["hell", true, false, "hell"],
    ["dunkel", false, true, "dunkel"],
    ["dunkel", true, true, null],
  ])("test_p21 Einstellung %s bei darkMode=%s: dunkel=%s", async (darstellung, darkMode, dunkel, eigen) => {
    const { el } = await rahmen({ hass: { themes: { darkMode } }, antworten: { eigene_einstellungen: { darstellung } } });
    expect(Boolean(el.dunkel)).toBe(dunkel);
    expect(el.getAttribute("eigen")).toBe(eigen);
  });

  it("test_p21 eine späte Darstellung des vorigen Benutzers wird verworfen", async () => {
    const spaet = aufschiebbar();
    let abrufe = 0;
    const eigene = () => (abrufe++ === 0 ? spaet.versprechen : { darstellung: "auto" });
    const { el, hass } = await rahmen({ antworten: { eigene_einstellungen: eigene } });
    el.hass = { ...hass, user: { id: "u2", is_admin: false } };
    await ruhe(8);
    spaet.aufloesen({ darstellung: "dunkel" });
    await ruhe(8);
    expect(abrufe).toBe(2);
    expect(Boolean(el.dunkel)).toBe(false);
  });

  it("test_p19 eine späte Zählung des vorigen Benutzers setzt keinen Hinweis", async () => {
    const spaet = aufschiebbar();
    let zaehlungen = 0;
    const kostenposten = (n) => {
      if (n.status !== "offen") return { eintraege: [] };
      return zaehlungen++ === 0 ? spaet.versprechen : { eintraege: [] };
    };
    const { el, hass } = await rahmen({ rechte: RECHTE.beides, antworten: { kostenposten } });
    el.hass = { ...hass, user: { id: "u2", is_admin: false } };
    await ruhe(8);
    spaet.aufloesen({ eintraege: [offen(1)] });
    await ruhe(8);
    expect(zaehlungen).toBe(2);
    expect(text(el)).not.toContain("Offene Posten vorhanden");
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
    const { el } = await rahmen({ route: adr("offen"), rechte: RECHTE.erfassen });
    expect(ansicht(el, "ccp-offen")).toBeUndefined();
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

  it("tanken bietet auch Elektrofahrzeuge an (AB-41)", async () => {
    const { el } = await rahmen({ route: adr("tanken"), fahrzeuge: flotte });
    const namen = fahrzeugKnoepfe(el);
    expect(namen).toContain("Testwagen 1");
    expect(namen).toContain("Testwagen 3");
    expect(namen.some((n) => n.includes("Testwagen 2"))).toBe(true);
  });

  it("Energie bietet auch Elektrofahrzeuge an", async () => {
    const { el } = await rahmen({ route: adr("tankungen"), fahrzeuge: flotte });
    expect(fahrzeugKnoepfe(el).some((n) => n.includes("Testwagen 2"))).toBe(true);
  });

  it("tanken mit nur einem Elektrofahrzeug meldet kein fehlendes Fahrzeug (AB-41)", async () => {
    const { el } = await rahmen({ route: adr("tanken"), fahrzeuge: [benziner(2, ELEKTRO)] });
    expect(text(el)).not.toContain("Kein Fahrzeug zum Tanken.");
    expect(text(el)).toContain("kWh");
  });

  it("Energie mit nur einem Elektrofahrzeug zeigt die Ansicht mit dem Hinweis zu den Stromkosten", async () => {
    const { el } = await rahmen({ route: adr("tankungen"), fahrzeuge: [benziner(2, ELEKTRO)] });
    await ruhe(8);
    expect(text(el)).not.toContain("Kein Fahrzeug zum Tanken.");
    expect(text(el)).toContain("Stromkosten zählen noch nicht in den Kosten je Kilometer");
  });

  it("Kosten bietet das Elektrofahrzeug an", async () => {
    const { el } = await rahmen({ route: adr("kosten"), fahrzeuge: flotte });
    expect(fahrzeugKnoepfe(el).some((n) => n.includes("Testwagen 2"))).toBe(true);
  });

  it("war zuletzt ein Elektrofahrzeug gewählt, bleibt es in Energie gewählt", async () => {
    const { el } = await rahmen({ route: adr("kosten"), fahrzeuge: flotte });
    knopf(el, "Testwagen 2").click();
    await ruhe(4);
    setzeRoute(el, adr("tankungen"));
    await ruhe(8);
    expect(gedrueckt(el, "Testwagen 2")).toBe(true);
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
