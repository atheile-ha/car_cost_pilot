// AP7b Teil D1: Fahrzeugkachel (Pflichtprüfung 11). Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RECHTE, aufraeumen, aufrufeVon, alleElemente, suche, text, wirfFehler, ruhe } from "./hilfen.js";
import { schalter } from "./hilfen-erfassung.js";
import { adr, vorbereiten } from "./hilfen-ap7b.js";
import { ELEKTRISCH, benziner, kachel, kennzahlen, ohneKosten, vergleich } from "./hilfen-fahrzeuge.js";

beforeEach(() => vorbereiten());
afterEach(() => {
  vi.useRealTimers();
  aufraeumen();
});

const SCHAD = "<img src=x onerror=window.__ausgefuehrt=1>";

/** Passt auf die Dauer als eigenes Wort, damit „1 Monat“ nicht in „11 Monate“ gefunden wird. */
const als = (s) => new RegExp(`(^|[^\\d])${s}(?![\\p{L}\\d])`, "u");

describe("Inhalt der Kachel", () => {
  it("zeigt Name, Hersteller, Modell, Antrieb und Kennzeichen und ist ein Link auf die Detailansicht", async () => {
    const { el } = await kachel();
    const t = text(el);
    for (const teil of ["Testwagen 1", "Beispielwerk", "Modell 1", "XX-T 1"]) expect(t).toContain(teil);
    const link = suche(el, "a").find((a) => a.textContent.includes("Testwagen 1") && a.getAttribute("href")?.includes("fahrzeuge/"));
    expect(link.getAttribute("href")).toBe(adr("fahrzeuge/f1"));
    expect(link.textContent).toContain("Cent je Kilometer");
  });

  it("zeigt unter dem Namen die Zeile Hersteller Modell, Antrieb und darunter das Kennzeichen", async () => {
    const { el } = await kachel();
    const t = text(el).replace(/\s+/g, " ");
    const name = t.indexOf("Testwagen 1");
    const untertitel = t.indexOf("Beispielwerk Modell 1, Benzin");
    expect(t).not.toContain("Verbrenner");
    const kennzeichen = t.indexOf("XX-T 1");
    expect(name).toBeGreaterThan(-1);
    expect(untertitel).toBeGreaterThan(name);
    expect(kennzeichen).toBeGreaterThan(untertitel);
  });

  it("ein Fahrzeug ohne Kennzeichen zeigt die Kachel ohne leere Zeile", async () => {
    const { el } = await kachel({ fahrzeuge: [{ ...benziner(1), kennzeichen: null }] });
    expect(text(el)).toContain("Testwagen 1");
    expect(suche(el, ".kennzeichen")).toHaveLength(0);
  });

  it("zeigt Kilometerstand und km seit Übernahme ohne Einheit und lässt Übernahme und Kaufpreis weg", async () => {
    const { el } = await kachel();
    const t = text(el);
    expect(t).toContain("Kilometerstand");
    expect(t).toContain("62.000");
    expect(t).toContain("km seit Übernahme");
    expect(t).toContain("20.000");
    expect(t).not.toMatch(/Kaufpreis|Übernahme:|25\.999/);
    expect(t).not.toMatch(/\bnull\b|undefined|NaN/);
  });

  it("zeigt die Kosten je Kilometer mit einer Nachkommastelle, aus je_km und nicht aus der Summe der Anteile", async () => {
    const { el } = await kachel();
    expect(text(el)).toMatch(/43,3\s*Cent je Kilometer/);
  });

  it("holt die Kennzahlen mit genau einem Aufruf vergleich ohne fahrzeug_ids", async () => {
    const { aufrufe } = await kachel({ fahrzeuge: [benziner(1), benziner(2)] });
    expect(aufrufeVon(aufrufe, "vergleich")).toHaveLength(1);
    expect(aufrufeVon(aufrufe, "vergleich")[0].fahrzeug_ids).toBeUndefined();
    expect(aufrufeVon(aufrufe, "kennzahlen")).toEqual([]);
  });

  it("ordnet die Werte über fahrzeug_id zu, nicht über die Reihenfolge", async () => {
    const k1 = kennzahlen("f1", { km: { ...kennzahlen().km, km_aktuell: 11111, gefahren: 1000 } });
    const k2 = kennzahlen("f2", { km: { ...kennzahlen().km, km_aktuell: 22222, gefahren: 2000 } });
    const { el } = await kachel({ fahrzeuge: [benziner(1), benziner(2)], vergleichAntwort: vergleich([k2, k1]) });
    const kachelVon = (name) => suche(el, "a").find((a) => a.textContent.includes(name)).textContent;
    expect(kachelVon("Testwagen 1")).toContain("11.111");
    expect(kachelVon("Testwagen 2")).toContain("22.222");
  });

  it("ohne Kilometerstand steht weder null noch NaN in der Kachel", async () => {
    const k = kennzahlen("f1", { km: { ...kennzahlen().km, km_aktuell: null, gefahren: null } });
    const { el } = await kachel({ vergleichAntwort: vergleich([k]) });
    const t = text(el);
    expect(t).toContain("Testwagen 1");
    expect(t).not.toContain("62.000");
    expect(t).not.toMatch(/\bnull\b|undefined|NaN/);
  });

  it("rechts oben bleibt frei: kein Bild in der Kachel", async () => {
    const { el } = await kachel();
    expect(suche(el, "a img")).toEqual([]);
  });
});

