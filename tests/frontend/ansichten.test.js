// AP6 Teil C: Ansichten, Anzeigeformate, Texte (Pflichtprüfungen 7 und 11).
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import {
  RECHTE,
  aufraeumen,
  aufrufeVon,
  alleElemente,
  besitz,
  erzeugeHass,
  fahrzeug,
  oeffne,
  suche,
  text,
  warte,
  wirfFehler,
} from "./hilfen.js";
import { vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => vorbereiten());
beforeAll(() => {
  // Ein reines Datum darf sich auch bei einer westlichen Prozess-Zeitzone nicht verschieben.
  process.env.TZ = "America/New_York";
});
afterEach(() => {
  vi.useRealTimers();
  aufraeumen();
});

async function zeige(f, optionen = {}) {
  const { hass, aufrufe } = erzeugeHass({
    antworten: { fahrzeuge: { eintraege: Array.isArray(f) ? f : [f] } },
    config: { time_zone: "America/New_York" },
    ...optionen,
  });
  const el = await oeffne(hass);
  await warte(el, (t) => t.includes("Testwagen") || t.includes("<"));
  return { el, aufrufe, hass };
}

// ------------------------------------------------------------ Pflichtprüfung 7
const SCHAD = "<img src=x onerror=window.__ausgefuehrt=1>";
const SKRIPT = "<script>window.__ausgefuehrt=1</script>";

