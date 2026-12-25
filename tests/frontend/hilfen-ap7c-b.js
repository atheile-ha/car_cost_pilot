// AP7c Teil B: gemeinsame Hilfen der Bausteintests. Alle Daten sind erfunden.
//
// Die Spezifikation (B1, B4, B7) nennt die Einstiegspunkte, aber nicht jede Form der Schnittstelle.
// Alle Festlegungen dieser Tests stehen hier, damit der Implementierer sie an einer Stelle findet:
//  - `zeitachse(von, bis, breite)`: Daten als `JJJJ-MM-TT`; Rückgabe: Liste `{ datum, oben, unten }`
//    (`unten` ist `null`, wenn die zweite Zeile entfällt). Alternativ ein Objekt mit der Liste in `marken`.
//  - `werteachse(min, max, hoehe, art)`: `art` ist `"linien"` oder `"saeulen"`; Rückgabe `{ marken, stellen }`
//    (aufsteigende Zahlen, Nachkommastellen für die Beschriftung). Alternativ ein Objekt mit weiteren Feldern.
//  - `punktmodus(anzahl)`: `"punkte"` (bis 60), `"linie"` (darüber), `"einzel"` (genau 1).
//  - `ccp-auswahlfeld`: Eigenschaften `art`, `beschriftung`, `eintraege` (`{ schluessel, text, code? }`), `wert`
//    (Text, bei `mehrfach` Liste von Schlüsseln), `sprache`; Ereignis `ccp-geaendert` mit `detail.wert`.
//  - `sprachen/index.js`: `ladeSprache(language)` liefert `{ code, tabelle }`; `texte.js`: `setzeSprache({ code, tabelle })`
//    und `t(schluessel, werte)`; Mehrzahl über `werte.n`.
import { expect } from "vitest";

export const BASIS = "../../custom_components/car_cost_pilot/frontend";

// ------------------------------------------------------------ Zufall und Datum

