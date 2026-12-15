// AP7a C2: Das Ergebnis hängt nur von der Anlagenzone ab, nicht von der Zone des Geräts.
process.env.TZ = "America/New_York";

import { describe, expect, it } from "vitest";
import { ADRESSE, pruefeTabelle } from "./eingabe-faelle.js";

const laden = () => import(/* @vite-ignore */ ADRESSE);

describe("Gerätezone New York", () => {
  it("Absicherung: der Testlauf läuft in New York", () => {
    expect(new Date(2026, 0, 1).getTimezoneOffset()).toBe(300);
  });
  pruefeTabelle(laden);
});
