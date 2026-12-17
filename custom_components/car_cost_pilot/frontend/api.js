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
    tankungen: (fahrzeugId) => befehl("tankungen", { fahrzeug_id: fahrzeugId }),
    tankungsliste: (fahrzeugId) => befehl("tankungsliste", { fahrzeug_id: fahrzeugId }),
    tankungSpeichern: (werte, eintragId, adblue) =>
      befehl("tankung_speichern", {
        werte,
        ...(eintragId === undefined ? {} : { eintrag_id: eintragId }),
        ...(adblue === undefined ? {} : { adblue }),
      }),
    tankungLoeschen: (eintragId) => befehl("tankung_loeschen", { eintrag_id: eintragId }),
    auswahllisten: () => befehl("auswahllisten"),
    kostenposten: (fahrzeugId, status) =>
      befehl("kostenposten", status === undefined ? { fahrzeug_id: fahrzeugId } : { fahrzeug_id: fahrzeugId, status }),
    kostenpostenSpeichern: (werte, eintragId) =>
      befehl("kostenposten_speichern", eintragId === undefined ? { werte } : { werte, eintrag_id: eintragId }),
    kostenpostenLoeschen: (eintragId) => befehl("kostenposten_loeschen", { eintrag_id: eintragId }),
    postenBestaetigen: (eintragId, felder = {}) =>
      befehl("posten_bestaetigen", { eintrag_id: eintragId, ...felder }),
  };
}
