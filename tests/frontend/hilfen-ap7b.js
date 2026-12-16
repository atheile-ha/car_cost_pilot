// Hilfen für die Tests von AP7b (Teile B und C): Rahmen, Dialoge, Formulare, Listen. Alle Daten sind erfunden.
import { vi } from "vitest";
import { dialogErsatz, erzeugeHass, oeffne, RECHTE, resizeObserverErsatz, ruhe, suche, text, warte } from "./hilfen.js";
import { AUSWAHL, benziner, beschriftung, feld, knopf, setze } from "./hilfen-erfassung.js";

export const adr = (kennung) => `/car_cost_pilot/${kennung}`;

export const ELEKTRO = { antrieb: "elektro", kraftstoffart: "strom" };
export const DIESEL = { kraftstoffart: "diesel", kraftstoffsorte_standard: "Diesel" };

/** Antwort von `fahrzeuge`: beendete nur bei `mit_beendeten`, wie der Server. */
export const fahrzeugAntwort = (liste) => (nachricht) => ({
  eintraege: liste.filter((f) => nachricht.mit_beendeten || !f.besitz?.ende),
});

/** Standardantworten aller Ansichten; `extra` überschreibt. */
export function antwortenFuer(fahrzeuge, extra = {}) {
  return {
    fahrzeuge: fahrzeugAntwort(fahrzeuge),
    tankungen: { eintraege: [] },
    tankungsliste: { eintraege: [] },
    kostenposten: { eintraege: [] },
    auswahllisten: AUSWAHL,
    tankung_speichern: { id: "neu" },
    kostenposten_speichern: { id: "neu" },
    tankung_loeschen: {},
    kostenposten_loeschen: {},
    posten_bestaetigen: {},
    ...extra,
  };
}

/** Bereitet Browserfunktionen vor, die jsdom nicht hat. */
export function vorbereiten() {
  dialogErsatz();
  resizeObserverErsatz();
}

/** Öffnet das Panel mit der Adresse `route`. */
export async function rahmen({
  route = adr("fahrzeuge"),
  rechte = RECHTE.admin,
  fahrzeuge = [benziner(1)],
  antworten = {},
  narrow = false,
  hass: hassExtra = {},
  warteAuf,
} = {}) {
  const r = erzeugeHass({ rechte, antworten: antwortenFuer(fahrzeuge, antworten), ...hassExtra });
  const el = await oeffne(r.hass, { route, narrow });
  if (warteAuf) await warte(el, (t) => t.includes(warteAuf));
  await ruhe(4);
  return { ...r, el };
}

/** Texte der Navigationseinträge, ohne doppelte Adressen. */
export function navTexte(el) {
  return suche(el, "nav a").map((a) => a.textContent.replace(/\s+/g, " ").trim());
}

/** Die Ansicht (Element) mit dem Tag-Namen. */
export const ansicht = (el, tag) => suche(el, tag)[0];

/** Namen der Fahrzeugknöpfe in der Auswahl. */
export function fahrzeugKnoepfe(el) {
  return suche(el, "button[aria-pressed]").map((b) => beschriftung(b));
}

export const gedrueckt = (el, name) => knopf(el, name)?.getAttribute("aria-pressed") === "true";

/** Löst ein Ereignis aus, das aus dem Shadow-DOM aufsteigt. */
export function sende(ziel, name, detail) {
  ziel.dispatchEvent(new CustomEvent(name, { bubbles: true, composed: true, detail }));
}

export const alleTexte = (el) => text(el);

export { setze, vi };
