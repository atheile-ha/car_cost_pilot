// Hilfen für die Tests der Erfassungsansichten (AP7a Teil C). Alle Daten sind erfunden.
// Die Ansichten werden nur über das Panel und seine Adressen erreicht; Felder findet man
// über ihre sichtbare Beschriftung, Schaltflächen über ihren Text.
import { vi } from "vitest";
import { alleElemente, besitz, erzeugeHass, fahrzeug, oeffne, ruhe, suche, text, unterartenVoll, warte } from "./hilfen.js";

export const TANKEN = "/car_cost_pilot/tanken";
export const TANKUNGEN = "/car_cost_pilot/tankungen";
/** Jetzt = 18:30 Uhr in Berlin (Winterzeit). */
export const JETZT = "2026-12-15T17:30:00Z";

export function benziner(nr, extra = {}, besitzExtra = {}) {
  return fahrzeug(nr, besitz(besitzExtra), {
    typ: "real",
    antrieb: "verbrenner",
    kraftstoffart: "benzin",
    tankvolumen_ml: 50000,
    kraftstoffsorte_standard: "Super E10",
    pflichtfelder: { tankung: [], kostenposten: [], wartung: ["km"] },
    ...extra,
  });
}

export function tankung(nr, extra = {}) {
  return {
    id: `t${nr}`,
    fahrzeug_id: "f1",
    zeitpunkt: "2026-11-01T10:00:00+01:00",
    km: 1000 * nr,
    menge_ml: 40000,
    betrag_cent: 6000,
    original_betrag_cent: null,
    waehrung: "EUR",
    kurs_eur: null,
    voll: 1,
    kraftstoffsorte: "Super E10",
    land: "DE",
    anzeige_verbrauch: null,
    tags: [],
    merker: [],
    kommentar: null,
    erstellt_von: "u1",
    ...extra,
  };
}

export function ruecklauf(zeile) {
  return { nummer: 1, tankung_id: "t1", gefahren: null, cent_je_liter: null, l_100km: null, abweichung: null, ...zeile };
}

export function schreibt(aufrufe) {
  return aufrufe.filter((a) => /\/(tankung_speichern|tankung_loeschen|kostenposten_(?!vorschlaege)|posten_)/.test(a.type));
}

export const AUSWAHL = {
  tags: ["Urlaub", "Dienstreise"],
  unterarten: unterartenVoll(),
  kraftstoffsorten: { benzin: ["Super E10", "Super E5"], diesel: ["Diesel", "Premium-Diesel"], lpg: [], cng: [] },
  kategorien: [
    "behoerde",
    "versicherung",
    "leasing_miete",
    "pflege",
    "wartung",
    "sonstiges",
    "dienstwagen",
    "einnahme",
    "einnahme_energie",
  ].map((schluessel) => ({ schluessel, name: null, aktiv: true })),
};

/** Öffnet die Ansicht über die Adresse, mit Standardantworten. */
export async function ansichtOeffnen(route, { antworten = {}, rechte, narrow = false, warteAuf } = {}) {
  const { hass, aufrufe } = erzeugeHass({
    ...(rechte ? { rechte } : {}),
    antworten: {
      fahrzeuge: { eintraege: [benziner(1)] },
      tankungen: { eintraege: [] },
      tankungsliste: { eintraege: [] },
      auswahllisten: AUSWAHL,
      ...antworten,
    },
  });
  const el = await oeffne(hass, { route, narrow });
  if (warteAuf) await warte(el, (t) => t.includes(warteAuf));
  return { hass, aufrufe, el };
}

// ------------------------------------------------------------------ Felder
const norm = (s) => s.replace(/[\s ]+/g, " ").trim();
const ohneMarke = (s) => norm(s.replace(/[*]|\(Pflicht\)|\(erforderlich\)/gi, ""));

export function beschriftung(knoten) {
  return ohneMarke(knoten.textContent);
}

/** Steuerelement zu einer sichtbaren Beschriftung (genauer Treffer vor Anfangstreffer). */
export function feld(el, name) {
  const marken = suche(el, "label");
  const treffer =
    marken.filter((l) => beschriftung(l) === name).concat(marken.filter((l) => beschriftung(l).startsWith(name)))[0];
  if (!treffer) return undefined;
  return treffer.control ?? treffer.querySelector("input, select, textarea") ?? undefined;
}

export function ereignisse(ctrl, namen = ["input", "change"]) {
  for (const n of namen) ctrl.dispatchEvent(new Event(n, { bubbles: true, composed: true }));
}

export function setze(el, name, wert) {
  const ctrl = feld(el, name);
  if (!ctrl) throw new Error(`Feld nicht gefunden: ${name}`);
  ctrl.value = wert;
  ereignisse(ctrl);
}

