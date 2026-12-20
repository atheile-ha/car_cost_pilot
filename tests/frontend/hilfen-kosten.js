// Hilfen für die Tests der Ansichten "Kosten" und "Offene Posten" (AP7a Teil D). Alle Daten sind erfunden.
import { RECHTE, unterartenVoll } from "./hilfen.js";
import {
  ansichtOeffnen,
  AUSWAHL,
  beschriftung,
  feld,
  istGewaehlt,
  knopf,
  ruhe,
  setze,
  suche,
  text,
} from "./hilfen-erfassung.js";

export const KOSTEN = "/car_cost_pilot/kosten";
export const OFFEN = "/car_cost_pilot/offen";

export const KATEGORIEN = {
  behoerde: "Behörde/Steuer",
  versicherung: "Versicherung",
  leasing_miete: "Leasing/Miete",
  pflege: "Pflege",
  wartung: "Wartung/Reparatur",
  sonstiges: "Sonstiges",
  dienstwagen: "Dienstwagen",
  einnahme: "Einnahme",
  einnahme_energie: "Erstattung Heimladen",
};

export const AUSWAHL_KOSTEN = {
  ...AUSWAHL,
  unterarten: unterartenVoll({ pflege: ["Wäsche", "Politur"], wartung: ["Inspektion", "Reifen"] }),
};

export const ART_AUSGABE = "Ausgabe";
export const ART_EINNAHME = "Erstattung/Einnahme";

/** Ein Kostenposten, wie ihn `kostenposten` liefert. */
export function posten(nr, extra = {}) {
  return {
    id: `k${nr}`,
    fahrzeug_id: "f1",
    datum: "2026-11-01",
    kategorie: "pflege",
    unterart: null,
    bezeichnung: `Posten ${nr}`,
    betrag_cent: 5000,
    positionen: null,
    km: null,
    leistung_von: null,
    leistung_bis: null,
    durchgefuehrt_von: null,
    material: null,
    bemerkung: null,
    tags: [],
    erstellt_von: "u1",
    status: "gebucht",
    regel_id: null,
    regel_faellig_am: null,
    ...extra,
  };
}

/** Ein offener Posten aus einer Regel (kein Erfasser). */
export function offen(nr, extra = {}) {
  return posten(nr, {
    kategorie: "versicherung",
    bezeichnung: `Offen ${nr}`,
    betrag_cent: 40000,
    status: "offen",
    erstellt_von: null,
    regel_id: "r1",
    datum: "2026-12-01",
    regel_faellig_am: "2026-12-01",
    ...extra,
  });
}

/** Antwort von `kostenposten`: nach `status` gefiltert wie der Server. */
export function kostenAntwort(zeilen) {
  return (nachricht) => ({
    eintraege: zeilen.filter(
      (z) =>
        z.fahrzeug_id === nachricht.fahrzeug_id && (nachricht.status === undefined || z.status === nachricht.status),
    ),
  });
}

export const tasten = (el, name) =>
  suche(el, "button").filter((b) => b.textContent.replace(/\s+/g, " ").trim() === name);

/** Tag-Nummer n (1 = 02.01.2026) als Datum. */
export const tagN = (n) => new Date(Date.UTC(2026, 0, 1 + n, 9, 0)).toISOString().slice(0, 10);

/** Öffnet "Kosten". */
export async function kostenOeffnen({ zeilen = [], rechte = RECHTE.admin, antworten = {}, narrow = false, warteAuf } = {}) {
  return ansichtOeffnen(KOSTEN, {
    rechte,
    narrow,
    antworten: {
      kostenposten: kostenAntwort(zeilen),
      auswahllisten: AUSWAHL_KOSTEN,
      ...antworten,
    },
    warteAuf: warteAuf ?? (zeilen.find((z) => z.bezeichnung)?.bezeichnung ?? "Testwagen 1"),
  });
}

/** Öffnet "Kosten" mit dem Formular "Neuer Kostenposten". */
export async function formularOeffnen({ fahrzeuge, antworten = {}, rechte = RECHTE.beides, zeilen = [] } = {}) {
  const r = await kostenOeffnen({
    rechte,
    zeilen,
    antworten: { ...(fahrzeuge ? { fahrzeuge: { eintraege: fahrzeuge } } : {}), ...antworten },
    warteAuf: "Neuer Kostenposten",
  });
  knopf(r.el, "Neuer Kostenposten").click();
  await ruhe(6);
  return r;
}

/** Kategoriefeld des Formulars: In der Ansicht steht daneben der Filter, nur das Formularfeld ist Pflicht. */
export function kategorieFeld(el) {
  const felder = suche(el, "label")
    .filter((l) => beschriftung(l).startsWith("Kategorie"))
    .map((l) => l.control ?? l.querySelector("input, select, textarea"))
    .filter(Boolean);
  return felder.find((c) => c.required === true || c.getAttribute("aria-required") === "true") ?? felder[felder.length - 1];
}

