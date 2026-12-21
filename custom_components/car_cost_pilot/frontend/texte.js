// Texte der Oberfläche: flache Sprachtabellen aus `sprachen/`, Zugriff über `t()`.
import deFlach from "./sprachen/de.js";
import enFlach from "./sprachen/en.js";

let aktiv = { code: "de", tabelle: deFlach };

/** Setzt die Sprache für `t()`; `wahl` ist `{code, tabelle}` aus `ladeSprache`. */
export function setzeSprache(wahl) {
  aktiv = wahl;
}

export function aktiveSprache() {
  return aktiv.code;
}

function uebersetze(code, tabelle, schluessel, werte) {
  let vorlage = tabelle[schluessel];
  if (werte?.n !== undefined && `${schluessel}.eins` in tabelle) {
    const form = new Intl.PluralRules(code).select(werte.n) === "one" ? "eins" : "andere";
    vorlage = tabelle[`${schluessel}.${form}`];
  }
  if (vorlage === undefined) return schluessel;
  return vorlage.replace(/\{(\w+)\}/g, (stelle, name) => (werte && name in werte ? String(werte[name]) : stelle));
}

/** Text zum Schlüssel in der gewählten Sprache; `{name}` wird ersetzt, `werte.n` wählt die Mehrzahl. */
export function t(schluessel, werte) {
  return uebersetze(aktiv.code, aktiv.tabelle, schluessel, werte);
}

/** Übersetzer für die Sprache `sprache` (`de`, sonst Englisch), unabhängig von `setzeSprache`. */
export function uebersetzer(sprache) {
  const wahl = sprache === aktiv.code ? aktiv : { code: sprache, tabelle: sprache === "de" ? deFlach : enFlach };
  return (schluessel, werte) => uebersetze(wahl.code, wahl.tabelle, schluessel, werte);
}

/** Verschachtelte Sicht auf eine flache Tabelle: `a.b` wird `a: {b}`, `x.eins`/`x.andere` wird `[eins, andere]`. */
function verschachtelt(flach) {
  const wurzel = {};
  for (const [schluessel, text] of Object.entries(flach)) {
    const teile = schluessel.split(".");
    const blatt = teile.pop();
    let ziel = wurzel;
    for (const teil of teile) ziel = ziel[teil] ??= {};
    ziel[blatt] = text;
  }
  const zuListen = (knoten) => {
    for (const [k, v] of Object.entries(knoten)) {
      if (typeof v !== "object") continue;
      zuListen(v);
      if ("eins" in v && "andere" in v) knoten[k] = [v.eins, v.andere];
    }
  };
  zuListen(wurzel);
  return wurzel;
}

export const de = verschachtelt(deFlach);
export const en = verschachtelt(enFlach);

/** Sprachcode für Texte und Formate: `de…` ergibt Deutsch, alles andere Englisch. */
export function sprachcode(language) {
  return String(language).startsWith("de") ? "de" : "en";
}

export function texte(sprache) {
  return sprache === "de" ? de : en;
}

const DURCHGEREICHT = ["invalid_format", "ungueltige_daten"];

/** Wandelt einen Fehler von `callWS` in `{code, text}`. */
export function fehlerAnzeige(code, nachricht, sprache) {
  const t = uebersetzer(sprache);
  if (typeof code !== "string") return { code: "verbindung", text: t("keine_verbindung") };
  if (DURCHGEREICHT.includes(code)) return { code, text: nachricht };
  const bekannt = {
    unauthorized: () => t("fehler_unauthorized"),
    nicht_bereit: () => t("fehler_nicht_bereit"),
    sicherung_laeuft: () => t("fehler_sicherung_laeuft"),
    not_found: () => t("fehler_not_found"),
  };
  return { code, text: (bekannt[code] ?? (() => t("fehler_intern")))() };
}
