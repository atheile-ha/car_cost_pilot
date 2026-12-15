// Einzige Stelle mit `callWS`: Befehle senden, Fehler in `{code, text}` wandeln.
import { fehlerAnzeige, sprachcode } from "./texte.js";

/** `holeHass` liefert bei jedem Aufruf das aktuelle hass-Objekt. */
export function erzeugeApi(holeHass) {
  async function befehl(name, daten = {}) {
    // `id` ist im Protokoll die Nachrichtennummer, `type` der Befehl: Datensätze heißen `eintrag_id`.
    if ("id" in daten || "type" in daten) {
      throw new Error("Die Schlüssel id und type sind belegt, Datensätze heißen eintrag_id.");
    }
    const hass = holeHass();
    try {
      return await hass.callWS({ type: `car_cost_pilot/${name}`, ...daten });
    } catch (fehler) {
      throw fehlerAnzeige(fehler.code, fehler.message, sprachcode(hass.language));
    }
  }

  return {
    befehl,
    rechte: () => befehl("rechte"),
    fahrzeuge: (mitBeendeten) => befehl("fahrzeuge", { mit_beendeten: mitBeendeten }),
    einstellungen: () => befehl("einstellungen"),
  };
}