export function kategorieWaehlen(el, schluessel) {
  const ctrl = kategorieFeld(el);
  if (!ctrl) throw new Error("Kategoriefeld nicht gefunden.");
  ctrl.value = schluessel;
  ctrl.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
  ctrl.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
}

/** Optionen eines Auswahlfeldes als [Wert, Text]. */
export function optionen(ctrl) {
  return [...ctrl.querySelectorAll("option")].map((o) => [o.value, o.textContent.trim()]);
}

/** Art des Betrags: Auswahlfeld oder Schaltergruppe; liefert den sichtbaren Text der Wahl. */
export function artWahl(el) {
  const ctrl = feld(el, "Art des Betrags");
  if (ctrl && ctrl.localName === "select") return ctrl.selectedOptions[0]?.textContent.trim();
  const treffer = [ART_AUSGABE, ART_EINNAHME].find((n) => {
    const k = knopf(el, n);
    return k && istGewaehlt(k);
  });
  if (treffer) return treffer;
  const radios = suche(el, "input[type=radio]").filter((r) => r.checked);
  return radios.map((r) => beschriftung(r.labels?.[0] ?? r.closest("label"))).find(Boolean);
}

export function artSetzen(el, name) {
  const ctrl = feld(el, "Art des Betrags");
  if (ctrl && ctrl.localName === "select") {
    const option = [...ctrl.options].find((o) => o.textContent.trim() === name);
    setze(el, "Art des Betrags", option.value);
    return;
  }
  const k = knopf(el, name);
  if (k) {
    k.click();
    return;
  }
  const radio = suche(el, "input[type=radio]").find((r) => beschriftung(r.labels?.[0] ?? r.closest("label")) === name);
  radio.click();
}

// ----------------------------------------------------------- Positionen
const hinzufuegen = (el) =>
  suche(el, "button").find((b) => /Position/.test(b.textContent) && /hinzufügen/.test(b.textContent));
const entfernenTasten = (el) =>
  suche(el, "button").filter((b) => /Position/.test(b.textContent + (b.getAttribute("aria-label") ?? "")) && /(entfernen|löschen)/i.test(b.textContent + (b.getAttribute("aria-label") ?? "")));

function marken(el, muster, ausser = []) {
  return suche(el, "label")
    .filter((l) => muster.test(beschriftung(l)) && !ausser.some((a) => a.test(beschriftung(l))))
    .map((l) => l.control ?? l.querySelector("input, select, textarea"))
    .filter(Boolean);
}

/** Bezeichnungsfelder: das erste gehört dem Posten, die übrigen den Positionen. */
export function positionsBezeichnungen(el) {
  return marken(el, /Bezeichnung/).slice(1);
}

/** Betragsfelder der Positionen (ohne Gesamtbetrag, Art und Originalbetrag). */
export function positionsBetraege(el) {
  const alle = marken(el, /Betrag/, [/Art des Betrags/, /Original/, /Gesamt/]);
  const gesamt = feld(el, "Gesamtbetrag") ?? alle[0];
  return alle.filter((c) => c !== gesamt);
}

/** Feld für den Gesamtbetrag. */
export function gesamtFeld(el) {
  return feld(el, "Gesamtbetrag") ?? feld(el, "Betrag");
}

export function positionHinzufuegen(el) {
  const taste = hinzufuegen(el);
  if (!taste) throw new Error("Schaltfläche zum Hinzufügen einer Position fehlt.");
  taste.click();
}

export async function positionenAnlegen(el, liste) {
  for (const p of liste) {
    positionHinzufuegen(el);
    await ruhe(3);
    const i = positionsBezeichnungen(el).length - 1;
    positionsBezeichnungen(el)[i].value = p.bezeichnung;
    positionsBezeichnungen(el)[i].dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    const betrag = positionsBetraege(el)[i];
    betrag.value = p.betrag;
    betrag.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    betrag.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(3);
  }
}

export function positionEntfernen(el, index = 0) {
  entfernenTasten(el)[index].click();
}

export { hinzufuegen as positionTaste };

/** Füllt die Pflichtfelder eines gültigen Postens. */
export async function kostenFuellen(el, werte = {}) {
  const w = { kategorie: "pflege", bezeichnung: "Wäsche Beispiel", betrag: "12,50", ...werte };
  if (w.kategorie) kategorieWaehlen(el, w.kategorie);
  await ruhe(3);
  if (w.bezeichnung !== undefined) setze(el, "Bezeichnung", w.bezeichnung);
  if (w.betrag !== undefined && w.betrag !== null) setze(el, "Betrag", w.betrag);
  if (w.km !== undefined) setze(el, "Kilometerstand", w.km);
  await ruhe(3);
}

export async function kostenSpeichern(el) {
  knopf(el, "Speichern").click();
  await ruhe(8);
}

export { text };