describe("Maskierung", () => {
  it.each([
    ["Name", { name: SCHAD }],
    ["Name als Skript", { name: SKRIPT }],
    ["Hersteller", { name: "Testwagen", hersteller: SCHAD }],
    ["Modell", { name: "Testwagen", modell: SKRIPT }],
    ["Kennzeichen", { name: "Testwagen", kennzeichen: SCHAD }],
  ])("%s wird als Text angezeigt", async (_n, felder) => {
    const { el } = await zeige(fahrzeug(1, besitz(), felder));
    const wert = Object.values(felder).find((v) => v.startsWith("<"));
    expect(text(el)).toContain(wert);
    expect(alleElemente(el).filter((e) => ["img", "script"].includes(e.localName))).toEqual([]);
    expect(window.__ausgefuehrt).toBeUndefined();
  });

  it("Servertext eines Fehlers wird als Text angezeigt", async () => {
    const { hass } = erzeugeHass({
      antworten: { fahrzeuge: wirfFehler("invalid_format", SKRIPT) },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes(SKRIPT));
    expect(alleElemente(el).filter((e) => ["img", "script"].includes(e.localName))).toEqual([]);
  });
});

// ------------------------------------------------------------ Ansicht Fahrzeuge
describe("Fahrzeuge", () => {
  it("zeigt alle Angaben in Klartext", async () => {
    const { el } = await zeige(fahrzeug(1, besitz({ km_beginn: 12345 })));
    const t = text(el);
    for (const teil of ["Testwagen 1", "Beispielwerk", "Modell 1", "XX-T 1", "2019", "12.345"]) {
      expect(t).toContain(teil);
    }
    expect(t).not.toContain("elektrisch,");
    expect(t).not.toMatch(/\bnull\b|undefined|NaN/);
  });

  it("lässt leere Angaben weg", async () => {
    const { el } = await zeige(
      fahrzeug(1, besitz(), { kennzeichen: null, baujahr: null, hersteller: "", modell: null }),
    );
    const t = text(el);
    expect(t).toContain("Testwagen 1");
    expect(t).not.toMatch(/\bnull\b|undefined|NaN/);
    expect(t).not.toContain("2019");
  });

  it.each([
    ["Kraftstoff fehlt", { kraftstoffart: null }],
    ["Antrieb fehlt", { antrieb: "" }],
    ["Antrieb und Kraftstoff fehlen", { antrieb: null, kraftstoffart: null }],
  ])("lässt leere Angaben weg: %s, ohne Trennzeichen oder leere Absätze", async (_n, felder) => {
    const { el } = await zeige(fahrzeug(1, besitz(), felder));
    expect(text(el)).toContain("Testwagen 1");
    expect(text(el)).not.toMatch(/\bnull\b|undefined|NaN/);
    expect(text(el)).not.toContain("·");
    expect(suche(el, "article p").filter((p) => p.textContent.trim() === "")).toEqual([]);
  });

  it("lässt leere Angaben der Übernahme weg: Kilometerstand fehlt", async () => {
    const { el } = await zeige(fahrzeug(1, besitz({ km_beginn: null })));
    expect(text(el)).toContain("Übernahme");
    expect(text(el)).not.toMatch(/\bnull\b|undefined|NaN|\bkm\b/);
  });

  it("leere Liste", async () => {
    const { hass } = erzeugeHass({ antworten: { fahrzeuge: { eintraege: [] } } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Noch keine Fahrzeuge erfasst."));
  });

  it("Beendete anzeigen: Standard aus, Schalter sendet mit_beendeten", async () => {
    const { el, aufrufe } = await zeige(fahrzeug(1, besitz()));
    expect(aufrufeVon(aufrufe, "fahrzeuge")[0].mit_beendeten).toBe(false);
    const schalter = suche(el, "input, [role=switch]");
    expect(schalter).toHaveLength(1);
    schalter[0].click();
    await vi.waitFor(() => expect(aufrufeVon(aufrufe, "fahrzeuge")).toHaveLength(2));
    expect(aufrufeVon(aufrufe, "fahrzeuge")[1].mit_beendeten).toBe(true);
  });

  it("Kaufpreis fehlt in der Antwort: weder Wert noch Beschriftung noch Hinweis", async () => {
    const b = besitz();
    delete b.kaufpreis_cent;
    const { el } = await zeige(fahrzeug(1, b));
    expect(text(el)).not.toMatch(/Kaufpreis|€|Finanz|Berechtigung/);
  });

  it("ohne Besitz keine Übernahme- und Preisangaben", async () => {
    const { el } = await zeige(fahrzeug(1, null));
    expect(text(el)).toContain("kein Besitz erfasst");
    expect(text(el)).not.toMatch(/Kaufpreis|€|\bnull\b/);
  });
});

// ------------------------------------------------------------ Pflichtprüfung 11
// Systemzeit 2026-12-15 03:00 UTC = 2026-12-14 22:00 in New York: heute ist dort der 14.
const ZUSTAND = [
  ["ohne Besitz", null, "kein Besitz erfasst"],
  ["Beginn morgen", { beginn: "2026-12-15" }, "geplant"],
  ["Beginn heute", { beginn: "2026-12-14" }, "aktiv"],
  ["Beginn gestern, kein Ende", { beginn: "2026-12-13" }, "aktiv"],
  ["Ende morgen", { beginn: "2020-01-01", ende: "2026-12-15" }, "aktiv"],
  ["Ende heute", { beginn: "2020-01-01", ende: "2026-12-14" }, "beendet"],
  ["Ende gestern", { beginn: "2020-01-01", ende: "2026-12-13" }, "beendet"],
  ["Ende geplant in der Vergangenheit", { beginn: "2020-01-01", ende: "2026-12-13", ende_geplant: 1 }, "aktiv"],
  ["Beginn morgen mit Ende", { beginn: "2026-12-15", ende: "2026-12-20" }, "geplant"],
];

describe("Zustand", () => {
  it.each(ZUSTAND)("%s", async (_n, b, erwartet) => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-12-15T03:00:00Z"));
    const { el } = await zeige(fahrzeug(1, b === null ? null : besitz(b)));
    const t = text(el);
    expect(t).toContain(erwartet);
    for (const anderer of ["kein Besitz erfasst", "geplant", "beendet", "aktiv"]) {
      if (anderer !== erwartet) expect(t).not.toContain(anderer);
    }
  });
});

describe("Beträge", () => {
  it.each([
    [0, /0,00\s?€/],
    [-12345, /[-−]123,45\s?€/],
    [123456789, /1\.234\.567,89\s?€/],
    [5, /0,05\s?€/],
  ])("Cent %s", async (cent, muster) => {
    const { el } = await zeige(fahrzeug(1, besitz({ kaufpreis_cent: cent })));
    expect(text(el)).toMatch(muster);
  });

  it("englisch: Zahlen und Währung", async () => {
    const { el } = await zeige(fahrzeug(1, besitz({ kaufpreis_cent: 123456789 })), {
      language: "en",
    });
    expect(text(el)).toMatch(/€\s?1,234,567\.89/);
  });

  it("null als Betrag erscheint nicht als Zahl", async () => {
    const { el } = await zeige(fahrzeug(1, besitz({ kaufpreis_cent: null })));
    expect(text(el)).not.toMatch(/\bnull\b|NaN|undefined|0,00/);
  });
});

describe("Datum", () => {
  it("ein reines Datum verschiebt sich nicht (Deutsch)", async () => {
    const { el } = await zeige(fahrzeug(1, besitz({ beginn: "2026-03-01" })));
    expect(text(el)).toMatch(/\b0?1\.\s?(0?3\.|März)\s?2026/);
    expect(text(el)).not.toMatch(/28\.\s?(0?2\.|Februar)/);
  });

  it("ein reines Datum verschiebt sich nicht (Englisch)", async () => {
    const { el } = await zeige(fahrzeug(1, besitz({ beginn: "2026-03-01" })), { language: "en" });
    expect(text(el)).toMatch(/3\/1\/2026|Mar(ch)? 1, 2026/);
    expect(text(el)).not.toMatch(/2\/28\/2026|Feb(ruary)? 28/);
  });

  it("Heute folgt der Zeitzone von Home Assistant, nicht der des Rechners", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-12-14T23:30:00Z"));
    const { el } = await zeige(fahrzeug(1, besitz({ beginn: "2026-12-15" })), {
      config: { time_zone: "Europe/Berlin" },
    });
    expect(text(el)).toContain("aktiv");
  });
});

// ------------------------------------------------------------ Verwaltung, Texte
describe("Verwaltung", () => {
  it("zeigt Version, Papierkorb und Protokoll nur lesend", async () => {
    const { hass } = erzeugeHass({ rechte: RECHTE.verwalten });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Papierkorb"));
    const t = text(el);
    for (const teil of ["Version", "0.6.0", "Papierkorb", "41", "Protokoll", "17"]) {
      expect(t).toContain(teil);
    }
    expect(t).not.toMatch(/folgt|follow/i);
    expect(suche(el, "input, button, select, textarea")).toEqual([]);
  });

  it("Fehler beim Laden der Einstellungen", async () => {
    const { hass } = erzeugeHass({
      rechte: RECHTE.verwalten,
      antworten: { einstellungen: wirfFehler("nicht_bereit", "x") },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Car Cost Pilot ist nicht geladen."));
  });
});

describe("Texte", () => {
  it("de und en haben dieselben Schlüssel", async () => {
    const texte = await import("../../custom_components/car_cost_pilot/frontend/texte.js");
    expect(Object.keys(texte.en).sort()).toEqual(Object.keys(texte.de).sort());
    for (const schluessel of Object.keys(texte.de)) {
      expect(String(texte.en[schluessel]).length).toBeGreaterThan(0);
    }
  });

  it("Sprache beginnend mit de wählt Deutsch, sonst Englisch", async () => {
    const { hass } = erzeugeHass({ rechte: RECHTE.ohne, language: "de-AT" });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Kein Zugriff. Ein Administrator kann dich freischalten."));
    el.remove();
    const englisch = erzeugeHass({ rechte: RECHTE.ohne, language: "fr" });
    const el2 = await oeffne(englisch.hass);
    await warte(el2, (t) => t.length > 5 && !t.includes("Kein Zugriff"));
  });
});
