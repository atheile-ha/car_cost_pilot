// AP7a C2: Eingabe-Umwandlungen (Gerätezone des Testlaufs, Anlagenzone wird übergeben).
import { describe, expect, it } from "vitest";
import { ADRESSE, pruefeTabelle } from "./eingabe-faelle.js";

const laden = () => import(/* @vite-ignore */ ADRESSE);

describe("eingabe.js", () => {
  it("bietet alle Umwandlungen an", async () => {
    const m = await laden();
    for (const name of [
      "betragZuCent",
      "mengeZuMl",
      "dezimalText",
      "kilometer",
      "fremdwaehrungZuCent",
      "zeitpunktAus",
      "datumUhrzeitAus",
    ]) {
      expect(typeof m[name], name).toBe("function");
    }
  });
  pruefeTabelle(laden);
});
