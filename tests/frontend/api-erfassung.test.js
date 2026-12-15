// AP7a C4: neue Funktionen der Befehlsschicht und die Befehle, die sie senden.
import { describe, expect, it } from "vitest";
import { erzeugeApi } from "../../custom_components/car_cost_pilot/frontend/api.js";
import { erzeugeHass } from "./hilfen.js";

function werkzeug(antwort) {
  const { hass, aufrufe } = erzeugeHass({ antworten: antwort });
  return { api: erzeugeApi(() => hass), aufrufe };
}

describe("Befehle für Tankungen", () => {
  it("tankungen sendet die Fahrzeugnummer", async () => {
    const { api, aufrufe } = werkzeug({ tankungen: { eintraege: [] } });
    await api.tankungen("f1");
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/tankungen", fahrzeug_id: "f1" }]);
  });

  it("tankungsliste sendet die Fahrzeugnummer", async () => {
    const { api, aufrufe } = werkzeug({ tankungsliste: { eintraege: [] } });
    await api.tankungsliste("f2");
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/tankungsliste", fahrzeug_id: "f2" }]);
  });

  it("tankungSpeichern ohne Nummer legt neu an", async () => {
    const { api, aufrufe } = werkzeug({ tankung_speichern: { id: "t1" } });
    const antwort = await api.tankungSpeichern({ km: 5 });
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/tankung_speichern", werte: { km: 5 } }]);
    expect(antwort).toEqual({ id: "t1" });
  });

  it("tankungSpeichern mit Nummer ändert", async () => {
    const { api, aufrufe } = werkzeug({ tankung_speichern: { id: "t1" } });
    await api.tankungSpeichern({ km: 6 }, "t1");
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/tankung_speichern", werte: { km: 6 }, eintrag_id: "t1" }]);
  });

  it("tankungLoeschen sendet eintrag_id", async () => {
    const { api, aufrufe } = werkzeug({ tankung_loeschen: {} });
    await api.tankungLoeschen("t9");
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/tankung_loeschen", eintrag_id: "t9" }]);
  });

  it("auswahllisten sendet keine Eingabe", async () => {
    const { api, aufrufe } = werkzeug({ auswahllisten: { tags: [], unterarten: {}, kraftstoffsorten: [] } });
    await api.auswahllisten();
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/auswahllisten" }]);
  });
});
