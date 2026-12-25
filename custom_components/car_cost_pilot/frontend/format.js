// Anzeigeformate: Beträge, Zahlen, Daten und der Zustand eines Besitzes.
import { datumUhrzeitAus } from "./eingabe.js";
import { texte } from "./texte.js";

export function betrag(cent, sprache) {
  return new Intl.NumberFormat(sprache, { style: "currency", currency: "EUR" }).format(cent / 100);
}

export function zahl(wert, sprache) {
  return new Intl.NumberFormat(sprache).format(wert);
}

/** Zahl mit festen Nachkommastellen (min bis max); leer, wenn kein Wert vorliegt. */
export function dezimal(wert, min, max, sprache) {
  if (wert === null || wert === undefined || wert === "") return "";
  const n = Number(wert);
  if (!Number.isFinite(n)) return "";
  return new Intl.NumberFormat(sprache, { minimumFractionDigits: min, maximumFractionDigits: max }).format(n);
}

/** Zeitpunkt als `TT.MM.JJJJ HH:MM` in der Zeitzone von Home Assistant. */
export function zeitpunktAnzeige(zeitpunkt, zeitzone) {
  const f = datumUhrzeitAus(zeitpunkt, zeitzone);
  if (!f) return "";
  const [jahr, monat, tag] = f.datum.split("-");
  return `${tag}.${monat}.${jahr} ${f.uhrzeit}`;
}

/** Reines Datum `JJJJ-MM-TT`; die Zeitzone verschiebt es nie. */
export function datum(iso, sprache) {
  const [jahr, monat, tag] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat(sprache, { dateStyle: "medium", timeZone: "UTC" }).format(
    new Date(Date.UTC(jahr, monat - 1, tag)),
  );
}

const ACHSENFORM = {
  tag: { day: "numeric" },
  monat: { month: "short" },
  jahr: { year: "numeric" },
  monatjahr: { month: "short", year: "numeric" },
};

/** Beschriftung einer Achsenmarke: `tag` ist die Tagesnummer seit 1970, `form` eine Zeile aus ACHSENFORM. */
export function achsentext(tag, form, sprache) {
  return new Intl.DateTimeFormat(sprache, { ...ACHSENFORM[form], timeZone: "UTC" }).format(new Date(tag * 86400000));
}

/** Heutiges Datum `JJJJ-MM-TT` in der Zeitzone von Home Assistant. */
export function heute(zeitzone) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: zeitzone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

/** Besitzdauer aus `[Monate, Tage]`: Jahre, Monate, Tage; Teile mit 0 entfallen, `[0,0]` ergibt „0 Tage“. */
export function besitzdauer([monate, tage], sprache) {
  const e = texte(sprache).einheit;
  const teil = (n, [einzahl, mehrzahl]) => `${n} ${n === 1 ? einzahl : mehrzahl}`;
  const teile = [];
  if (monate >= 12) teile.push(teil(Math.floor(monate / 12), e.jahr));
  if (monate % 12 > 0) teile.push(teil(monate % 12, e.monat));
  if (tage > 0 || teile.length === 0) teile.push(teil(tage, e.tag));
  return teile.join(", ");
}

/** Schlüssel des Zustands, gleiche Regel wie der Server. */
export function zustand(besitz, heuteIso) {
  if (besitz === null) return "zustand_kein_besitz";
  if (besitz.beginn > heuteIso) return "zustand_geplant";
  if (besitz.ende && !besitz.ende_geplant && besitz.ende <= heuteIso) return "zustand_beendet";
  return "zustand_aktiv";
}

/** Mengeneinheit der Kraftstoffart: Erdgas in kg, Strom in kWh, sonst Liter. */
export function mengeneinheit(kraftstoffart) {
  if (kraftstoffart === "cng") return "kg";
  return kraftstoffart === "strom" ? "kWh" : "L";
}
