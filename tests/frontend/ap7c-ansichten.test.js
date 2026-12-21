// AP7c Teil C: Kachel und Kopf (14), Aktueller Wert (15), Kostenliste (19), Einstellungen (21). Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, ruhe, suche, text, wirfFehler } from "./hilfen.js";
import { knopf, schalter, AUSWAHL, uhr, uhrZurueck } from "./hilfen-erfassung.js";
import { antwortenDetail, benziner, detail, ELEKTRISCH, kachel, restwert } from "./hilfen-fahrzeuge.js";
import { adr, gedrueckt, rahmen, vorbereiten } from "./hilfen-ap7b.js";
import { offen } from "./hilfen-kosten.js";
import { eingabe, LAENDER } from "./hilfen-ap7c-b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const links = (el) => suche(el, "a").filter((a) => !a.closest("nav"));
const link = (el, name) => links(el).find((a) => a.textContent.trim() === name);

describe("Kachel und Kopf der Detailansicht", () => {
  it("test_p14 AB-01 die Kachel hat kein Band der Anteile, die Zahl bleibt", async () => {
    const { el } = await kachel();
    expect(suche(el, '[aria-label="Zusammensetzung der Kosten"]')).toEqual([]);
    expect(text(el)).toContain("43,3");
    for (const name of ["Versicherung", "Wertverlust 6"]) expect(text(el)).not.toContain(name);
  });

  const alt = (nr, name, ende) => benziner(nr, { name }, ende ? { ende: "2025-06-30" } : {});
  const GEMISCHT = () => [alt(1, "Musterkombi"), alt(2, "Altwagen", true), alt(3, "Stadtflitzer")];
  const reihenfolge = (t) =>
    ["Altwagen", "Musterkombi", "Stadtflitzer"].sort((a, b) => t.indexOf(a) - t.indexOf(b));

  it("test_p14 AB-30 inaktive Fahrzeuge stehen als eigene Gruppe am Ende, die aktiven bleiben an ihrem Platz", async () => {
    const { el } = await kachel({ fahrzeuge: GEMISCHT() });
    expect(text(el)).not.toContain("Altwagen");
    const aktiv = ["Musterkombi", "Stadtflitzer"].sort((a, b) => text(el).indexOf(a) - text(el).indexOf(b));
    schalter(el, "Inaktive Fahrzeuge anzeigen").click();
    await ruhe(10);
    expect(reihenfolge(text(el))).toEqual([...aktiv, "Altwagen"]);
    const t = text(el).replace("Inaktive Fahrzeuge anzeigen", "");
    expect(t).toContain("Inaktive Fahrzeuge");
    expect(t.indexOf("Inaktive Fahrzeuge")).toBeLessThan(t.indexOf("Altwagen"));
    schalter(el, "Inaktive Fahrzeuge anzeigen").click();
    await ruhe(10);
    expect(text(el)).not.toContain("Altwagen");
  });

  it.each(["tanken", "tankungen", "kosten"])("test_p14 AB-30 Fahrzeugwahl in %s: aktive zuerst, inaktive am Ende", async (route) => {
    const { el } = await rahmen({ route: adr(route), fahrzeuge: GEMISCHT() });
    const namen = suche(el, "button[aria-pressed], option")
      .map((b) => ["Altwagen", "Musterkombi", "Stadtflitzer"].find((n) => b.textContent.includes(n)))
      .filter(Boolean);
    expect(namen).toContain("Musterkombi");
    if (namen.includes("Altwagen")) expect(namen.at(-1)).toBe("Altwagen");
  });

  it.each([
    ["Kosten", "kosten/f1"],
    ["Tankungen", "tankungen/f1"],
  ])("test_p14 AB-06 der Link „%s“ wechselt die Ansicht ohne Dialog", async (name, ziel) => {
    const { el } = await detail();
    const a = link(el, name);
    expect(a, "Link im Kopf").toBeTruthy();
    expect(a.getAttribute("href")).toBe(adr(ziel));
    a.click();
    await ruhe(6);
    expect(window.location.pathname).toBe(adr(ziel));
    expect(suche(el, "dialog[open]")).toHaveLength(0);
  });

  it("test_p14 Elektrofahrzeug: Kosten ja, Tankungen nein", async () => {
    const { el } = await detail({ fahrzeuge: [benziner(1, ELEKTRISCH)] });
    expect(link(el, "Kosten")).toBeTruthy();
    expect(link(el, "Tankungen")).toBeUndefined();
  });

  it.each(["kosten", "tankungen"])("test_p14 %s wählt das Fahrzeug aus der Adresse, sonst das erste", async (route) => {
    const fahrzeuge = [benziner(1), benziner(2)];
    const gueltig = await rahmen({ route: adr(`${route}/f2`), fahrzeuge });
    expect(gedrueckt(gueltig.el, "Testwagen 2")).toBe(true);
    aufraeumen();
    window.localStorage.clear();
    const unbekannt = await rahmen({ route: adr(`${route}/f99`), fahrzeuge });
    expect(gedrueckt(unbekannt.el, "Testwagen 1")).toBe(true);
  });
});

describe("Aktueller Wert", () => {
  it("test_p15 AB-05 „Details“ zeigt Linie, Liste und Unterzeile ohne zweites Popup", async () => {
    const eintraege = [restwert(1, "2021-05-01", 2300000), restwert(2, "2026-10-01", 1900000)];
    const { el } = await detail({ antworten: { restwerte: { eintraege } } });
    knopf(el, "Details").click();
    await ruhe(8);
    const dialog = suche(el, "ccp-dialog")[0];
    const linie = suche(dialog, '[role="img"]');
    expect(linie).toHaveLength(1);
    expect(linie[0].getAttribute("aria-label")).toBeTruthy();
    expect(text(dialog)).toContain("Geschätzt aus 2 eingetragenen Werten");
    expect(text(dialog)).not.toContain("Als Tabelle");
    expect(suche(el, "dialog[open]")).toHaveLength(1);
  });
});

