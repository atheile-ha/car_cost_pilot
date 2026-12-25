// Fehler aus der Abnahme im Formular "Kostenposten". Alle Daten sind erfunden.
// Ein neu angelegtes Fahrzeug hat ein leeres Pflichtfeld-Profil; bei Wartung ist dann der
// Kilometerstand Pflicht.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, suche, text } from "./hilfen.js";
import { benziner, feld, knopf, ruhe, setze, uhr, uhrZurueck } from "./hilfen-erfassung.js";
import {
  formularOeffnen,
  kategorieWaehlen,
  kostenFuellen,
  kostenOeffnen,
  kostenSpeichern,
  optionen,
  posten,
} from "./hilfen-kosten.js";
import { vorbereiten } from "./hilfen-ap7b.js";

const OHNE_PROFIL = () => benziner(1, { pflichtfelder: {} });
const WARTUNG = posten(1, {
  kategorie: "wartung",
  unterart: "Inspektion",
  bezeichnung: "Werkstattbesuch Beispiel",
  km: 15000,
});

const unterarten = (el) => {
  const c = feld(el, "Unterart");
  return c ? optionen(c).map(([wert]) => wert).filter(Boolean) : [];
};

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

async function bearbeitenOeffnen(narrow) {
  const r = await kostenOeffnen({
    zeilen: [WARTUNG],
    narrow,
    antworten: {
      fahrzeuge: { eintraege: [OHNE_PROFIL()] },
      kostenposten_speichern: { id: "k1" },
    },
  });
  if (narrow) {
    knopf(r.el, "Werkstattbesuch Beispiel").click();
    await ruhe(6);
  }
  // Symbolknöpfe tragen ihren Namen nur in aria-label.
  suche(r.el, "button")
    .filter((b) => (b.getAttribute("aria-label") ?? b.textContent).trim() === "Bearbeiten")
    .at(-1)
    .click();
  await ruhe(10);
  return r;
}

describe("FIX-010 Kostenposten Wartung bearbeiten", () => {
  it.each([
    ["Liste am Rechner", false],
    ["Detailansicht am Handy", true],
  ])("test_FIX-010 Dialog zeigt die Werte des Postens (%s)", async (_name, narrow) => {
    const { el } = await bearbeitenOeffnen(narrow);
    expect(feld(el, "Bezeichnung")?.value).toBe("Werkstattbesuch Beispiel");
    expect(feld(el, "Unterart")?.value).toBe("Inspektion");
    expect(feld(el, "Kilometerstand")?.value?.replace(/\D/g, "")).toBe("15000");
  });

  it("test_FIX-010 geaendert speichern sendet den Posten ohne internen Fehler", async () => {
    const { el, aufrufe } = await bearbeitenOeffnen(false);
    // Ohne Änderung wird nichts gesendet.
    setze(el, "Bezeichnung", "Werkstattbesuch geändert");
    await ruhe(3);
    await kostenSpeichern(el);
    expect(text(el)).not.toContain("Interner Fehler");
    const gesendet = aufrufeVon(aufrufe, "kostenposten_speichern");
    expect(gesendet).toHaveLength(1);
    expect(gesendet[0].eintrag_id).toBe("k1");
  });
});

async function neuOeffnen() {
  return formularOeffnen({
    fahrzeuge: [OHNE_PROFIL()],
    antworten: { kostenposten_speichern: { id: "k9" } },
  });
}

describe("FIX-011 neuer Kostenposten Wartung", () => {
  it("test_FIX-011 Wartung direkt gewaehlt zeigt die Unterarten der Wartung", async () => {
    const { el } = await neuOeffnen();
    kategorieWaehlen(el, "wartung");
    await ruhe(5);
    expect(unterarten(el)).toEqual(["Inspektion", "Reifen"]);
  });

  it("test_FIX-011 Wechsel auf Wartung ersetzt die Unterarten der alten Kategorie", async () => {
    const { el } = await neuOeffnen();
    kategorieWaehlen(el, "pflege");
    await ruhe(5);
    expect(unterarten(el)).toEqual(["Wäsche", "Politur"]);
    kategorieWaehlen(el, "wartung");
    await ruhe(5);
    expect(unterarten(el)).toEqual(["Inspektion", "Reifen"]);
  });

  it("test_FIX-011 Wartung laesst sich nach Kategoriewechsel speichern", async () => {
    const { el, aufrufe } = await neuOeffnen();
    kategorieWaehlen(el, "pflege");
    await ruhe(5);
    await kostenFuellen(el, { kategorie: "wartung", bezeichnung: "Werkstatt Beispiel", betrag: "80,00", km: "15000" });
    await kostenSpeichern(el);
    expect(text(el)).not.toContain("Interner Fehler");
    const gesendet = aufrufeVon(aufrufe, "kostenposten_speichern");
    expect(gesendet).toHaveLength(1);
    expect(gesendet[0].werte.kategorie).toBe("wartung");
    expect(["Inspektion", "Reifen", null, undefined, ""]).toContain(gesendet[0].werte.unterart);
  });

  it("test_FIX-011 Wartung ohne Kilometerstand meldet das Pflichtfeld statt eines internen Fehlers", async () => {
    const { el, aufrufe } = await neuOeffnen();
    await kostenFuellen(el, { kategorie: "wartung", bezeichnung: "Werkstatt Beispiel", betrag: "80,00" });
    setze(el, "Kilometerstand", "");
    await kostenSpeichern(el);
    expect(text(el)).not.toContain("Interner Fehler");
    expect(feld(el, "Kilometerstand")?.required || feld(el, "Kilometerstand")?.getAttribute("aria-required") === "true").toBeTruthy();
    expect(aufrufeVon(aufrufe, "kostenposten_speichern")).toHaveLength(0);
  });
});
