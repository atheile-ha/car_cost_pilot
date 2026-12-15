// AP7a D3: weitere Verhaltensfälle der Ansicht "Kosten" (Karten, Fehler, Formular, Auswahl).
import { afterEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE, wirfFehler } from "./hilfen.js";
import { ansichtOeffnen, benziner, knopf, ruhe, suche, text } from "./hilfen-erfassung.js";
import { AUSWAHL_KOSTEN, KOSTEN, kostenAntwort, kostenOeffnen, posten, tagN, tasten } from "./hilfen-kosten.js";

afterEach(aufraeumen);

const alarme = (el) => suche(el, '[role="alert"]');

describe("Abruf der Posten", () => {
  it("Fehler beim Abruf: Meldung, keine Liste", async () => {
    const { el } = await kostenOeffnen({
      antworten: { kostenposten: wirfFehler("unknown_error", "Servertext-Fehler") },
      warteAuf: "Testwagen 1",
    });
    await ruhe(8);
    expect(alarme(el).length).toBeGreaterThan(0);
    expect(text(el)).not.toContain("Posten 1");
  });

  it("Antwort ohne Liste: Meldung statt Absturz", async () => {
    const { el } = await kostenOeffnen({ antworten: { kostenposten: {} }, warteAuf: "Testwagen 1" });
    await ruhe(8);
    expect(alarme(el).length).toBeGreaterThan(0);
  });
});

describe("Fahrzeugauswahl", () => {
  it("ohne laufendes Besitzverhältnis wird kein Fahrzeug vorgewählt", async () => {
    const fahrzeuge = [benziner(1, {}, { ende: "2025-01-01" })];
    const { el, aufrufe } = await kostenOeffnen({
      zeilen: [posten(1)],
      antworten: { fahrzeuge: { eintraege: fahrzeuge } },
      warteAuf: "Testwagen 1",
    });
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(0);
    expect(text(el)).toContain("Testwagen 1");
    expect(text(el)).toMatch(/beendet/i);
  });

  it("ohne Fahrzeug werden keine Posten abgerufen und keine Tabelle gezeigt", async () => {
    const { el, aufrufe } = await ansichtOeffnen(KOSTEN, {
      rechte: RECHTE.admin,
      antworten: { fahrzeuge: { eintraege: [] }, auswahllisten: AUSWAHL_KOSTEN, kostenposten: kostenAntwort([]) },
    });
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(0);
    expect(suche(el, "table")).toHaveLength(0);
    expect(text(el)).not.toContain("Testwagen");
  });
});

describe("Kartenansicht (schmal)", () => {
  const zeilen = [
    posten(1, { bezeichnung: "Alt", datum: tagN(1), kategorie: "pflege", unterart: "Wäsche" }),
    posten(2, {
      bezeichnung: "Neu",
      datum: tagN(5),
      km: 12345,
      leistung_von: "2026-10-01",
      leistung_bis: "2026-10-31",
      durchgefuehrt_von: "Werkstatt Beispiel",
      material: "Öl",
      bemerkung: "Hinweis",
      tags: ["Urlaub"],
      positionen: [{ bezeichnung: "Teil A", betrag_cent: 2000 }],
    }),
    posten(3, { bezeichnung: "Gleich", datum: tagN(5) }),
  ];

  it("zeigt Karten statt Tabelle, neueste zuerst, mit allen Angaben", async () => {
    const { el } = await kostenOeffnen({ zeilen, narrow: true, warteAuf: "Neu" });
    expect(suche(el, "table")).toHaveLength(0);
    expect(suche(el, "article.eintrag")).toHaveLength(3);
    const t = text(el);
    expect(t.indexOf("Neu")).toBeLessThan(t.indexOf("Alt"));
    expect(t.indexOf("Gleich")).toBeLessThan(t.indexOf("Alt"));
    for (const s of ["Pflege / Wäsche", "12.345", "Werkstatt Beispiel", "Öl", "Hinweis", "Urlaub", "Teil A"]) {
      expect(t, s).toContain(s);
    }
  });

  it("Ändern ersetzt die Karte durch das Formular, Abbrechen bringt sie zurück", async () => {
    const { el } = await kostenOeffnen({ zeilen, narrow: true, warteAuf: "Neu" });
    tasten(el, "Ändern")[0].click();
    await ruhe(6);
    expect(suche(el, "ccp-kosten-formular")).toHaveLength(1);
    expect(suche(el, "article.eintrag")).toHaveLength(3);
    knopf(el, "Abbrechen").click();
    await ruhe(6);
    expect(suche(el, "ccp-kosten-formular")).toHaveLength(0);
    expect(text(el)).toContain("Neu");
  });
});

describe("Löschen", () => {
  it("zweites Tippen während des Löschens sendet nicht erneut", async () => {
    const offene = aufschiebbar();
    const { el, aufrufe } = await kostenOeffnen({
      zeilen: [posten(1, { bezeichnung: "Weg", erstellt_von: "u1" })],
      warteAuf: "Weg",
      antworten: { kostenposten_loeschen: () => offene.versprechen },
    });
    tasten(el, "Löschen")[0].click();
    await ruhe(5);
    const taste = knopf(el, "Ja, löschen");
    taste.click();
    taste.click();
    await ruhe(4);
    expect(aufrufeVon(aufrufe, "kostenposten_loeschen")).toHaveLength(1);
    offene.aufloesen({});
    await ruhe(4);
  });

  it("anderer Fehler beim Löschen: Meldung, kein erneutes Laden", async () => {
    const { el, aufrufe } = await kostenOeffnen({
      zeilen: [posten(1, { bezeichnung: "Weg", erstellt_von: "u1" })],
      warteAuf: "Weg",
      antworten: { kostenposten_loeschen: wirfFehler("unknown_error", "Servertext-Fehler") },
    });
    const vorher = aufrufeVon(aufrufe, "kostenposten").length;
    tasten(el, "Löschen")[0].click();
    await ruhe(5);
    knopf(el, "Ja, löschen").click();
    await ruhe(8);
    expect(alarme(el).length).toBeGreaterThan(0);
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(vorher);
    expect(knopf(el, "Ja, löschen")).toBeUndefined();
  });
});
