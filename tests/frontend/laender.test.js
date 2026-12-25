// AP7c Teil B1, Pflichtprüfung 8: Länder und Währungen (Namen aus Intl, feste Codeliste).
// Festlegung: `laenderEintraege(sprache, { oben, zusaetzlich })` und `waehrungsEintraege(sprache, { oben, zusaetzlich })`
// liefern `[{ schluessel, text, code }]`; `oben` sind Codes, die zuerst stehen; `zusaetzlich` sind Codes aus
// bestehenden Datensätzen, die nicht in der Liste stehen.
import { describe, expect, it } from "vitest";
import {
  LAENDER_CODES,
  laenderEintraege,
  waehrungsEintraege,
} from "../../custom_components/car_cost_pilot/frontend/laender.js";

const text = (liste, schluessel) => liste.find((e) => e.schluessel === schluessel)?.text;

describe("P8 Länder und Währungen", () => {
  it("P8 die Codeliste ist fest, zweistellig und ohne Doppelte", () => {
    expect(LAENDER_CODES.length).toBeGreaterThan(200);
    expect(new Set(LAENDER_CODES).size).toBe(LAENDER_CODES.length);
    for (const c of LAENDER_CODES) expect(c).toMatch(/^[A-Z]{2}$/);
    expect(LAENDER_CODES).toEqual(expect.arrayContaining(["DE", "AT", "CH", "US"]));
  });

  it("P8 Länder in Deutsch heißen „Deutschland (DE)“", () => {
    const liste = laenderEintraege("de");
    expect(text(liste, "DE")).toBe("Deutschland (DE)");
    expect(text(liste, "AT")).toBe("Österreich (AT)");
  });

  it("P8 Länder in Englisch heißen „Germany (DE)“", () => {
    const liste = laenderEintraege("en");
    expect(text(liste, "DE")).toBe("Germany (DE)");
    expect(text(liste, "CH")).toBe("Switzerland (CH)");
  });

  it("P8 Währungen in Deutsch und Englisch mit Code", () => {
    expect(text(waehrungsEintraege("de"), "EUR")).toBe("Euro (EUR)");
    expect(text(waehrungsEintraege("de"), "USD")).toBe("US-Dollar (USD)");
    expect(text(waehrungsEintraege("en"), "USD")).toBe("US Dollar (USD)");
  });

  it("P8 ein unbekannter Code erscheint mit dem Code", () => {
    const liste = laenderEintraege("de", { zusaetzlich: ["QQ"] });
    const eintrag = liste.find((e) => e.schluessel === "QQ");
    expect(eintrag).toBeTruthy();
    expect(eintrag.text).toContain("QQ");
  });

  it("P8 Standard und zuletzt Benutztes stehen oben", () => {
    const liste = laenderEintraege("de", { oben: ["CH", "DE"] });
    expect(liste.slice(0, 2).map((e) => e.schluessel)).toEqual(["CH", "DE"]);
    expect(liste.filter((e) => e.schluessel === "CH")).toHaveLength(1);
  });
});
