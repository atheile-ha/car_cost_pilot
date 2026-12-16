// AP7a C3, C5, C7, D2, D3: letzte Verhaltensfälle (Doppeltippen beim Löschen, Vorzeichen in Positionen,
// leere Pflichtangaben, leere Altwerte beim Ändern, Neuanlage ohne aktives Fahrzeug).
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE } from "./hilfen.js";
import {
  ansichtOeffnen,
  benziner,
  feld,
  fehlertext,
  knopf,
  ruhe,
  setze,
  speichern,
  suche,
  tankung,
  TANKUNGEN,
  uhr,
  uhrZurueck,
} from "./hilfen-erfassung.js";
import {
  formularOeffnen,
  kostenFuellen,
  kostenOeffnen,
  kostenSpeichern,
  posten,
  positionsBetraege,
  tasten,
} from "./hilfen-kosten.js";

beforeEach(() => uhr());
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const KOSTEN_SPEICHERN = "kostenposten_speichern";
const TANKUNG_SPEICHERN = "tankung_speichern";

async function kostenAendern(zeile) {
  const r = await kostenOeffnen({ zeilen: [zeile], warteAuf: zeile.bezeichnung });
  tasten(r.el, "Ändern")[0].click();
  await ruhe(6);
  return r;
}

async function tankungAendern(eintrag) {
  const r = await ansichtOeffnen(TANKUNGEN, {
    rechte: RECHTE.admin,
    antworten: { tankungen: { eintraege: [eintrag] } },
    warteAuf: "Testwagen 1",
  });
  await ruhe(6);
  tasten(r.el, "Ändern")[0].click();
  await ruhe(5);
  return r;
}

describe("Neuer Kostenposten ohne aktives Fahrzeug (D2, D3)", () => {
  it("wird gespeichert, ohne dass eine Liste für ein nicht gewähltes Fahrzeug geladen wird", async () => {
    const beendet = benziner(1, {}, { ende: "2025-01-01" });
    const r = await formularOeffnen({ fahrzeuge: [beendet] });
    expect(aufrufeVon(r.aufrufe, "kostenposten")).toHaveLength(0);
    await kostenFuellen(r.el);
    await kostenSpeichern(r.el);
    const a = aufrufeVon(r.aufrufe, KOSTEN_SPEICHERN);
    expect(a).toHaveLength(1);
    expect(a[0].werte.fahrzeug_id).toBe("f1");
    expect(aufrufeVon(r.aufrufe, "kostenposten")).toHaveLength(0);
  });
});

describe("Doppeltippen im Löschdialog (C3)", () => {
  it("Kosten: zweites Tippen während des Löschens sendet nicht erneut", async () => {
    const offene = aufschiebbar();
    const r = await kostenOeffnen({
      zeilen: [posten(1)],
      rechte: RECHTE.admin,
      antworten: { kostenposten_loeschen: () => offene.versprechen },
    });
    tasten(r.el, "Löschen")[0].click();
    await ruhe(5);
    const taste = knopf(r.el, "Ja, löschen");
    taste.click();
    taste.click();
    await ruhe(4);
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(1);
    offene.aufloesen({});
    await ruhe(6);
  });

  it("Tankungen: zweites Tippen während des Löschens sendet nicht erneut", async () => {
    const offene = aufschiebbar();
    const r = await ansichtOeffnen(TANKUNGEN, {
      rechte: RECHTE.admin,
      antworten: { tankungen: { eintraege: [tankung(1)] }, tankung_loeschen: () => offene.versprechen },
      warteAuf: "Testwagen 1",
    });
    await ruhe(6);
    tasten(r.el, "Löschen")[0].click();
    await ruhe(5);
    const taste = knopf(r.el, "Ja, löschen");
    taste.click();
    taste.click();
    await ruhe(4);
    expect(aufrufeVon(r.aufrufe, "tankung_loeschen")).toHaveLength(1);
    offene.aufloesen({});
    await ruhe(6);
  });
});

