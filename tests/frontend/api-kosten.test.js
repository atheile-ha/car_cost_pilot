// AP7a D1: Befehle für Kostenposten und offene Posten.
import { describe, expect, it } from "vitest";
import { erzeugeApi } from "../../custom_components/car_cost_pilot/frontend/api.js";
import { erzeugeHass } from "./hilfen.js";

function werkzeug(antwort) {
  const { hass, aufrufe } = erzeugeHass({ antworten: antwort });
  return { api: erzeugeApi(() => hass), aufrufe };
}

describe("Befehle für Kostenposten", () => {
  it("kostenposten ohne Status sendet nur die Fahrzeugnummer", async () => {
    const { api, aufrufe } = werkzeug({ kostenposten: { eintraege: [] } });
    await api.kostenposten("f1");
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/kostenposten", fahrzeug_id: "f1" }]);
  });

  it("kostenposten mit Status sendet ihn mit", async () => {
    const { api, aufrufe } = werkzeug({ kostenposten: { eintraege: [] } });
    await api.kostenposten("f2", "offen");
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/kostenposten", fahrzeug_id: "f2", status: "offen" }]);
  });

  it("kostenpostenSpeichern ohne Nummer legt neu an", async () => {
    const { api, aufrufe } = werkzeug({ kostenposten_speichern: { id: "k1" } });
    const antwort = await api.kostenpostenSpeichern({ bezeichnung: "A" });
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/kostenposten_speichern", werte: { bezeichnung: "A" } }]);
    expect(antwort).toEqual({ id: "k1" });
  });

  it("kostenpostenSpeichern mit Nummer ändert", async () => {
    const { api, aufrufe } = werkzeug({ kostenposten_speichern: { id: "k1" } });
    await api.kostenpostenSpeichern({ betrag_cent: 5 }, "k1");
    expect(aufrufe).toEqual([
      { type: "car_cost_pilot/kostenposten_speichern", werte: { betrag_cent: 5 }, eintrag_id: "k1" },
    ]);
  });

  it("kostenpostenLoeschen sendet eintrag_id", async () => {
    const { api, aufrufe } = werkzeug({ kostenposten_loeschen: {} });
    await api.kostenpostenLoeschen("k9");
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/kostenposten_loeschen", eintrag_id: "k9" }]);
  });
});

describe("Befehl für Restwerte", () => {
  it("restwertSpeichern ohne Nummer legt neu an", async () => {
    const { api, aufrufe } = werkzeug({ restwert_speichern: { id: "r1" } });
    await api.restwertSpeichern({ wert_cent: 5 });
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/restwert_speichern", werte: { wert_cent: 5 } }]);
  });

  it("restwertSpeichern mit Nummer ändert", async () => {
    const { api, aufrufe } = werkzeug({ restwert_speichern: { id: "r1" } });
    await api.restwertSpeichern({ wert_cent: 5 }, "r1");
    expect(aufrufe).toEqual([
      { type: "car_cost_pilot/restwert_speichern", werte: { wert_cent: 5 }, eintrag_id: "r1" },
    ]);
  });
});

describe("Befehl postenBestaetigen", () => {
  it("ohne Änderungen sendet nur die Nummer", async () => {
    const { api, aufrufe } = werkzeug({ posten_bestaetigen: { id: "k1" } });
    const antwort = await api.postenBestaetigen("k1", {});
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/posten_bestaetigen", eintrag_id: "k1" }]);
    expect(antwort).toEqual({ id: "k1" });
  });

  it("ohne zweites Argument sendet ebenfalls nur die Nummer", async () => {
    const { api, aufrufe } = werkzeug({ posten_bestaetigen: { id: "k1" } });
    await api.postenBestaetigen("k1");
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/posten_bestaetigen", eintrag_id: "k1" }]);
  });

  it.each([
    ["betrag_cent", { betrag_cent: 1234 }],
    ["datum", { datum: "2026-12-20" }],
    ["bemerkung", { bemerkung: "Notiz" }],
    ["alle drei", { betrag_cent: -500, datum: "2026-12-21", bemerkung: "Gutschrift" }],
  ])("sendet nur die übergebenen Felder: %s", async (_n, felder) => {
    const { api, aufrufe } = werkzeug({ posten_bestaetigen: { id: "k1" } });
    await api.postenBestaetigen("k1", felder);
    expect(aufrufe).toEqual([{ type: "car_cost_pilot/posten_bestaetigen", eintrag_id: "k1", ...felder }]);
  });
});
