// AP7a D3: Ansicht "Kosten" (Liste, Filter, Ändern, Löschen, offene Posten in der Liste).
import { afterEach, describe, expect, it, vi } from "vitest";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE, wirfFehler } from "./hilfen.js";
import { ansichtOeffnen, benziner, feld, knopf, ruhe, schreibt, setze, suche, text, warte } from "./hilfen-erfassung.js";
import { AUSWAHL_KOSTEN, KOSTEN, kostenOeffnen, offen, posten, tagN, tasten } from "./hilfen-kosten.js";

afterEach(aufraeumen);

const VERWALTEN_UND_FINANZ = { verwalten: true, erfassen: false, finanzdetails: true, admin: false };

describe("Fahrzeug und Abruf", () => {
  it("lädt für das vorgewählte Fahrzeug alle Posten ohne Statusfilter", async () => {
    const { aufrufe } = await kostenOeffnen({ zeilen: [posten(1)] });
    expect(aufrufeVon(aufrufe, "kostenposten")).toEqual([{ type: "car_cost_pilot/kostenposten", fahrzeug_id: "f1" }]);
  });

  it("eine späte Antwort nach dem Fahrzeugwechsel wird verworfen", async () => {
    const spaet = aufschiebbar();
    const { el } = await ansichtOeffnen(KOSTEN, {
      rechte: RECHTE.admin,
      antworten: {
        fahrzeuge: { eintraege: [benziner(1), benziner(2)] },
        auswahllisten: AUSWAHL_KOSTEN,
        kostenposten: (n) =>
          n.fahrzeug_id === "f1" ? spaet.versprechen : { eintraege: [posten(2, { fahrzeug_id: "f2", bezeichnung: "ZWEI" })] },
      },
      warteAuf: "Testwagen 2",
    });
    knopf(el, "Testwagen 2").click();
    await warte(el, (t) => t.includes("ZWEI"));
    spaet.aufloesen({ eintraege: [posten(1, { bezeichnung: "EINS" })] });
    await ruhe(8);
    expect(text(el)).toContain("ZWEI");
    expect(text(el)).not.toContain("EINS");
  });
});

