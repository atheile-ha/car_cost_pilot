// AP7a D4: weitere Verhaltensfälle der Ansicht "Offene Posten".
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE, wirfFehler } from "./hilfen.js";
import { ansichtOeffnen, feld, knopf, ruhe, setze, suche, uhr, uhrZurueck, ungueltig } from "./hilfen-erfassung.js";
import { AUSWAHL_KOSTEN, kostenAntwort, offen, OFFEN, tasten, text } from "./hilfen-kosten.js";

beforeEach(() => uhr());
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

async function oeffnen({ zeilen = [], rechte = RECHTE.beides, fahrzeuge, antworten = {}, warteAuf } = {}) {
  return ansichtOeffnen(OFFEN, {
    rechte,
    antworten: {
      kostenposten: kostenAntwort(zeilen),
      auswahllisten: AUSWAHL_KOSTEN,
      ...(fahrzeuge ? { fahrzeuge: { eintraege: fahrzeuge } } : {}),
      ...antworten,
    },
    warteAuf: warteAuf ?? (zeilen[0]?.bezeichnung ?? "Keine offenen Posten."),
  });
}

async function bestaetigen(r) {
  knopf(r.el, "Bestätigen").click();
  await ruhe(6);
}

describe("Abruf und Sortierung", () => {
  it("unauthorized beim Abruf lädt die Rechte neu", async () => {
    const { aufrufe } = await ansichtOeffnen(OFFEN, {
      rechte: RECHTE.beides,
      antworten: { kostenposten: wirfFehler("unauthorized"), auswahllisten: AUSWAHL_KOSTEN },
    });
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "rechte").length).toBeGreaterThanOrEqual(2);
  });

  it("ohne Fälligkeit zählt das Datum, gleiche Termine behalten ihre Reihenfolge", async () => {
    const zeilen = [
      offen(1, { regel_faellig_am: null, datum: "2026-12-10" }),
      offen(2, { regel_faellig_am: "2026-12-05" }),
      offen(3, { regel_faellig_am: "2026-12-10" }),
      offen(4, { regel_faellig_am: null, datum: "2026-11-20" }),
    ];
    const { el } = await oeffnen({ zeilen });
    const t = text(el);
    const reihe = ["Offen 4", "Offen 2", "Offen 1", "Offen 3"].map((n) => t.indexOf(n));
    expect(reihe).toEqual([...reihe].sort((a, b) => a - b));
    expect(reihe.every((i) => i >= 0)).toBe(true);
  });
});

describe("Anzeige", () => {
  it("nennt Kategorie und Unterart", async () => {
    const { el } = await oeffnen({ zeilen: [offen(1, { kategorie: "pflege", unterart: "Wäsche" })] });
    expect(text(el)).toContain("Pflege / Wäsche");
  });

  it("das Formular lässt sich nicht abschicken, die Seite lädt nicht neu", async () => {
    const r = await oeffnen({ zeilen: [offen(1)] });
    await bestaetigen(r);
    const formular = suche(r.el, "form")[0];
    const ereignis = new Event("submit", { bubbles: true, cancelable: true });
    formular.dispatchEvent(ereignis);
    expect(ereignis.defaultPrevented).toBe(true);
    expect(aufrufeVon(r.aufrufe, "posten_bestaetigen")).toHaveLength(0);
  });
});

describe("Bestätigen mit leeren Pflichtfeldern", () => {
  it("leerer Betrag: Fehler am Betrag, nichts gesendet", async () => {
    const r = await oeffnen({ zeilen: [offen(1)] });
    await bestaetigen(r);
    setze(r.el, "Betrag", "");
    knopf(r.el, "Buchen").click();
    await ruhe(8);
    expect(ungueltig(r.el)).toHaveLength(1);
    expect(feld(r.el, "Betrag").getAttribute("aria-invalid")).toBe("true");
    expect(aufrufeVon(r.aufrufe, "posten_bestaetigen")).toHaveLength(0);
  });

  it("leeres Datum: Fehler am Datum, nichts gesendet", async () => {
    const r = await oeffnen({ zeilen: [offen(1)] });
    await bestaetigen(r);
    setze(r.el, "Datum", "");
    knopf(r.el, "Buchen").click();
    await ruhe(8);
    expect(ungueltig(r.el)).toHaveLength(1);
    expect(feld(r.el, "Datum").getAttribute("aria-invalid")).toBe("true");
    expect(aufrufeVon(r.aufrufe, "posten_bestaetigen")).toHaveLength(0);
  });

  it("geleerte Bemerkung wird als null gesendet", async () => {
    const r = await oeffnen({ zeilen: [offen(1, { bemerkung: "alt" })] });
    await bestaetigen(r);
    setze(r.el, "Bemerkung", "");
    knopf(r.el, "Buchen").click();
    await ruhe(8);
    const a = aufrufeVon(r.aufrufe, "posten_bestaetigen");
    expect(a).toHaveLength(1);
    const { type, eintrag_id: id, ...rest } = a[0];
    expect(rest).toEqual({ bemerkung: null });
  });
});

describe("Löschen: Fehler und Doppeltippen", () => {
  it("Fehler beim Löschen: Meldung, Bestätigung geschlossen", async () => {
    const r = await oeffnen({
      zeilen: [offen(1)],
      rechte: RECHTE.admin,
      antworten: { kostenposten_loeschen: wirfFehler("not_found", "Servertext-Fehler") },
    });
    knopf(r.el, "Löschen").click();
    await ruhe(4);
    knopf(r.el, "Ja, löschen").click();
    await ruhe(8);
    expect(knopf(r.el, "Ja, löschen")).toBeUndefined();
    expect(suche(r.el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(tasten(r.el, "Löschen")).toHaveLength(1);
  });

  it("zweites Tippen während des Löschens sendet nicht erneut", async () => {
    const offene = aufschiebbar();
    const r = await oeffnen({
      zeilen: [offen(1)],
      rechte: RECHTE.admin,
      antworten: { kostenposten_loeschen: () => offene.versprechen },
    });
    knopf(r.el, "Löschen").click();
    await ruhe(4);
    const taste = knopf(r.el, "Ja, löschen");
    taste.click();
    taste.click();
    await ruhe(4);
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(1);
    offene.aufloesen({});
    await ruhe(4);
  });
});