describe("Besitzdauer", () => {
  const FAELLE = [
    [[0, 0], "0 Tage"],
    [[0, 1], "1 Tag"],
    [[0, 2], "2 Tage"],
    [[0, 29], "29 Tage"],
    [[1, 0], "1 Monat"],
    [[1, 1], "1 Monat, 1 Tag"],
    [[2, 5], "2 Monate, 5 Tage"],
    [[11, 30], "11 Monate, 30 Tage"],
    [[12, 0], "1 Jahr"],
    [[13, 1], "1 Jahr, 1 Monat, 1 Tag"],
    [[24, 2], "2 Jahre, 2 Tage"],
    [[25, 0], "2 Jahre, 1 Monat"],
    [[36, 0], "3 Jahre"],
  ];

  it.each(FAELLE)("%j wird zu %s", async (monate, erwartet) => {
    const k = kennzahlen("f1", { zeit: { besitztage: 1, besitzmonate: monate } });
    const { el } = await kachel({ vergleichAntwort: vergleich([k]) });
    expect(text(el)).toMatch(als(erwartet));
    expect(text(el)).toContain("In Besitz");
  });

  const ENGLISCH = [
    [[0, 0], "0 days"],
    [[0, 1], "1 day"],
    [[1, 1], "1 month, 1 day"],
    [[13, 1], "1 year, 1 month, 1 day"],
    [[24, 2], "2 years, 2 days"],
    [[36, 0], "3 years"],
  ];

  it.each(ENGLISCH)("englisch: %j wird zu %s", async (monate, erwartet) => {
    const k = kennzahlen("f1", { zeit: { besitztage: 1, besitzmonate: monate } });
    const { el } = await kachel({ vergleichAntwort: vergleich([k]), hass: { language: "en" } });
    expect(text(el)).toMatch(als(erwartet));
  });
});