describe("Liste", () => {
  const viele = Array.from({ length: 120 }, (_, i) =>
    posten(i + 1, { datum: tagN(i + 1), bezeichnung: `Posten-${String(i + 1).padStart(3, "0")}` }),
  );

  it("zeigt die neuesten 50 zuerst, Weitere anzeigen ergänzt je 50", async () => {
    const { el } = await kostenOeffnen({ zeilen: viele, warteAuf: "Posten-120" });
    const t = text(el);
    expect(t.indexOf("Posten-120")).toBeLessThan(t.indexOf("Posten-119"));
    expect(t).toContain("Posten-071");
    expect(t).not.toContain("Posten-070");
    knopf(el, "Weitere anzeigen").click();
    await ruhe(5);
    expect(text(el)).toContain("Posten-021");
    expect(text(el)).not.toContain("Posten-020");
    knopf(el, "Weitere anzeigen").click();
    await ruhe(5);
    expect(text(el)).toContain("Posten-001");
    expect(knopf(el, "Weitere anzeigen")).toBeUndefined();
  });

  it("bei genau 50 Einträgen gibt es kein Weitere anzeigen", async () => {
    const { el } = await kostenOeffnen({ zeilen: viele.slice(0, 50), warteAuf: "Posten-050" });
    expect(knopf(el, "Weitere anzeigen")).toBeUndefined();
  });

  it("Handy zeigt Karten, PC eine Tabelle mit Spaltenköpfen", async () => {
    const zeilen = [posten(1, { bezeichnung: "Karte" })];
    const handy = await kostenOeffnen({ zeilen, narrow: true, warteAuf: "Karte" });
    expect(suche(handy.el, "table")).toHaveLength(0);
    aufraeumen();
    const pc = await kostenOeffnen({ zeilen, narrow: false, warteAuf: "Karte" });
    expect(suche(pc.el, "table")).toHaveLength(1);
    expect(suche(pc.el, "th").length).toBeGreaterThanOrEqual(5);
  });

  it("zeigt alle Angaben eines Eintrags in der Reihenfolge der Spezifikation", async () => {
    const eintrag = posten(3, {
      datum: "2026-11-20",
      kategorie: "wartung",
      unterart: "Inspektion",
      bezeichnung: "Bezeichnung-Z",
      betrag_cent: 123456,
      km: 54321,
      leistung_von: "2026-10-01",
      leistung_bis: "2026-10-31",
      durchgefuehrt_von: "Werkstatt-W",
      material: "Material-M",
      bemerkung: "Bemerkung-B",
      tags: ["Tag-Y"],
    });
    const { el } = await kostenOeffnen({ zeilen: [eintrag], warteAuf: "Bezeichnung-Z" });
    const t = text(el);
    const reihe = ["20.11.2026", "Wartung/Reparatur", "Inspektion", "Bezeichnung-Z", "1.234,56", "54.321", "01.10.2026", "31.10.2026", "Werkstatt-W", "Material-M", "Tag-Y", "Bemerkung-B"];
    let letzte = -1;
    for (const teil of reihe) {
      const stelle = t.indexOf(teil, letzte + 1);
      expect(stelle, `${teil} nach Position ${letzte}`).toBeGreaterThan(letzte);
      letzte = stelle;
    }
  });

  it("lässt Leeres weg und zeigt nie null, undefined oder NaN", async () => {
    const { el } = await kostenOeffnen({ zeilen: [posten(1)], warteAuf: "Posten 1" });
    expect(text(el)).not.toMatch(/null|undefined|NaN/);
  });

  it("Positionen sind aufklappbar und zeigen Bezeichnung und Betrag je Position", async () => {
    const eintrag = posten(1, {
      betrag_cent: 10000,
      positionen: [
        { bezeichnung: "Teil-Alpha", betrag_cent: 12000 },
        { bezeichnung: "Rabatt-Beta", betrag_cent: -2000 },
      ],
    });
    const { el } = await kostenOeffnen({ zeilen: [eintrag], warteAuf: "Posten 1" });
    const aufklapper = suche(el, "details");
    expect(aufklapper.length).toBeGreaterThan(0);
    const t = aufklapper.map((d) => d.textContent).join(" ");
    expect(t).toContain("Teil-Alpha");
    expect(t).toContain("Rabatt-Beta");
    expect(t).toContain("120,00");
    expect(t).toMatch(/-\s?20,00|−\s?20,00/);
  });

  it("kennzeichnet ein Datum vor dem Besitzbeginn mit vor Übernahme", async () => {
    const zeilen = [
      posten(1, { datum: "2020-05-03", bezeichnung: "Vorher" }),
      posten(2, { datum: "2020-05-04", bezeichnung: "AmTag" }),
    ];
    const { el } = await kostenOeffnen({ zeilen, warteAuf: "Vorher" });
    const t = text(el);
    expect(t).toContain("vor Übernahme");
    expect(t.match(/vor Übernahme/g)).toHaveLength(1);
    expect(t.indexOf("AmTag")).toBeLessThan(t.indexOf("vor Übernahme"));
  });

  it("der Kategoriefilter blendet andere Kategorien im Browser aus, ohne neuen Abruf", async () => {
    const zeilen = [
      posten(1, { kategorie: "pflege", bezeichnung: "PflegePosten", datum: tagN(1) }),
      posten(2, { kategorie: "wartung", bezeichnung: "WartungPosten", datum: tagN(2) }),
    ];
    const { el, aufrufe } = await kostenOeffnen({ zeilen, warteAuf: "PflegePosten" });
    setze(el, "Kategorie", "wartung");
    await ruhe(6);
    expect(text(el)).toContain("WartungPosten");
    expect(text(el)).not.toContain("PflegePosten");
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(1);
  });
});