describe("Positionen mit Vorzeichen beim Ändern (D2)", () => {
  it.each([
    [
      "Rabatt in einer Ausgabe",
      posten(1, {
        betrag_cent: 800,
        positionen: [
          { bezeichnung: "Teil", betrag_cent: 1000 },
          { bezeichnung: "Rabatt", betrag_cent: -200 },
        ],
      }),
      ["10,00", "-2,00"],
    ],
    [
      "positive Zeile in einer Einnahme",
      posten(1, {
        kategorie: "einnahme",
        betrag_cent: -3000,
        positionen: [
          { bezeichnung: "Rückzahlung", betrag_cent: -4000 },
          { bezeichnung: "Gebühr", betrag_cent: 1000 },
        ],
      }),
      ["40,00", "-10,00"],
    ],
  ])("%s wird mit Minuszeichen angezeigt und bleibt ohne Änderung unverändert", async (_n, zeile, erwartet) => {
    const r = await kostenAendern(zeile);
    expect(positionsBetraege(r.el).map((c) => c.value)).toEqual(erwartet);
    await kostenSpeichern(r.el);
    expect(aufrufeVon(r.aufrufe, KOSTEN_SPEICHERN)).toHaveLength(0);
    expect(suche(r.el, "ccp-kosten-formular")).toHaveLength(0);
  });
});

describe("Leeres Datum im Kostenformular (D2)", () => {
  it("wird als Pflichtfehler gemeldet, nichts wird gesendet", async () => {
    const r = await formularOeffnen();
    await kostenFuellen(r.el, { bezeichnung: "" });
    setze(r.el, "Datum", "");
    await ruhe(3);
    await kostenSpeichern(r.el);
    expect(aufrufeVon(r.aufrufe, KOSTEN_SPEICHERN)).toHaveLength(0);
    const datum = feld(r.el, "Datum");
    expect(datum.getAttribute("aria-invalid")).toBe("true");
    const pflicht = fehlertext(feld(r.el, "Bezeichnung"));
    expect(pflicht).not.toBe("");
    expect(fehlertext(datum)).toBe(pflicht);
  });

  it("ein fünfstelliges Jahr wird als ungültiges Datum abgewiesen, nichts wird gesendet", async () => {
    const r = await formularOeffnen();
    await kostenFuellen(r.el, { bezeichnung: "Reifen" });
    const datum = feld(r.el, "Datum");
    datum.value = "20266-01-01";
    expect(datum.value).toBe("20266-01-01");
    datum.dispatchEvent(new Event("input", { bubbles: true }));
    datum.dispatchEvent(new Event("change", { bubbles: true }));
    await ruhe(3);
    await kostenSpeichern(r.el);
    expect(aufrufeVon(r.aufrufe, KOSTEN_SPEICHERN)).toHaveLength(0);
    expect(feld(r.el, "Datum").getAttribute("aria-invalid")).toBe("true");
    expect(fehlertext(feld(r.el, "Datum"))).not.toBe("");
  });
});

describe("Tankung ändern mit leeren und vorhandenen Altwerten (C5, C7)", () => {
  it("leere Texte als Altwert gelten als unverändert", async () => {
    const r = await tankungAendern(tankung(1, { kommentar: "", anzeige_verbrauch: "" }));
    expect(feld(r.el, "Kommentar").value).toBe("");
    setze(r.el, "Kilometerstand", "1500");
    await speichern(r.el);
    const a = aufrufeVon(r.aufrufe, TANKUNG_SPEICHERN);
    expect(a).toHaveLength(1);
    expect(a[0].werte).toEqual({ km: 1500 });
  });

  it("ein vorhandener Anzeigeverbrauch wird übernommen und nur bei Änderung gesendet", async () => {
    const r = await tankungAendern(tankung(1, { anzeige_verbrauch: "6.5" }));
    expect(feld(r.el, "Anzeigeverbrauch").value).toBe("6.5");
    setze(r.el, "Kilometerstand", "1500");
    await speichern(r.el);
    expect(aufrufeVon(r.aufrufe, TANKUNG_SPEICHERN)[0].werte).toEqual({ km: 1500 });
  });
});
