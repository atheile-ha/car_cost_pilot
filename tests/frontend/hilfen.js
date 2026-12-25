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

/** Die neun Kategorien in der Reihenfolge der Vorgabe (A2). */
export const KATEGORIEN_REIHE = [
  "versicherung",
  "behoerde",
  "wartung",
  "pflege",
  "leasing_miete",
  "dienstwagen",
  "sonstiges",
  "einnahme",
  "einnahme_energie",
];

/** Unterarten in der echten Form (A2): alle neun Kategorien kommen immer vor, auch leer. */
export const unterartenVoll = (extra = {}) => ({ ...Object.fromEntries(KATEGORIEN_REIHE.map((k) => [k, []])), ...extra });

/** Antwort von `auswahllisten` in der echten Form (A2), alle Listen leer, alle Kategorien aktiv. */
export const AUSWAHL_LEER = {
  tags: [],
  unterarten: unterartenVoll(),
  kraftstoffsorten: { benzin: [], diesel: [], lpg: [], cng: [] },
  kategorien: KATEGORIEN_REIHE.map((schluessel) => ({ schluessel, name: null, aktiv: true })),
};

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
    auswahllisten: () => AUSWAHL_LEER,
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

// ------------------------------------------------------------ AP7b: Ersatz für Browserfunktionen, die jsdom nicht hat

/** jsdom kennt `showModal` und `close` des <dialog> nicht: Ersatz mit `open`, `close`-Ereignis und `returnValue`. */
export function dialogErsatz() {
  const proto = globalThis.HTMLDialogElement.prototype;
  proto.showModal = function showModal() {
    this.setAttribute("open", "");
    this.modalOffen = true;
  };
  proto.show = function show() {
    this.setAttribute("open", "");
  };
  proto.close = function close(wert) {
    if (!this.hasAttribute("open")) return;
    this.removeAttribute("open");
    this.modalOffen = false;
    if (wert !== undefined) this.returnValue = wert;
    this.dispatchEvent(new Event("close"));
  };
}

/** Ersatz für `ResizeObserver`: `groesse(el, breite)` meldet eine Breite an alle Beobachter dieses Elements. */
export const beobachter = { liste: [], getrennt: 0 };

export function resizeObserverErsatz() {
  beobachter.liste = [];
  beobachter.getrennt = 0;
  globalThis.ResizeObserver = class {
    constructor(rueckruf) {
      this.rueckruf = rueckruf;
      this.ziele = new Set();
      beobachter.liste.push(this);
    }

    observe(ziel) {
      this.ziele.add(ziel);
    }

    unobserve(ziel) {
      this.ziele.delete(ziel);
    }

    disconnect() {
      this.ziele.clear();
      beobachter.getrennt += 1;
    }
  };
}

/** Meldet die Breite `breite` für jedes beobachtete Element. */
export async function groesse(breite) {
  for (const b of beobachter.liste) {
    const eintraege = [...b.ziele].map((ziel) => {
      for (const eigenschaft of ["clientWidth", "offsetWidth"]) {
        Object.defineProperty(ziel, eigenschaft, { configurable: true, value: breite });
      }
      ziel.getBoundingClientRect = () => ({ width: breite, height: 600, top: 0, left: 0, right: breite, bottom: 600 });
      return { target: ziel, contentRect: { width: breite, height: 600 }, borderBoxSize: [{ inlineSize: breite }] };
    });
    if (eintraege.length) b.rueckruf(eintraege, b);
  }
  await ruhe(4);
}

/** Alle Navigationseinträge (ohne doppelte Adressen), jeweils {text, href}. */
export function navEintraege(el) {
  const gesehen = new Set();
  return navLinks(el)
    .map((a) => ({ text: a.textContent.replace(/\s+/g, " ").trim(), href: a.getAttribute("href"), a }))
    .filter((e) => (gesehen.has(e.href) ? false : gesehen.add(e.href)));
}

/** Antippbarer Eintrag einer schmalen Liste (ohne eigene Zeile „Details“), der den Text enthält. */
export const eintragZeile = (el, teil) =>
  alleElemente(el)
    .filter((e) => e.localName !== "button" && (e.getAttribute("tabindex") === "0" || e.getAttribute("role") === "button"))
    .filter((e) => text(e).includes(teil))
    .at(-1);

/** Einträge der Energieliste: Tabellenzeilen mit Zellen bzw. am Handy die antippbaren Zeilen. */
export function energieEintrag(el, i = 0) {
  const zeile = alleElemente(el).filter(
    (e) =>
      (e.localName === "tr" && e.querySelector("td")) ||
      (e.localName !== "tr" && e.localName !== "button" && e.getAttribute("role") === "button"),
  )[i];
  return zeile?.querySelector("td") ?? zeile;
}

/** Öffnet den Dialog eines Eintrags über die Zeile. */
export async function oeffneEintrag(el, i = 0) {
  energieEintrag(el, i).click();
  await ruhe(8);
}