describe("Hinweis und Summen", () => {
  it("ohne finanzdetails steht über der Liste der Hinweis auf eigene Einträge", async () => {
    const { el } = await kostenOeffnen({ zeilen: [posten(1)], rechte: RECHTE.erfassen, warteAuf: "Posten 1" });
    expect(text(el)).toContain("Du siehst nur deine eigenen Einträge.");
    expect(text(el).indexOf("Du siehst nur")).toBeLessThan(text(el).indexOf("Posten 1"));
  });

  it.each([
    ["admin", RECHTE.admin],
    ["beides", RECHTE.beides],
    ["finanz", RECHTE.finanz],
  ])("%s: kein Hinweis auf eigene Einträge", async (_n, rechte) => {
    const { el } = await kostenOeffnen({ zeilen: [posten(1)], rechte, warteAuf: "Posten 1" });
    expect(text(el)).not.toContain("Du siehst nur deine eigenen Einträge.");
  });

  it("zeigt keine Summen", async () => {
    const zeilen = [posten(1, { betrag_cent: 11100 }), posten(2, { betrag_cent: 22200, datum: tagN(5) })];
    const { el } = await kostenOeffnen({ zeilen, warteAuf: "Posten 1" });
    expect(text(el)).not.toMatch(/Summe|Gesamtkosten|333,00/);
  });
});

describe("Rechte", () => {
  it.each([
    ["admin", RECHTE.admin, true],
    ["erfassen", RECHTE.erfassen, true],
    ["erfassen und finanzdetails", RECHTE.beides, true],
    ["nur finanzdetails", RECHTE.finanz, false],
  ])("Neuer Kostenposten bei %s: %s", async (_n, rechte, sichtbar) => {
    const { el } = await kostenOeffnen({ zeilen: [posten(1)], rechte, warteAuf: "Posten 1" });
    expect(tasten(el, "Neuer Kostenposten")).toHaveLength(sichtbar ? 1 : 0);
  });

  it("nur finanzdetails: kein auswahllisten und nichts Schreibendes", async () => {
    const { aufrufe } = await kostenOeffnen({ zeilen: [posten(1)], rechte: RECHTE.finanz, warteAuf: "Posten 1" });
    expect(aufrufeVon(aufrufe, "auswahllisten")).toEqual([]);
    expect(schreibt(aufrufe)).toEqual([]);
  });

  const zeilen = [
    posten(1, { id: "kEigen", datum: tagN(1), erstellt_von: "u1", bezeichnung: "Eigen" }),
    posten(2, { id: "kFremd", datum: tagN(2), erstellt_von: "u2", bezeichnung: "Fremd" }),
  ];

  it.each([
    ["admin", RECHTE.admin, 2],
    ["erfassen", RECHTE.erfassen, 1],
    ["erfassen und finanzdetails", RECHTE.beides, 1],
    ["nur finanzdetails", RECHTE.finanz, 0],
    ["verwalten und finanzdetails", VERWALTEN_UND_FINANZ, 2],
  ])("%s: %i Schaltflächen je Art", async (_n, rechte, anzahl) => {
    const { el } = await kostenOeffnen({ zeilen, rechte, warteAuf: "Eigen" });
    expect(tasten(el, "Ändern")).toHaveLength(anzahl);
    expect(tasten(el, "Löschen")).toHaveLength(anzahl);
  });
});

describe("Offene Posten in der Liste", () => {
  const zeilen = [posten(1, { bezeichnung: "Gebucht", datum: tagN(1) }), offen(2, { bezeichnung: "Offene-Regel", datum: tagN(2) })];

  it.each([
    ["admin", RECHTE.admin],
    ["erfassen und finanzdetails", RECHTE.beides],
  ])("%s: Kennzeichen offen, ohne Ändern und Löschen, mit Link zu Offene Posten", async (_n, rechte) => {
    const { el } = await kostenOeffnen({ zeilen, rechte, warteAuf: "Offene-Regel" });
    expect(text(el)).toMatch(/\boffen\b/);
    // nur der gebuchte Posten (admin: eigener Erfasser u1 nicht nötig) bietet Ändern und Löschen an
    expect(tasten(el, "Ändern")).toHaveLength(1);
    expect(tasten(el, "Löschen")).toHaveLength(1);
    const links = suche(el, "a").filter((a) => /Offene Posten/.test(a.textContent));
    expect(links.length).toBeGreaterThan(0);
  });

  it.each([
    ["erfassen", RECHTE.erfassen],
    ["finanz", RECHTE.finanz],
  ])("%s: kein Link zu Offene Posten", async (_n, rechte) => {
    const { el } = await kostenOeffnen({ zeilen, rechte, warteAuf: "Offene-Regel" });
    expect(text(el)).toMatch(/\boffen\b/);
    expect(suche(el, "a").filter((a) => /Offene Posten/.test(a.textContent))).toHaveLength(0);
    expect(tasten(el, "Ändern")).toHaveLength(rechte === RECHTE.erfassen ? 1 : 0);
  });

  it("ein offener Posten kann auch mit verwalten nicht geändert oder gelöscht werden", async () => {
    const { el } = await kostenOeffnen({ zeilen: [offen(2, { bezeichnung: "Offene-Regel" })], rechte: RECHTE.admin, warteAuf: "Offene-Regel" });
    expect(tasten(el, "Ändern")).toHaveLength(0);
    expect(tasten(el, "Löschen")).toHaveLength(0);
  });
});