/** Fester Zufallsgenerator (mulberry32), damit die Eigenschaftstests wiederholbar sind. */
export function zufall(startwert) {
  let z = startwert >>> 0;
  return () => {
    z = (z + 0x6d2b79f5) >>> 0;
    let t = z;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const tagNr = (iso) => {
  const [j, m, t] = iso.split("-").map(Number);
  return Date.UTC(j, m - 1, t) / 86400000;
};
export const isoVon = (nr) => new Date(nr * 86400000).toISOString().slice(0, 10);
export const teile = (iso) => {
  const [jahr, monat, tag] = iso.split("-").map(Number);
  return { jahr, monat, tag };
};
export const wochentag = (iso) => new Date(tagNr(iso) * 86400000).getUTCDay();
export const monatsNr = (iso) => {
  const { jahr, monat } = teile(iso);
  return jahr * 12 + monat - 1;
};

// ------------------------------------------------------------ Adapter für die Achsenfunktionen

export function markenListe(ergebnis) {
  const liste = Array.isArray(ergebnis) ? ergebnis : ergebnis.marken;
  return liste.map((m) => ({ datum: m.datum, oben: m.oben, unten: m.unten ?? null }));
}

export function werteMarken(ergebnis) {
  const marken = Array.isArray(ergebnis) ? ergebnis : ergebnis.marken;
  return { marken, stellen: Array.isArray(ergebnis) ? undefined : ergebnis.stellen };
}

/** Kleinste Schrittzahl von `marken` in Einheiten 1, 2, 2,5 oder 5 mal Zehnerpotenz. */
export function istSchoenerSchritt(schritt) {
  const potenz = 10 ** Math.floor(Math.log10(schritt) + 1e-9);
  return [1, 2, 2.5, 5].some((f) => Math.abs(schritt / potenz - f) < 1e-6);
}

// ------------------------------------------------------------ Auswahlfeld im jsdom

export const ruheRunden = async (n = 4) => {
  for (let i = 0; i < n; i += 1) await new Promise((fertig) => setTimeout(fertig, 0));
};

export async function feld(eigenschaften) {
  const el = document.createElement("ccp-auswahlfeld");
  Object.assign(el, { sprache: "de", beschriftung: "Land", ...eigenschaften });
  document.body.appendChild(el);
  await el.updateComplete;
  await ruheRunden(2);
  return el;
}

function durchsuche(wurzel, selektor) {
  const treffer = [];
  const besuche = (knoten) => {
    for (const kind of knoten.children ?? []) {
      if (kind.matches(selektor)) treffer.push(kind);
      besuche(kind);
      if (kind.shadowRoot) besuche(kind.shadowRoot);
    }
  };
  if (wurzel.shadowRoot) besuche(wurzel.shadowRoot);
  besuche(wurzel);
  return treffer;
}

export const finde = durchsuche;
export const eingabe = (el) => durchsuche(el, '[role="combobox"]')[0];
export const liste = (el) => durchsuche(el, '[role="listbox"]')[0];
export const optionen = (el) => durchsuche(el, '[role="option"]');
export const optionTexte = (el) => optionen(el).map((o) => o.textContent.replace(/\s+/g, " ").trim());

export function sichtbarerText(el) {
  const teileListe = [];
  const besuche = (knoten) => {
    for (const k of knoten.childNodes) {
      if (k.nodeType === 3) teileListe.push(k.textContent);
      else if (k.nodeType === 1 && k.localName !== "style") {
        besuche(k);
        if (k.shadowRoot) besuche(k.shadowRoot);
      }
    }
  };
  if (el.shadowRoot) besuche(el.shadowRoot);
  besuche(el);
  return teileListe.join(" ").replace(/\s+/g, " ");
}

export async function tippe(el, text) {
  const e = eingabe(el);
  e.focus();
  e.value = text;
  e.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
  await el.updateComplete;
  await ruheRunden(2);
}

export async function taste(el, key) {
  const e = eingabe(el);
  const ereignis = new KeyboardEvent("keydown", { key, bubbles: true, composed: true, cancelable: true });
  e.dispatchEvent(ereignis);
  await el.updateComplete;
  await ruheRunden(2);
  return ereignis;
}

export async function verlasse(el) {
  eingabe(el).blur();
  await el.updateComplete;
  await ruheRunden(2);
}

/** Merkt sich alle Änderungen des Feldes. */
export function lauscher(el) {
  const werte = [];
  el.addEventListener("ccp-geaendert", (ev) => werte.push(ev.detail.wert));
  return werte;
}

export const zugaenglicherName = (e) => {
  if (e.getAttribute("aria-label")) return e.getAttribute("aria-label");
  const beschriftet = e.labels?.[0]?.textContent;
  if (beschriftet) return beschriftet.trim();
  const ids = (e.getAttribute("aria-labelledby") ?? "").split(" ").filter(Boolean);
  const wurzel = e.getRootNode();
  return ids.map((id) => wurzel.getElementById(id)?.textContent ?? "").join(" ").trim();
};

export const erwarteOffen = (el, offen) => {
  expect(eingabe(el).getAttribute("aria-expanded")).toBe(offen ? "true" : "false");
};

/** Länderliste für die Tests (erfunden, mit Umlaut und Codes). */
export const LAENDER = [
  { schluessel: "AT", text: "Österreich", code: "AT" },
  { schluessel: "CL", text: "Chile", code: "CL" },
  { schluessel: "CN", text: "China", code: "CN" },
  { schluessel: "CH", text: "Schweiz", code: "CH" },
  { schluessel: "CZ", text: "Tschechien", code: "CZ" },
  { schluessel: "DE", text: "Deutschland", code: "DE" },
  { schluessel: "FR", text: "Frankreich", code: "FR" },
  { schluessel: "IT", text: "Italien", code: "IT" },
  { schluessel: "NL", text: "Niederlande", code: "NL" },
  { schluessel: "PL", text: "Polen", code: "PL" },
  { schluessel: "ES", text: "Spanien", code: "ES" },
  { schluessel: "DK", text: "Dänemark", code: "DK" },
];