describe("Zustände", () => {
  it("inaktive Fahrzeuge erscheinen nur mit dem Schalter, mit Marke und „Besitzdauer“", async () => {
    const inaktiv = benziner(2, {}, { ende: "2026-03-01" });
    const k = [kennzahlen("f1"), kennzahlen("f2", { beendet: true })];
    const { el, aufrufe } = await kachel({ rechte: RECHTE.finanz, fahrzeuge: [benziner(1), inaktiv], vergleichAntwort: vergleich(k) });
    expect(text(el)).not.toContain("Testwagen 2");
    expect(aufrufeVon(aufrufe, "fahrzeuge")[0].mit_beendeten).toBe(false);
    schalter(el, "Inaktive Fahrzeuge anzeigen").click();
    await vi.waitFor(() => expect(aufrufeVon(aufrufe, "fahrzeuge")).toHaveLength(2));
    expect(aufrufeVon(aufrufe, "fahrzeuge")[1].mit_beendeten).toBe(true);
    await ruhe(4);
    const t = suche(el, "a").find((a) => a.textContent.includes("Testwagen 2")).textContent;
    expect(t).toContain("inaktiv");
    expect(t).toContain("Besitzdauer");
    expect(t).not.toContain("In Besitz");
  });

  it("die Beschriftung des Schalters heißt „Inaktive Fahrzeuge anzeigen“ und nicht mehr „Beendete“", async () => {
    const { el } = await kachel();
    expect(schalter(el, "Inaktive Fahrzeuge anzeigen")).toBeTruthy();
    expect(text(el)).not.toContain("Beendete anzeigen");
  });

  // Systemzeit 2026-12-15 03:00 UTC = 2026-12-14 22:00 in New York: heute ist dort der 14.
  it.each([
    ["Beginn morgen", { beginn: "2026-12-15" }, true],
    ["Beginn heute", { beginn: "2026-12-14" }, false],
    ["Beginn gestern", { beginn: "2026-12-13" }, false],
  ])("geplant folgt der Zeitzone von Home Assistant: %s", async (_n, b, geplant) => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-12-15T03:00:00Z"));
    const { el } = await kachel({
      fahrzeuge: [benziner(1, {}, b)],
      vergleichAntwort: vergleich([kennzahlen("f1", { zeit: { besitztage: 0, besitzmonate: [0, 0] } })]),
      hass: { config: { time_zone: "America/New_York" } },
    });
    expect(text(el).includes("geplant")).toBe(geplant);
  });

  it("kein begonnener Besitz zeigt das Datum: ab 01.02.2027", async () => {
    const { el } = await kachel({
      fahrzeuge: [benziner(1, {}, { beginn: "2027-02-01" })],
      vergleichAntwort: vergleich([kennzahlen("f1", { zeit: { besitztage: 0, besitzmonate: [0, 0] }, km: { ...kennzahlen().km, gefahren: 0 } })]),
      hass: { config: { time_zone: "Europe/Berlin" } },
    });
    expect(text(el)).toContain("geplant");
    expect(text(el)).toContain("ab 01.02.2027");
  });

  it("ohne Besitz steht „Kein Besitz erfasst“", async () => {
    const { el } = await kachel({ fahrzeuge: [benziner(1, { besitz: null })], vergleichAntwort: vergleich([]) });
    expect(text(el)).toContain("Kein Besitz erfasst");
    expect(text(el)).not.toMatch(/\bnull\b|undefined|NaN/);
  });

  it("ohne gefahrene Kilometer steht „Noch keine Kosten je Kilometer“", async () => {
    const k = kennzahlen("f1", { km: { ...kennzahlen().km, gefahren: 0 } });
    k.kosten.je_km = { gesamt: null, gesamt_ohne_wertverlust: null };
    const { el } = await kachel({ vergleichAntwort: vergleich([k]) });
    expect(text(el)).toContain("Noch keine Kosten je Kilometer");
    expect(text(el)).not.toContain("Cent je Kilometer");
  });

  it("leere Liste", async () => {
    const { el } = await kachel({ fahrzeuge: [], vergleichAntwort: vergleich([]) });
    expect(text(el)).toContain("Noch keine Fahrzeuge erfasst.");
  });
});

