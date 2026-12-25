// AP06: Befehlsschicht - die Schlüssel id und type sind im Protokoll belegt.
import { describe, expect, it } from "vitest";
import { erzeugeApi } from "../../custom_components/car_cost_pilot/frontend/api.js";
import { erzeugeHass } from "./hilfen.js";

describe("Befehlsschicht", () => {
  it.each([{ id: 5 }, { type: "x" }])("lehnt den Schlüssel in %o ab, ohne zu senden", async (daten) => {
    const { hass, aufrufe } = erzeugeHass();
    const api = erzeugeApi(() => hass);
    await expect(api.befehl("fahrzeuge", daten)).rejects.toThrow();
    expect(aufrufe).toHaveLength(0);
  });

  it.each([
    ["neu ohne eintrag_id", undefined, { werte: { energie_kwh: 12 } }],
    ["Änderung mit eintrag_id", "l1", { werte: { energie_kwh: 12 }, eintrag_id: "l1" }],
  ])("Ladevorgang speichern: %s", async (_name, id, soll) => {
    const { hass, aufrufe } = erzeugeHass({ antworten: { ladung_speichern: { id: "l1" } } });
    const api = erzeugeApi(() => hass);
    await api.ladungSpeichern({ energie_kwh: 12 }, id);
    expect(aufrufe[0]).toStrictEqual({ type: "car_cost_pilot/ladung_speichern", ...soll });
  });

  it("sendet eintrag_id unverändert", async () => {
    const { hass, aufrufe } = erzeugeHass();
    const api = erzeugeApi(() => hass);
    await api.befehl("fahrzeuge", { eintrag_id: "a1" });
    expect(aufrufe[0]).toEqual({ type: "car_cost_pilot/fahrzeuge", eintrag_id: "a1" });
  });
});

describe("Kleine Fahrzeugbilder", () => {
  it("test_p07_ohne_auswahl_ohne_feld_mit_auswahl_mit_den_nummern", async () => {
    const { hass, aufrufe } = erzeugeHass({ antworten: { fahrzeugbilder_klein: { bilder: {} } } });
    const api = erzeugeApi(() => hass);
    await api.fahrzeugbilderKlein();
    await api.fahrzeugbilderKlein(["f1"]);
    expect(aufrufe.map((a) => a.fahrzeug_ids)).toEqual([undefined, ["f1"]]);
  });
});
