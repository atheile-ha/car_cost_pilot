// Tabelle C2 (AP7a): gemeinsame Fälle für die Tests von eingabe.js in verschiedenen Gerätezeitzonen.
// Die Namen der Funktionen sind eine Auslegung der Spezifikation (sie nennt nur die Regeln).
import { describe, expect, it } from "vitest";

export const ADRESSE = "../../custom_components/car_cost_pilot/frontend/eingabe.js";

export const BETRAG = [
  ["61,45", 6145],
  ["61.45", 6145],
  ["61", 6100],
  ["61,4", 6140],
  ["0", 0],
  ["0,00", 0],
  ["0,01", 1],
  ["1,15", 115],
  ["0,29", 29],
  ["4,35", 435],
  ["8,2", 820],
  ["19,99", 1999],
  ["99999,99", 9999999],
];
export const BETRAG_UNGUELTIG = [
  "",
  "abc",
  "12,345",
  "12.345",
  "1.234,56",
  "1,234.56",
  "1 234,56",
  "12,34,5",
  "1e3",
  "0x10",
  "NaN",
  "Infinity",
  "--1",
  "1,,5",
  "12 €",
  null,
  undefined,
];

export const MENGE = [
  ["42,10", 42100],
  ["42.1", 42100],
  ["42", 42000],
  ["0,001", 1],
  ["999,999", 999999],
  ["1,15", 1150],
  ["0.29", 290],
];
export const MENGE_UNGUELTIG = ["", "abc", "42,1234", "1.234,567", "1 000", "4,2,1", "-", null];

export const DEZIMAL = [
  ["7,5", 2, "7.5"],
  ["7.25", 2, "7.25"],
  ["7", 2, "7"],
  ["0,0402", 6, "0.0402"],
  ["0.123456", 6, "0.123456"],
];
export const DEZIMAL_UNGUELTIG = [
  ["7,123", 2],
  ["0,1234567", 6],
  ["abc", 2],
  ["", 2],
  ["1.234,5", 2],
  ["7,5,1", 2],
  [null, 2],
];

export const KILOMETER = [
  ["0", 0],
  ["54321", 54321],
  ["9999999", 9999999],
];
export const KILOMETER_UNGUELTIG = ["", "10000000", "-1", "12,5", "12.5", "1 000", "abc", "1e3", "٣", null];

export const FREMD = [
  [150000, "0.0402", 6030],
  [101, "0.5", 51],
  [100, "0.005", 1],
  [99, "0.005", 0],
  [1, "0.4999", 0],
  [0, "1", 0],
];
export const FREMD_UNGUELTIG = [
  [150000, "abc"],
  [150000, ""],
  [150000, null],
  [null, "0.5"],
];

const BERLIN = "Europe/Berlin";
export const ZEIT = [
  ["2026-12-15", "18:30", BERLIN, "2026-12-15T18:30:00+01:00"],
  ["2026-07-01", "09:05", BERLIN, "2026-07-01T09:05:00+02:00"],
  ["2028-02-29", "12:00", BERLIN, "2028-02-29T12:00:00+01:00"],
  // Zeitumstellung März 2027: 02:00 bis 03:00 gibt es nicht.
  ["2027-03-28", "01:59", BERLIN, "2027-03-28T01:59:00+01:00"],
  ["2027-03-28", "02:00", BERLIN, null],
  ["2027-03-28", "02:30", BERLIN, null],
  ["2027-03-28", "02:59", BERLIN, null],
  ["2027-03-28", "03:00", BERLIN, "2027-03-28T03:00:00+02:00"],
  // Zeitumstellung Oktober 2026: 02:00 bis 03:00 gibt es doppelt, gilt die erste.
  ["2026-10-25", "01:59", BERLIN, "2026-10-25T01:59:00+02:00"],
  ["2026-10-25", "02:00", BERLIN, "2026-10-25T02:00:00+02:00"],
  ["2026-10-25", "02:30", BERLIN, "2026-10-25T02:30:00+02:00"],
  ["2026-10-25", "03:00", BERLIN, "2026-10-25T03:00:00+01:00"],
  // Andere Zeitzonen von Home Assistant
  ["2026-12-15", "18:30", "America/New_York", "2026-12-15T18:30:00-05:00"],
  ["2026-07-01", "12:00", "America/New_York", "2026-07-01T12:00:00-04:00"],
  ["2026-12-15", "18:30", "Asia/Kolkata", "2026-12-15T18:30:00+05:30"],
];
export const ZEIT_UNGUELTIG = [
  ["", "18:30"],
  ["2026-12-15", ""],
  ["2026-13-01", "10:00"],
  ["2026-02-30", "10:00"],
  ["2027-02-29", "12:00"],
  ["2026-12-15", "24:00"],
  ["2026-12-15", "18:60"],
  ["15.12.2026", "18:30"],
  ["abc", "def"],
  [null, "10:00"],
  ["2026-12-15", null],
];

