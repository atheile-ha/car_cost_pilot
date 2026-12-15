// Gemeinsame Hilfen der Oberflächentests (AP6). Alle Daten sind erfunden.
import { vi } from "vitest";

export const PANEL = "car-cost-pilot-panel";
export const PANEL_DATEI = "../../custom_components/car_cost_pilot/frontend/panel.js";
export const VERSION = "0.6.0";

export const RECHTE = {
  admin: { verwalten: true, erfassen: true, finanzdetails: true, admin: true },
  erfassen: { verwalten: false, erfassen: true, finanzdetails: false, admin: false },
  finanz: { verwalten: false, erfassen: false, finanzdetails: true, admin: false },
  beides: { verwalten: false, erfassen: true, finanzdetails: true, admin: false },
  verwalten: { verwalten: true, erfassen: false, finanzdetails: false, admin: false },
  ohne: { verwalten: false, erfassen: false, finanzdetails: false, admin: false },
};

export function fahrzeug(nr, besitz, extra = {}) {
  return {
    id: `f${nr}`,
    name: `Testwagen ${nr}`,
    hersteller: "Beispielwerk",
    modell: `Modell ${nr}`,
    antrieb: "elektrisch",
    kraftstoffart: "strom",
    kennzeichen: `XX-T ${nr}`,
    baujahr: 2019,
    besitz,
    ...extra,
  };
}

export function besitz(extra = {}) {
  return {
    art: "kauf",
    beginn: "2020-05-04",
    km_beginn: 12345,
    ende: null,
    ende_geplant: 0,
    kaufpreis_cent: 2599900,
    ...extra,
  };
}

/** Fehler, wie ihn `hass.callWS` auslöst. */
export function fehler(code, message = "Servertext") {
  return { code, message };
}

/**
 * Erzeugt ein `hass`-Objekt mit protokollierendem `callWS`.
 * `antworten`: Typ ohne Präfix -> Wert, Funktion(Nachricht) oder Fehlerobjekt über `fehler`.
 */
export function erzeugeHass({ rechte = RECHTE.admin, antworten = {}, ...rest } = {}) {
  const aufrufe = [];
  const tabelle = {
    rechte: () => rechte,
    fahrzeuge: () => ({ eintraege: [] }),
    einstellungen: () => ({ papierkorb_tage: 41, protokoll_monate: 17, sync: {} }),
    ...antworten,
  };
  const hass = {
    language: "de",
    user: { id: "u1", is_admin: false },
    config: { time_zone: "Europe/Berlin" },
    dockedSidebar: "docked",
    callWS: vi.fn(async (nachricht) => {
      aufrufe.push(nachricht);
      const name = nachricht.type.replace("car_cost_pilot/", "");
      const antwort = tabelle[name];
      const wert = typeof antwort === "function" ? await antwort(nachricht) : antwort;
      if (wert && wert.__fehler) throw wert.__fehler;
      return wert;
    }),
    ...rest,
  };
  return { hass, aufrufe, tabelle };
}

export const wirfFehler = (code, message) => ({ __fehler: fehler(code, message) });
export const wirfOhneCode = () => ({ __fehler: new Error("Netz weg") });

export function aufrufeVon(aufrufe, name) {
  return aufrufe.filter((a) => a.type === `car_cost_pilot/${name}`);
}

export function aufruftypen(aufrufe) {
  return [...new Set(aufrufe.map((a) => a.type.replace("car_cost_pilot/", "")))].sort();
}

export function aufschiebbar() {
  let aufloesen;
  let ablehnen;
  const versprechen = new Promise((ja, nein) => {
    aufloesen = ja;
    ablehnen = nein;
  });
  return { versprechen, aufloesen, ablehnen };
}

/** Alle Knoten unterhalb von `wurzel`, auch in verschachtelten Shadow-DOMs. */
export function alleElemente(wurzel) {
  const ergebnis = [];
  const besuche = (knoten) => {
    for (const kind of knoten.children ?? []) {
      ergebnis.push(kind);
      besuche(kind);
      if (kind.shadowRoot) besuche(kind.shadowRoot);
    }
  };
  if (wurzel.shadowRoot) besuche(wurzel.shadowRoot);
  besuche(wurzel);
  return ergebnis;
}

export function suche(wurzel, selektor) {
  return alleElemente(wurzel).filter((e) => e.matches(selektor));
}

export function text(wurzel) {
  const teile = [];
  const besuche = (knoten) => {
    for (const kind of knoten.childNodes) {
      if (kind.nodeType === 3) teile.push(kind.textContent);
      else if (kind.nodeType === 1) {
        if (kind.localName !== "style") besuche(kind);
        if (kind.shadowRoot) besuche(kind.shadowRoot);
      }
    }
  };
  if (wurzel.shadowRoot) besuche(wurzel.shadowRoot);
  besuche(wurzel);
  return teile.join(" ").replace(/[\s  ]+/g, " ");
}

export async function ruhe(runden = 6) {
  for (let i = 0; i < runden; i += 1) {
    await new Promise((fertig) => setTimeout(fertig, 0));
  }
}

export async function warte(el, erwartung) {
  // vi.waitFor wiederholt nur, wenn der Rückruf wirft; ein Ergebnis false würde sofort durchgehen.
  await vi.waitFor(
    () => {
      if (!erwartung(text(el))) throw new Error("Erwarteter Text fehlt noch.");
    },
    { timeout: 2000, interval: 10 },
  );
}

export async function lade() {
  await import(PANEL_DATEI);
  return customElements.get(PANEL);
}

/** Erzeugt das Panel, setzt die Eigenschaften wie Home Assistant und hängt es ein. */
export async function oeffne(hass, { route = "/car_cost_pilot", narrow = false } = {}) {
  await lade();
  const el = document.createElement(PANEL);
  el.narrow = narrow;
  el.route = { prefix: "/car_cost_pilot", path: route };
  el.panel = { config: { version: VERSION } };
  el.hass = hass;
  document.body.appendChild(el);
  await ruhe();
  return el;
}

export function setzeRoute(el, pfad) {
  el.route = { prefix: "/car_cost_pilot", path: pfad };
}

export function navLinks(el) {
  return suche(el, "nav a");
}

export function linkMitText(el, wort) {
  return navLinks(el).find((a) => a.textContent.includes(wort));
}

export function aufraeumen() {
  document.body.replaceChildren();
  vi.restoreAllMocks();
}