describe("Kostenliste", () => {
  const HINWEIS = "Offene Posten vorhanden";
  const mitOffenen = { kostenposten: (n) => ({ eintraege: n.status === "offen" ? [offen(1), offen(2)] : [] }) };
  const offenKnopf = (el) => suche(el, "button, a").find((b) => !b.closest("nav") && b.textContent.includes("Offene Posten ("));

  it("test_p19 AB-23 die Schaltfläche „Offene Posten (n)“ trägt Punkt und unsichtbaren Text", async () => {
    const { el } = await rahmen({ route: adr("kosten"), rechte: RECHTE.beides, antworten: mitOffenen });
    const k = offenKnopf(el);
    expect(k.textContent).toContain("Offene Posten (2)");
    expect(`${k.textContent} ${k.getAttribute("aria-label") ?? ""}`).toContain(HINWEIS);
  });

  it.each([
    ["ohne offene Posten", RECHTE.beides, {}],
    ["ohne Finanzdetails", RECHTE.erfassen, mitOffenen],
    ["bei fehlgeschlagener Abfrage", RECHTE.beides, { kostenposten: (n) => (n.status === "offen" ? wirfFehler("unbekannt", "x")(n) : { eintraege: [] }) }],
  ])("test_p19 %s: kein Punkt", async (_n, rechte, antworten) => {
    const { el } = await rahmen({ route: adr("kosten"), rechte, antworten });
    expect(text(el)).not.toContain(HINWEIS);
  });

  it("test_p19 AB-21 Kategorie ist ein Auswahlfeld in der Filterleiste vor der Tabelle", async () => {
    const zeilen = { kostenposten: { eintraege: [] } };
    const { el } = await rahmen({ route: adr("kosten"), rechte: RECHTE.beides, antworten: zeilen });
    const felder = suche(el, "ccp-auswahlfeld");
    const kategorie = felder.find((f) => eingabe(f) && `${f.beschriftung}`.includes("Kategorie"));
    expect(kategorie, "Auswahlfeld Kategorie").toBeTruthy();
    expect(`${eingabe(kategorie).value} ${eingabe(kategorie).placeholder} ${text(kategorie)}`).toContain("Alle Kategorien");
    expect(suche(el, "input[type=search]")).toEqual([]);
  });
});

describe("Einstellungen", () => {
  const antworten = (extra = {}) => ({
    eigene_einstellungen: { darstellung: "dunkel" },
    eigene_einstellung_speichern: {},
    einstellungen: { standard_land: "AT", standard_waehrung: "CHF", aufbewahrung_papierkorb_tage: 30, aufbewahrung_protokoll_monate: 24 },
    einstellungen_speichern: {},
    auswahllisten: { ...AUSWAHL, vorgaben: { land: "AT", waehrung: "CHF" } },
    ...extra,
  });
  const oeffne = (rechte, extra) =>
    rahmen({ route: adr("verwaltung"), rechte, antworten: antworten(extra), warteAuf: "Darstellung" });
  const wahl = (el, name) => knopf(el, name);
  const an = (b) => ["aria-pressed", "aria-checked"].some((a) => b.getAttribute(a) === "true");
  const auswahl = (el, name) => suche(el, "ccp-auswahlfeld").find((f) => `${f.beschriftung}`.startsWith(name));

  it("test_p21 AB-25 „Darstellung“ zeigt den gespeicherten Wert und speichert die Wahl sofort", async () => {
    const { el, aufrufe } = await oeffne(RECHTE.erfassen);
    expect(text(el)).toContain("Einstellungen");
    expect(an(wahl(el, "Dunkel"))).toBe(true);
    wahl(el, "Hell").click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "eigene_einstellung_speichern")).toMatchObject([{ schluessel: "darstellung", wert: "hell" }]);
    expect(an(wahl(el, "Hell"))).toBe(true);
    expect(wahl(el, "Automatisch (wie Home Assistant)")).toBeTruthy();
  });

  it("test_p21 Fehler beim Speichern: Meldung und alter Wert", async () => {
    const { el } = await oeffne(RECHTE.erfassen, { eigene_einstellung_speichern: wirfFehler("unbekannt", "x") });
    wahl(el, "Hell").click();
    await ruhe(8);
    expect(an(wahl(el, "Dunkel"))).toBe(true);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
  });

  it("test_p21 AB-24 Admin speichert Standardland und Standardwährung", async () => {
    const { el, aufrufe } = await oeffne(RECHTE.admin);
    expect(text(el)).toContain("Vorbelegung für neue Tankungen");
    const land = auswahl(el, "Standardland");
    const waehrung = auswahl(el, "Standardwährung");
    expect(eingabe(land).value).toContain("(AT)");
    expect(eingabe(waehrung).value).toContain("(CHF)");
    land.dispatchEvent(new CustomEvent("ccp-geaendert", { bubbles: true, composed: true, detail: { wert: LAENDER[0].schluessel } }));
    await ruhe(3);
    const speichern = suche(el, "button").filter((b) => b.textContent.trim() === "Speichern")[0];
    speichern.click();
    await ruhe(8);
    expect(JSON.stringify(aufrufeVon(aufrufe, "einstellungen_speichern"))).toContain(`"standard_land":"${LAENDER[0].schluessel}"`);
  });

  it("test_p21 ohne Adminrecht gibt es keine Standardwerte", async () => {
    const { el } = await oeffne(RECHTE.beides);
    expect(text(el)).not.toContain("Standardland");
  });
});
