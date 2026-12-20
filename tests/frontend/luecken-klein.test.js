// AP7a: Fehleingaben der Umwandlungen liefern null bzw. leeren Text (C2).
import { describe, expect, it } from "vitest";
import { ADRESSE } from "./eingabe-faelle.js";
import { dezimal, zeitpunktAnzeige } from "../../custom_components/car_cost_pilot/frontend/format.js";
import { festText } from "../../custom_components/car_cost_pilot/frontend/formular.js";

describe("Umwandlungen bei Fehleingaben", () => {
  it("ungültige Zeitzone ergibt keinen Zeitpunkt", async () => {
    const m = await import(/* @vite-ignore */ ADRESSE);
    expect(m.zeitpunktAus("2026-12-15", "18:30", "Kein/Zone")).toBeNull();
  });

  it("ungültige Zeitzone ergibt kein Datum mit Uhrzeit", async () => {
    const m = await import(/* @vite-ignore */ ADRESSE);
    expect(m.datumUhrzeitAus("2026-12-15T18:30:00+01:00", "Kein/Zone")).toBeNull();
  });

  it.each([[null], [1.5], [undefined]])("Festkomma-Text aus %s ist leer", (wert) => {
    expect(festText(wert, 2, ",")).toBe("");
  });
});

describe("Anzeigeformate ohne Wert", () => {
  it.each([[null], [undefined], [""], ["abc"]])("dezimal aus %s ist leer", (wert) => {
    expect(dezimal(wert, 1, 2, "de-DE")).toBe("");
  });

  it("dezimal formatiert einen Wert mit festen Nachkommastellen", () => {
    expect(dezimal(7.5, 2, 2, "de-DE")).toBe("7,50");
  });

  it("ein ungültiger Zeitpunkt ergibt keine Anzeige", () => {
    expect(zeitpunktAnzeige("kein Zeitpunkt", "Europe/Berlin")).toBe("");
  });
});