export const UMKEHR = [
  ["2026-12-15T18:30:00+01:00", BERLIN, { datum: "2026-12-15", uhrzeit: "18:30" }],
  ["2026-12-15T17:30:00Z", BERLIN, { datum: "2026-12-15", uhrzeit: "18:30" }],
  ["2026-12-15T23:30:00-05:00", BERLIN, { datum: "2026-12-16", uhrzeit: "05:30" }],
  ["2026-07-01T09:05:00+02:00", BERLIN, { datum: "2026-07-01", uhrzeit: "09:05" }],
  ["2026-10-25T02:30:00+02:00", BERLIN, { datum: "2026-10-25", uhrzeit: "02:30" }],
  ["2026-12-15T18:30:00+01:00", "America/New_York", { datum: "2026-12-15", uhrzeit: "12:30" }],
];

/** Alle Tabellenfälle gegen die Funktionen von eingabe.js. */
export function pruefeTabelle(laden) {
  describe("Betrag und Menge", () => {
    it.each(BETRAG)("Betrag %s -> %i Cent", async (eingabe, cent) => {
      expect((await laden()).betragZuCent(eingabe)).toBe(cent);
    });
    it.each(BETRAG_UNGUELTIG.map((x) => [x]))("Betrag %j ist ungültig", async (eingabe) => {
      expect((await laden()).betragZuCent(eingabe)).toBeNull();
    });
    it.each(MENGE)("Menge %s -> %i ml", async (eingabe, ml) => {
      expect((await laden()).mengeZuMl(eingabe)).toBe(ml);
    });
    it.each(MENGE_UNGUELTIG.map((x) => [x]))("Menge %j ist ungültig", async (eingabe) => {
      expect((await laden()).mengeZuMl(eingabe)).toBeNull();
    });
  });

  describe("Dezimaltext und Kilometer", () => {
    it.each(DEZIMAL)("Dezimaltext %s (%i Stellen) -> %s", async (eingabe, stellen, erwartet) => {
      expect((await laden()).dezimalText(eingabe, stellen)).toBe(erwartet);
    });
    it.each(DEZIMAL_UNGUELTIG)("Dezimaltext %j (%i Stellen) ist ungültig", async (eingabe, stellen) => {
      expect((await laden()).dezimalText(eingabe, stellen)).toBeNull();
    });
    it.each(KILOMETER)("Kilometer %s -> %i", async (eingabe, km) => {
      expect((await laden()).kilometer(eingabe)).toBe(km);
    });
    it.each(KILOMETER_UNGUELTIG.map((x) => [x]))("Kilometer %j ist ungültig", async (eingabe) => {
      expect((await laden()).kilometer(eingabe)).toBeNull();
    });
  });

  describe("Fremdwährung", () => {
    it.each(FREMD)("%i x %s -> %i Cent", async (cent, kurs, erwartet) => {
      expect((await laden()).fremdwaehrungZuCent(cent, kurs)).toBe(erwartet);
    });
    it.each(FREMD_UNGUELTIG)("%j x %j ist ungültig", async (cent, kurs) => {
      expect((await laden()).fremdwaehrungZuCent(cent, kurs)).toBeNull();
    });
  });

  describe("Datum und Uhrzeit", () => {
    it.each(ZEIT)("%s %s in %s -> %s", async (datum, uhrzeit, zone, erwartet) => {
      expect((await laden()).zeitpunktAus(datum, uhrzeit, zone)).toBe(erwartet);
    });
    it.each(ZEIT_UNGUELTIG)("%j %j ist ungültig", async (datum, uhrzeit) => {
      expect((await laden()).zeitpunktAus(datum, uhrzeit, BERLIN)).toBeNull();
    });
    it.each(UMKEHR)("Zeitpunkt %s in %s", async (zeitpunkt, zone, erwartet) => {
      expect((await laden()).datumUhrzeitAus(zeitpunkt, zone)).toEqual(erwartet);
    });
    it("Umkehrung eines ungültigen Zeitpunkts ist null", async () => {
      const m = await laden();
      expect(m.datumUhrzeitAus("kein Zeitpunkt", BERLIN)).toBeNull();
      expect(m.datumUhrzeitAus(null, BERLIN)).toBeNull();
    });
    it("Hin- und Rückweg über beide Zeitumstellungen", async () => {
      const m = await laden();
      for (const [datum, uhrzeit] of [
        ["2026-12-15", "18:30"],
        ["2026-10-25", "01:59"],
        ["2026-10-25", "03:00"],
        ["2027-03-28", "03:00"],
      ]) {
        const zeitpunkt = m.zeitpunktAus(datum, uhrzeit, BERLIN);
        expect(m.datumUhrzeitAus(zeitpunkt, BERLIN)).toEqual({ datum, uhrzeit });
      }
    });
  });
}
