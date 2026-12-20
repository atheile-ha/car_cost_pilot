// AP7b B3: Ablauf der Navigation im Panel (ersetzt die Navigationsteile von panel.test.js: Rechte-Matrix, Navigation).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { alleElemente, aufraeumen, aufruftypen, RECHTE, setzeRoute, suche, text, warte } from "./hilfen.js";
import { adr, navTexte, rahmen, vorbereiten } from "./hilfen-ap7b.js";
import { benziner } from "./hilfen-erfassung.js";
import { antwortenDetail, kennzahlen, ohneKosten } from "./hilfen-fahrzeuge.js";

beforeEach(vorbereiten);
afterEach(aufraeumen);

const link = (el, wort) => suche(el, "nav a").find((a) => a.textContent.includes(wort));

describe("Rechte-Matrix: Befehle beim Start und Kaufpreis", () => {
  const KAUFPREIS = "12.345,00";
  const mitPreis = (r) => {
    const f = benziner(1);
    if (!r.finanzdetails) delete f.besitz.kaufpreis_cent;
    else f.besitz.kaufpreis_cent = 1234500;
    return f;
  };

  it.each([
    ["Admin", RECHTE.admin, true],
    ["nur Erfassen", RECHTE.erfassen, false],
    ["nur Finanzdetails", RECHTE.finanz, true],
    ["Erfassen und Finanzdetails", RECHTE.beides, true],
  ])("%s: Kaufpreis nie auf der Kachel (D1), in der Detailansicht nur mit Finanzdetails (sichtbar=%s)", async (_n, rechte, sichtbar) => {
    const kachelAnsicht = await rahmen({ rechte, fahrzeuge: [mitPreis(rechte)], route: adr("fahrzeuge"), warteAuf: "Testwagen 1" });
    expect(text(kachelAnsicht.el)).not.toContain(KAUFPREIS);
    aufraeumen();
    const f = mitPreis(rechte);
    const { el } = await rahmen({
      rechte,
      fahrzeuge: [f],
      route: adr(`fahrzeuge/${f.id}`),
      antworten: antwortenDetail({ k: rechte.finanzdetails ? kennzahlen(f.id) : ohneKosten(f.id) }),
      warteAuf: "Testwagen 1",
    });
    expect(text(el).includes(KAUFPREIS)).toBe(sichtbar);
  });

  it("nur Verwalten ruft nie fahrzeuge ab", async () => {
    const { aufrufe } = await rahmen({ rechte: RECHTE.verwalten, route: adr("verwaltung") });
    expect(aufruftypen(aufrufe)).not.toContain("fahrzeuge");
    expect(aufruftypen(aufrufe)).toContain("rechte");
  });

  it("Ansichten erhalten nie hass und keine internen HA-Komponenten", async () => {
    const { el } = await rahmen({ route: adr("fahrzeuge"), warteAuf: "Testwagen 1" });
    for (const kind of alleElemente(el)) expect(kind.hass).toBeUndefined();
    expect(alleElemente(el).filter((e) => e.localName.startsWith("ha-"))).toEqual([]);
    expect(suche(el, "nav")).toHaveLength(1);
  });
});

describe("Navigation", () => {
  it("Direktaufruf einer erlaubten Ansicht markiert deren Eintrag", async () => {
    const { el } = await rahmen({ route: adr("kosten") });
    expect(link(el, "Kosten").getAttribute("aria-current")).toBe("page");
    expect(link(el, "Fahrzeuge").hasAttribute("aria-current")).toBe(false);
    expect(link(el, "Kosten").getAttribute("href")).toMatch(/^\/car_cost_pilot\/[^/]+$/);
  });

  it("unbekannte Kennung: erste erlaubte Ansicht, Adresse ersetzt statt angehängt", async () => {
    const ersetzen = vi.spyOn(history, "replaceState");
    const anhaengen = vi.spyOn(history, "pushState");
    const { el } = await rahmen({ route: "/car_cost_pilot/gibt-es-nicht" });
    expect(navTexte(el).length).toBeGreaterThan(0);
    expect(suche(el, "nav a").filter((a) => a.getAttribute("aria-current") === "page")).toHaveLength(1);
    expect(ersetzen).toHaveBeenCalled();
    expect(anhaengen).not.toHaveBeenCalled();
  });

  it("nicht erlaubte Ansicht: erste erlaubte, nicht in der Navigation, nicht abgerufen", async () => {
    const { el, aufrufe } = await rahmen({ rechte: RECHTE.erfassen, route: adr("verwaltung") });
    expect(link(el, "Einstellungen")).toBeUndefined();
    expect(link(el, "Mehr")).toBeUndefined();
    expect(text(el)).not.toContain("Papierkorb");
    expect(aufruftypen(aufrufe)).not.toContain("einstellungen");
  });

  it("Klick auf einen Eintrag hängt die Adresse an und meldet location-changed", async () => {
    const { el } = await rahmen({ route: adr("fahrzeuge") });
    const anhaengen = vi.spyOn(history, "pushState");
    const gemeldet = [];
    window.addEventListener("location-changed", (e) => gemeldet.push(e));
    const ziel = link(el, "Kosten");
    ziel.click();
    expect(anhaengen).toHaveBeenCalled();
    expect(String(anhaengen.mock.calls[0][2])).toBe(ziel.getAttribute("href"));
    expect(gemeldet).toHaveLength(1);
    expect(gemeldet[0].detail.replace).toBe(false);
  });

  it("Zurück-Knopf: neue route wechselt die Ansicht", async () => {
    const { el } = await rahmen({ route: adr("fahrzeuge") });
    setzeRoute(el, adr("kosten"));
    await warte(el, () => suche(el, "ccp-kosten").length === 1);
    expect(link(el, "Kosten").getAttribute("aria-current")).toBe("page");
    setzeRoute(el, adr("fahrzeuge"));
    await warte(el, () => suche(el, "ccp-kosten").length === 0);
    expect(link(el, "Fahrzeuge").getAttribute("aria-current")).toBe("page");
  });

  it.each([
    ["narrow", true, "docked", true],
    ["Seitenleiste immer verborgen", false, "always_hidden", true],
    ["breit mit Seitenleiste", false, "docked", false],
  ])("Menüknopf: %s", async (_n, narrow, dock, erwartet) => {
    const { el } = await rahmen({ narrow, hass: { dockedSidebar: dock } });
    const gemeldet = [];
    document.addEventListener("hass-toggle-menu", (e) => gemeldet.push(e));
    for (const knopf of suche(el, "button")) knopf.click();
    expect(gemeldet.length > 0).toBe(erwartet);
    if (erwartet) {
      expect(gemeldet[0].bubbles).toBe(true);
      expect(gemeldet[0].composed).toBe(true);
    }
  });
});