// ------------------------------------------------- Felder mit Vorschlagsliste
async function eintippen(el, name, eingabe) {
  const ctrl = feld(el, name);
  if (!ctrl) throw new Error(`Feld nicht gefunden: ${name}`);
  ctrl.focus();
  ctrl.value = eingabe;
  ereignisse(ctrl, ["input"]);
  await ruhe(3);
  return ctrl;
}

/** Tippt und wählt den Vorschlag, dessen Text `wahl` ist oder auf den Code „(XX)“ endet. */
export async function waehle(el, name, wahl) {
  await eintippen(el, name, wahl);
  const option = suche(el, '[role="option"]').find((o) => {
    const t = o.textContent.trim();
    return t === wahl || t.toUpperCase().endsWith(`(${wahl.toUpperCase()})`);
  });
  if (!option) throw new Error(`Vorschlag nicht gefunden: ${name} = ${wahl}`);
  option.click();
  await ruhe(3);
}

/** Tippt freien Text und verlässt das Feld. */
export async function tippeUndVerlasse(el, name, eingabe) {
  const ctrl = await eintippen(el, name, eingabe);
  ctrl.blur();
  await ruhe(3);
}

/** Ist der Eintrag im Mehrfachfeld gewählt (Chip mit Schaltfläche zum Entfernen)? */
export function chip(el, name) {
  return suche(el, "button").find((b) => b.getAttribute("aria-label") === `Tag ${name} entfernen`);
}

export async function setzeUndWarte(el, name, wert) {
  setze(el, name, wert);
  await ruhe(3);
}

function bezeichnung(e) {
  if (e.getAttribute("aria-label")) return norm(e.getAttribute("aria-label"));
  const marke = e.labels?.[0] ?? e.closest("label");
  if (marke) return beschriftung(marke);
  return beschriftung(e);
}

const SCHALTER = "[role=switch], [role=checkbox], input[type=checkbox], option";

export function schalter(el, name) {
  return suche(el, SCHALTER).find((e) => bezeichnung(e) === name || bezeichnung(e).startsWith(name));
}

export function istAn(e) {
  if (e.localName === "option") return e.selected;
  if (typeof e.checked === "boolean" && e.localName === "input") return e.checked;
  return e.getAttribute("aria-checked") === "true";
}

export function umschalten(e) {
  if (e.localName === "option") {
    e.selected = !e.selected;
    ereignisse(e.parentElement, ["input", "change"]);
  } else {
    e.click();
  }
}

export function knopf(el, name) {
  const alle = suche(el, "button, [role=radio], [role=button]");
  return (
    alle.find((b) => beschriftung(b) === name) ?? alle.find((b) => beschriftung(b).includes(name))
  );
}

export function istGewaehlt(b) {
  return ["aria-pressed", "aria-checked", "aria-selected", "aria-current"].some((a) =>
    ["true", "page"].includes(b.getAttribute(a)),
  );
}

export function ungueltig(el) {
  return suche(el, '[aria-invalid="true"]');
}

export function fehlertext(ctrl) {
  const ids = (ctrl.getAttribute("aria-describedby") ?? "").split(/\s+/).filter(Boolean);
  const wurzel = ctrl.getRootNode();
  return ids.map((id) => wurzel.getElementById?.(id)?.textContent ?? "").join(" ").trim();
}

export function tiefsterFokus() {
  let a = document.activeElement;
  while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
  return a;
}

/** Umgebende Elemente, auch über die Grenze eines Bausteins hinweg. */
function vorfahren(knoten) {
  const kette = [];
  for (let k = knoten; k; k = k.parentNode ?? k.host) kette.push(k);
  return kette;
}

export function enthaelt(bereich, ctrl) {
  return vorfahren(ctrl).includes(bereich);
}

export function sichtbarOhneAufklappen(ctrl) {
  return vorfahren(ctrl).every((k) => k.localName !== "details" || k.open);
}

export function istPflicht(ctrl) {
  return ctrl.required === true || ctrl.getAttribute("aria-required") === "true";
}

export async function fuelle(el, { km, liter, preis }) {
  if (km !== undefined) setze(el, "Kilometerstand", km);
  if (liter !== undefined) setze(el, "Menge", liter);
  if (preis !== undefined) setze(el, "Gesamtpreis", preis);
  await ruhe(3);
}

export async function speichern(el) {
  knopf(el, "Speichern").click();
  await ruhe(8);
}

/** Alle gesendeten Befehle als Text, zur Prüfung, dass verbotene Felder fehlen. */
export function alsText(aufrufe) {
  return JSON.stringify(aufrufe);
}

export function uhr(zeit = JETZT) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(zeit));
}

export function uhrZurueck() {
  vi.useRealTimers();
}

/** Position des ersten Elements, dessen eigener Text `muster` enthält. */
export function position(el, muster) {
  const alle = alleElemente(el);
  return alle.findIndex((e) =>
    [...e.childNodes].some((k) => k.nodeType === 3 && k.textContent.includes(muster)),
  );
}

export { alleElemente, ruhe, suche, text, warte };