describe("Hinweise zu den Kosten", () => {
  const mit = (code) => vergleich([kennzahlen("f1", { hinweise: [{ code, bezug_id: null }] })]);

  it("„Ohne Stromkosten“ nur mit stromverbrauch_nicht_berechnet", async () => {
    expect(text((await kachel({ vergleichAntwort: mit("stromverbrauch_nicht_berechnet") })).el)).toContain("Ohne Stromkosten");
    aufraeumen();
    expect(text((await kachel()).el)).not.toContain("Ohne Stromkosten");
  });

  it("„Ohne Wertverlust, aktueller Wert fehlt“ nur mit restwert_fehlt", async () => {
    expect(text((await kachel({ vergleichAntwort: mit("restwert_fehlt") })).el)).toContain("Ohne Wertverlust, aktueller Wert fehlt");
    aufraeumen();
    const andere = await kachel({ vergleichAntwort: mit("stromverbrauch_nicht_berechnet") });
    expect(text(andere.el)).not.toContain("Ohne Wertverlust");
  });
});

describe("Ohne Finanzdetails", () => {
  it("zeigt den Verbrauch statt der Kosten und kein Band", async () => {
    const { el } = await kachel({ rechte: RECHTE.erfassen, vergleichAntwort: vergleich([ohneKosten("f1")]) });
    expect(text(el)).toContain("6,60 L/100 km");
    expect(text(el)).not.toContain("Cent je Kilometer");
    expect(suche(el, '[aria-label="Zusammensetzung der Kosten"]')).toEqual([]);
  });

  it("bei Elektrofahrzeugen steht keine Zahl", async () => {
    const k = ohneKosten("f1");
    k.verbrauch.real_l_100km = null;
    const { el } = await kachel({ rechte: RECHTE.erfassen, fahrzeuge: [benziner(1, ELEKTRISCH)], vergleichAntwort: vergleich([k]) });
    expect(text(el)).not.toMatch(/L\/100 km|Cent je Kilometer|NaN|undefined|\bnull\b/);
  });

  it("sendet keine Befehle, die das Recht nicht erlaubt", async () => {
    const { aufrufe } = await kachel({ rechte: RECHTE.erfassen, vergleichAntwort: vergleich([ohneKosten("f1")]) });
    for (const name of ["verlauf", "kalenderjahre", "restwerte"]) expect(aufrufeVon(aufrufe, name)).toEqual([]);
  });
});

describe("Fehler von vergleich", () => {
  it("zeigt die Kacheln ohne Werte mit einem Hinweis", async () => {
    const { el } = await kachel({ antworten: { vergleich: wirfFehler("nicht_bereit", "Servertext") } });
    const t = text(el);
    expect(t).toContain("Testwagen 1");
    expect(t).not.toMatch(/Cent je Kilometer|Kilometerstand\s*62/);
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
  });
});

describe("Maskierung in der Kachel", () => {
  it.each([
    ["Name", { name: SCHAD }],
    ["Hersteller", { hersteller: SCHAD }],
    ["Modell", { modell: SCHAD }],
    ["Kennzeichen", { kennzeichen: SCHAD }],
  ])("%s wird als Text angezeigt", async (_n, felder) => {
    const { el } = await kachel({ fahrzeuge: [benziner(1, felder)] });
    expect(text(el)).toContain(SCHAD);
    expect(alleElemente(el).filter((e) => ["img", "script"].includes(e.localName) && e.getAttribute("src") === "x")).toEqual([]);
    expect(window.__ausgefuehrt).toBeUndefined();
  });

  it("auch in einem title und im Namen des Links entsteht kein Element", async () => {
    const { el } = await kachel({ fahrzeuge: [benziner(1, { name: SCHAD })] });
    expect(alleElemente(el).filter((e) => e.localName === "img")).toEqual([]);
    for (const e of alleElemente(el).filter((x) => x.hasAttribute("title") && x.getAttribute("title").includes("<"))) {
      expect(e.getAttribute("title")).toContain(SCHAD);
    }
  });
});

describe("Fehler beim Laden der Fotos", () => {
  it("test_p07_kacheln_erscheinen_auch_ohne_fotos", async () => {
    const { el } = await kachel({ antworten: { fahrzeugbilder_klein: () => wirfFehler("unknown_error", "x") } });
    await ruhe(8);
    expect(text(el)).toContain("Testwagen 1");
    expect(suche(el, "img")).toHaveLength(0);
  });
});
