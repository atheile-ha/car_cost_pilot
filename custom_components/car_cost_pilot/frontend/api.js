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
    eigeneEinstellungen: () => befehl("eigene_einstellungen"),
    eigeneEinstellungSpeichern: (schluessel, wert) => befehl("eigene_einstellung_speichern", { schluessel, wert }),
    fahrzeugbilderKlein: (fahrzeugIds) => befehl("fahrzeugbilder_klein", fahrzeugIds ? { fahrzeug_ids: fahrzeugIds } : {}),
    fahrzeugbild: (fahrzeugId) => befehl("fahrzeugbild", { fahrzeug_id: fahrzeugId }),
    kostenpostenVorschlaege: (feld, fahrzeugId) =>
      befehl("kostenposten_vorschlaege", fahrzeugId ? { feld, fahrzeug_id: fahrzeugId } : { feld }),
    tankungen: (fahrzeugId) => befehl("tankungen", { fahrzeug_id: fahrzeugId }),
    tankungsliste: (fahrzeugId) => befehl("tankungsliste", { fahrzeug_id: fahrzeugId }),
    tankungSpeichern: (werte, eintragId, adblue) =>
      befehl("tankung_speichern", {
        werte,
        ...(eintragId === undefined ? {} : { eintrag_id: eintragId }),
        ...(adblue === undefined ? {} : { adblue }),
      }),
    ladungSpeichern: (werte, eintragId) =>
    befehl("ladung_speichern", { werte, ...(eintragId === undefined ? {} : { eintrag_id: eintragId }) }),
  ladungen: (fahrzeugId) => befehl("ladungen", { fahrzeug_id: fahrzeugId }),
  adblueSpeichern: (werte) => befehl("adblue_speichern", werte),
    ladungLoeschen: (eintragId) => befehl("ladung_loeschen", { eintrag_id: eintragId }),
    tankungLoeschen: (eintragId) => befehl("tankung_loeschen", { eintrag_id: eintragId }),
    auswahllisten: () => befehl("auswahllisten"),
    auswahllisteSpeichern: (liste, werte) => befehl("auswahlliste_speichern", { liste, werte }),
    auswahlwertUmbenennen: (daten) => befehl("auswahlwert_umbenennen", daten),
    einstellungenSpeichern: (werte) => befehl("einstellungen_speichern", werte),
    kostenposten: (fahrzeugId, status) =>
      befehl("kostenposten", status === undefined ? { fahrzeug_id: fahrzeugId } : { fahrzeug_id: fahrzeugId, status }),
    kostenpostenSpeichern: (werte, eintragId) =>
      befehl("kostenposten_speichern", eintragId === undefined ? { werte } : { werte, eintrag_id: eintragId }),
    kostenpostenLoeschen: (eintragId) => befehl("kostenposten_loeschen", { eintrag_id: eintragId }),
    postenBestaetigen: (eintragId, felder = {}) =>
      befehl("posten_bestaetigen", { eintrag_id: eintragId, ...felder }),
    vergleich: () => befehl("vergleich"),
    kennzahlen: (fahrzeugId) => befehl("kennzahlen", { fahrzeug_id: fahrzeugId }),
    verlauf: (fahrzeugId) => befehl("verlauf", { fahrzeug_id: fahrzeugId }),
    kalenderjahre: (fahrzeugId) => befehl("kalenderjahre", { fahrzeug_id: fahrzeugId }),
    restwerte: (fahrzeugId) => befehl("restwerte", { fahrzeug_id: fahrzeugId }),
    restwertSpeichern: (werte, eintragId) =>
      befehl("restwert_speichern", eintragId === undefined ? { werte } : { werte, eintrag_id: eintragId }),
    restwertLoeschen: (eintragId) => befehl("restwert_loeschen", { eintrag_id: eintragId }),
  };
}