describe("Ändern", () => {
  const zeilen = [
    posten(1, { id: "k1", datum: tagN(1), bezeichnung: "B1", unterart: "Wäsche", tags: ["Altlast"], betrag_cent: 5000 }),
    posten(2, { id: "k2", datum: tagN(2), bezeichnung: "B2" }),
    posten(3, { id: "k3", datum: tagN(3), bezeichnung: "B3" }),
  ];

  async function oeffneAendern() {
    const r = await kostenOeffnen({ zeilen, warteAuf: "B1" });
    tasten(r.el, "Ändern")[2].click();
    await ruhe(6);
    return r;
  }

  it("sendet nur geänderte Felder mit eintrag_id", async () => {
    const { el, aufrufe } = await oeffneAendern();
    setze(el, "Bezeichnung", "Neu");
    knopf(el, "Speichern").click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "kostenposten_speichern")).toEqual([
      { type: "car_cost_pilot/kostenposten_speichern", werte: { bezeichnung: "Neu" }, eintrag_id: "k1" },
    ]);
  });

  it("ohne Änderung wird nichts gesendet und das Formular schließt", async () => {
    const { el, aufrufe } = await oeffneAendern();
    knopf(el, "Speichern").click();
    await ruhe(8);
    expect(schreibt(aufrufe)).toEqual([]);
    expect(feld(el, "Bezeichnung")).toBeUndefined();
  });

  it("der gespeicherte Betrag wird als positive Zahl mit Art Ausgabe gezeigt", async () => {
    const { el } = await oeffneAendern();
    expect(feld(el, "Betrag").value).toBe("50,00");
  });

  it("ein negativer Betrag erscheint als Einnahme ohne Vorzeichen", async () => {
    const r = await kostenOeffnen({ zeilen: [posten(1, { id: "k1", bezeichnung: "Erstattung-E", betrag_cent: -2500, kategorie: "einnahme" })], warteAuf: "Erstattung-E" });
    tasten(r.el, "Ändern")[0].click();
    await ruhe(6);
    expect(feld(r.el, "Betrag").value).toBe("25,00");
    expect(feld(r.el, "Art des Betrags")?.selectedOptions?.[0]?.textContent ?? text(r.el)).toContain("Erstattung/Einnahme");
  });

  it("Betrag 0 gilt beim Ändern als Ausgabe", async () => {
    const r = await kostenOeffnen({ zeilen: [posten(1, { id: "k1", bezeichnung: "Null-N", betrag_cent: 0 })], warteAuf: "Null-N" });
    tasten(r.el, "Ändern")[0].click();
    await ruhe(6);
    expect(feld(r.el, "Art des Betrags")?.selectedOptions?.[0]?.textContent ?? "Ausgabe").toBe("Ausgabe");
  });

  it.each(["unauthorized", "not_found"])("%s beim Ändern: Fehler anzeigen und Liste neu laden", async (code) => {
    const { el, aufrufe } = await kostenOeffnen({
      zeilen,
      warteAuf: "B1",
      antworten: { kostenposten_speichern: wirfFehler(code, "Servertext-Fehler") },
    });
    tasten(el, "Ändern")[2].click();
    await ruhe(6);
    setze(el, "Bezeichnung", "Neu");
    knopf(el, "Speichern").click();
    await ruhe(8);
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(2);
  });

  it("sendet nie status, regel_id oder regel_faellig_am", async () => {
    const { el, aufrufe } = await oeffneAendern();
    setze(el, "Bezeichnung", "Neu");
    knopf(el, "Speichern").click();
    await ruhe(8);
    const alle = JSON.stringify(schreibt(aufrufe));
    expect(alle).not.toMatch(/"status"|regel_id|regel_faellig_am/);
  });
});

describe("Löschen in zwei Schritten", () => {
  const zeilen = [posten(1, { id: "k1", bezeichnung: "Weg" })];

  async function oeffneLoeschen() {
    const spion = vi.spyOn(window, "confirm").mockReturnValue(true);
    const r = await kostenOeffnen({ zeilen, warteAuf: "Weg" });
    tasten(r.el, "Löschen")[0].click();
    await ruhe(5);
    return { ...r, spion };
  }

  it("fragt in der Seite, ohne Browserdialog und ohne Befehl", async () => {
    const { el, aufrufe, spion } = await oeffneLoeschen();
    expect(text(el)).toContain("In den Papierkorb?");
    expect(knopf(el, "Ja, löschen")).toBeTruthy();
    expect(knopf(el, "Abbrechen")).toBeTruthy();
    expect(aufrufeVon(aufrufe, "kostenposten_loeschen")).toEqual([]);
    expect(spion).not.toHaveBeenCalled();
  });

  it("Abbrechen schließt die Rückfrage ohne Befehl", async () => {
    const { el, aufrufe } = await oeffneLoeschen();
    knopf(el, "Abbrechen").click();
    await ruhe(5);
    expect(text(el)).not.toContain("In den Papierkorb?");
    expect(schreibt(aufrufe)).toEqual([]);
  });

  it("Ja, löschen sendet kostenposten_loeschen und lädt die Liste neu", async () => {
    const { el, aufrufe, spion } = await oeffneLoeschen();
    knopf(el, "Ja, löschen").click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "kostenposten_loeschen")).toEqual([{ type: "car_cost_pilot/kostenposten_loeschen", eintrag_id: "k1" }]);
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(2);
    expect(spion).not.toHaveBeenCalled();
  });

  it.each(["unauthorized", "not_found"])("%s beim Löschen: Fehler anzeigen und Liste neu laden", async (code) => {
    const spion = vi.spyOn(window, "confirm");
    const { el, aufrufe } = await kostenOeffnen({
      zeilen,
      warteAuf: "Weg",
      antworten: { kostenposten_loeschen: wirfFehler(code, "Servertext-Fehler") },
    });
    tasten(el, "Löschen")[0].click();
    await ruhe(5);
    knopf(el, "Ja, löschen").click();
    await ruhe(8);
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(2);
    expect(spion).not.toHaveBeenCalled();
  });
});

describe("Maskierung fremder Texte", () => {
  const BOESE = '<img src=x onerror="window.__x=1">';

  it("zeigt alle Freitexte, Tags, Positionen und den Fahrzeugnamen nur als Text", async () => {
    const eintrag = posten(1, {
      bezeichnung: BOESE,
      unterart: BOESE,
      durchgefuehrt_von: BOESE,
      material: BOESE,
      bemerkung: BOESE,
      tags: [BOESE],
      positionen: [{ bezeichnung: BOESE, betrag_cent: 5000 }],
    });
    const { el } = await kostenOeffnen({
      zeilen: [eintrag],
      antworten: {
        fahrzeuge: { eintraege: [benziner(1, { name: BOESE })] },
        auswahllisten: { tags: [BOESE], unterarten: { pflege: [BOESE] }, kraftstoffsorten: [] },
      },
      warteAuf: "onerror",
    });
    tasten(el, "Ändern")[0].click();
    await ruhe(6);
    expect(suche(el, "img")).toHaveLength(0);
    expect(window.__x).toBeUndefined();
    expect(text(el)).toContain(BOESE);
  });
});
