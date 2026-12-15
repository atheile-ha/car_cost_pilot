// AP7a C3, C7: Ansicht "Tankungen" (Liste, Ändern, Löschen).
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  alleElemente,
  aufraeumen,
  aufrufeVon,
  aufschiebbar,
  RECHTE,
  wirfFehler,
} from "./hilfen.js";
import {
  ansichtOeffnen,
  AUSWAHL,
  benziner,
  feld,
  istAn,
  knopf,
  position,
  ruecklauf,
  ruhe,
  schalter,
  schreibt,
  setze,
  suche,
  tankung,
  TANKUNGEN,
  text,
  umschalten,
  warte,
} from "./hilfen-erfassung.js";

afterEach(aufraeumen);

async function liste(eintraege, { zeilen = [], rechte = RECHTE.admin, antworten = {}, narrow = false, warteAuf } = {}) {
  return ansichtOeffnen(TANKUNGEN, {
    rechte,
    narrow,
    antworten: {
      tankungen: { eintraege },
      tankungsliste: { eintraege: zeilen },
      ...antworten,
    },
    warteAuf: warteAuf ?? (eintraege.length ? (eintraege.find((e) => e.kommentar)?.kommentar ?? "Tankungen") : "Testwagen 1"),
  });
}

const tagN = (n) => new Date(Date.UTC(2026, 0, 1 + n, 9, 0)).toISOString().replace(".000Z", "+00:00");
const tasten = (el, name) => suche(el, "button").filter((b) => b.textContent.replace(/\s+/g, " ").trim() === name);

describe("Fahrzeugauswahl", () => {
  it("kennzeichnet beendete Fahrzeuge, lässt Strom aus und wählt das erste aktive vor", async () => {
    const fahrzeuge = [
      benziner(2, {}, { ende: "2025-01-01" }),
      benziner(1),
      benziner(3, { kraftstoffart: "strom", antrieb: "elektro" }),
    ];
    const { el, aufrufe } = await liste([], { antworten: { fahrzeuge: { eintraege: fahrzeuge } }, warteAuf: "Testwagen 2" });
    await ruhe(6);
    expect(knopf(el, "Testwagen 2").textContent).toContain("beendet");
    expect(knopf(el, "Testwagen 1").textContent).not.toContain("beendet");
    expect(knopf(el, "Testwagen 3")).toBeUndefined();
    expect(aufrufeVon(aufrufe, "tankungen").map((a) => a.fahrzeug_id)).toEqual(["f1"]);
    expect(aufrufeVon(aufrufe, "tankungsliste").map((a) => a.fahrzeug_id)).toEqual(["f1"]);
  });

  it("eine späte Antwort nach dem Fahrzeugwechsel wird verworfen", async () => {
    const spaet = aufschiebbar();
    const { el } = await ansichtOeffnen(TANKUNGEN, {
      rechte: RECHTE.admin,
      antworten: {
        fahrzeuge: { eintraege: [benziner(1), benziner(2)] },
        tankungen: (n) =>
          n.fahrzeug_id === "f1" ? spaet.versprechen : { eintraege: [tankung(2, { id: "z", fahrzeug_id: "f2", kommentar: "ZWEI" })] },
      },
      warteAuf: "Testwagen 2",
    });
    knopf(el, "Testwagen 2").click();
    await warte(el, (t) => t.includes("ZWEI"));
    spaet.aufloesen({ eintraege: [tankung(1, { kommentar: "EINS" })] });
    await ruhe(8);
    expect(text(el)).toContain("ZWEI");
    expect(text(el)).not.toContain("EINS");
  });
});

describe("Liste", () => {
  const viele = Array.from({ length: 120 }, (_, i) =>
    tankung(i + 1, { id: `t${i + 1}`, zeitpunkt: tagN(i + 1), km: 100 + i, kommentar: `Eintrag-${String(i + 1).padStart(3, "0")}` }),
  );

  it("zeigt die neuesten 50 zuerst, Weitere anzeigen ergänzt je 50", async () => {
    const { el } = await liste(viele, { warteAuf: "Eintrag-120" });
    const t = text(el);
    expect(t.indexOf("Eintrag-120")).toBeLessThan(t.indexOf("Eintrag-119"));
    expect(t).toContain("Eintrag-071");
    expect(t).not.toContain("Eintrag-070");
    knopf(el, "Weitere anzeigen").click();
    await ruhe(5);
    expect(text(el)).toContain("Eintrag-021");
    expect(text(el)).not.toContain("Eintrag-020");
    knopf(el, "Weitere anzeigen").click();
    await ruhe(5);
    expect(text(el)).toContain("Eintrag-001");
    expect(knopf(el, "Weitere anzeigen")).toBeUndefined();
  });

  it("bei genau 50 Einträgen gibt es kein Weitere anzeigen", async () => {
    const { el } = await liste(viele.slice(0, 50), { warteAuf: "Eintrag-050" });
    expect(knopf(el, "Weitere anzeigen")).toBeUndefined();
  });

  it("Handy zeigt Karten, PC eine Tabelle mit Spaltenköpfen", async () => {
    const eintraege = [tankung(1, { kommentar: "Karte" })];
    const handy = await liste(eintraege, { narrow: true, warteAuf: "Karte" });
    expect(suche(handy.el, "table")).toHaveLength(0);
    aufraeumen();
    const pc = await liste(eintraege, { narrow: false, warteAuf: "Karte" });
    expect(suche(pc.el, "table")).toHaveLength(1);
    expect(suche(pc.el, "th").length).toBeGreaterThanOrEqual(5);
  });

  it("zeigt alle Angaben eines Eintrags in der Reihenfolge der Spezifikation", async () => {
    const eintrag = tankung(3, {
      zeitpunkt: "2026-11-20T09:15:00+01:00",
      km: 12345,
      menge_ml: 42100,
      betrag_cent: 6145,
      voll: 0,
      kraftstoffsorte: "Sorte-X",
      land: "CZ",
      waehrung: "CZK",
      original_betrag_cent: 150000,
      kurs_eur: "0.0402",
      anzeige_verbrauch: "7.5",
      tags: ["Tag-Y"],
      merker: ["reset"],
      kommentar: "Kommentar-Z",
    });
    const zeile = ruecklauf({ tankung_id: "t3", nummer: 3, gefahren: 411, cent_je_liter: "146.0", l_100km: "7.20", abweichung: "0.15" });
    const { el } = await liste([eintrag], { zeilen: [zeile], warteAuf: "Kommentar-Z" });
    const t = text(el);
    const reihe = ["20.11.2026", "12.345", "411", "42,10", "61,45", "1,46", "7,20", "7,5", "0,15", "Teilbetankung", "Sorte-X", "CZ", "Tag-Y", "Bordcomputer zurückgesetzt", "Kommentar-Z"];
    let letzte = -1;
    for (const teil of reihe) {
      const stelle = t.indexOf(teil, letzte + 1);
      expect(stelle, `${teil} nach Position ${letzte}`).toBeGreaterThan(letzte);
      letzte = stelle;
    }
    expect(t).toContain("1.500,00");
    expect(t).toContain("CZK");
  });

  it("lässt Leeres weg und zeigt nie null, undefined oder NaN", async () => {
    const { el } = await liste([tankung(1, { kommentar: null, tags: [], merker: [], kraftstoffsorte: null, land: null })], {
      warteAuf: "Testwagen 1",
    });
    await ruhe(6);
    const t = text(el);
    expect(t).not.toMatch(/null|undefined|NaN/);
    expect(t).not.toContain("Teilbetankung");
  });

  it("ordnet berechnete Werte über tankung_id zu, unabhängig von der Reihenfolge", async () => {
    const eintraege = [
      tankung(1, { id: "tA", zeitpunkt: tagN(1), kommentar: "KomA" }),
      tankung(2, { id: "tB", zeitpunkt: tagN(2), kommentar: "KomB" }),
      tankung(3, { id: "tC", zeitpunkt: tagN(3), kommentar: "KomC" }),
    ];
    const zeilen = [
      ruecklauf({ tankung_id: "tA", nummer: 1, gefahren: 311 }),
      ruecklauf({ tankung_id: "tC", nummer: 3, gefahren: 533 }),
      ruecklauf({ tankung_id: "tB", nummer: 2, gefahren: 422 }),
    ];
    const { el } = await liste(eintraege, { zeilen, warteAuf: "KomA" });
    const t = text(el);
    // neueste zuerst: C, B, A; Kommentar steht am Ende jedes Eintrags
    const marken = ["533", "KomC", "422", "KomB", "311", "KomA"];
    let letzte = -1;
    for (const m of marken) {
      const stelle = t.indexOf(m, letzte + 1);
      expect(stelle, m).toBeGreaterThan(letzte);
      letzte = stelle;
    }
  });

  it.each([
    ["ungueltige_daten", { tankungsliste: wirfFehler("ungueltige_daten") }],
    ["fehlende Zeile", { tankungsliste: { eintraege: [] } }],
  ])("%s: der Beleg erscheint ohne berechnete Werte", async (_n, antworten) => {
    const { el } = await liste([tankung(1, { kommentar: "OhneWerte" })], { antworten, warteAuf: "OhneWerte" });
    const t = text(el);
    expect(t).toContain("OhneWerte");
    expect(t).not.toMatch(/null|undefined|NaN/);
  });
});

describe("Ändern und Löschen nach Rechten", () => {
  const eintraege = [
    tankung(1, { id: "tEigen", zeitpunkt: tagN(1), erstellt_von: "u1", kommentar: "Eigen" }),
    tankung(2, { id: "tFremd", zeitpunkt: tagN(2), erstellt_von: "u2", kommentar: "Fremd" }),
  ];
  const VERWALTEN_UND_FINANZ = { verwalten: true, erfassen: false, finanzdetails: true, admin: false };

  it.each([
    ["admin", RECHTE.admin, 2],
    ["erfassen", RECHTE.erfassen, 1],
    ["erfassen und finanzdetails", RECHTE.beides, 1],
    ["nur finanzdetails", RECHTE.finanz, 0],
    ["verwalten und finanzdetails", VERWALTEN_UND_FINANZ, 2],
  ])("%s: %i Schaltflächen je Art", async (_n, rechte, anzahl) => {
    const { el } = await liste(eintraege, { rechte, warteAuf: "Eigen" });
    expect(tasten(el, "Ändern")).toHaveLength(anzahl);
    expect(tasten(el, "Löschen")).toHaveLength(anzahl);
  });
});

describe("Ändern", () => {
  const eintraege = [
    tankung(1, { id: "t1", zeitpunkt: tagN(1), kommentar: "K1", kraftstoffsorte: "Altsorte", tags: ["Altlast"] }),
    tankung(2, { id: "t2", zeitpunkt: tagN(2), kommentar: "K2" }),
    tankung(3, { id: "t3", zeitpunkt: tagN(3), kommentar: "K3" }),
  ];

  async function oeffneAendern(nr = 1) {
    const r = await liste(eintraege, { warteAuf: "K1" });
    tasten(r.el, "Ändern")[3 - nr].click();
    await ruhe(5);
    return r;
  }

  it("sendet nur geänderte Felder", async () => {
    const { el, aufrufe } = await oeffneAendern(1);
    setze(el, "Kilometerstand", "1500");
    knopf(el, "Speichern").click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toEqual([
      { type: "car_cost_pilot/tankung_speichern", werte: { km: 1500 }, eintrag_id: "t1" },
    ]);
  });

  it("ohne Änderung wird nichts gesendet und das Formular schließt", async () => {
    const { el, aufrufe } = await oeffneAendern(1);
    knopf(el, "Speichern").click();
    await ruhe(8);
    expect(schreibt(aufrufe)).toEqual([]);
    expect(feld(el, "Kilometerstand")).toBeUndefined();
  });

  it("Werte außerhalb der Auswahllisten bleiben wählbar und gehen nicht verloren", async () => {
    const { el, aufrufe } = await oeffneAendern(1);
    expect(feld(el, "Kraftstoffsorte").value).toBe("Altsorte");
    const tag = schalter(el, "Altlast");
    expect(tag).toBeTruthy();
    expect(istAn(tag)).toBe(true);
    setze(el, "Kommentar", "Neu");
    knopf(el, "Speichern").click();
    await ruhe(8);
    const w = aufrufeVon(aufrufe, "tankung_speichern")[0].werte;
    expect(w).toEqual({ kommentar: "Neu" });
  });

  it("ein geänderter Tag wird vollständig gesendet", async () => {
    const { el, aufrufe } = await oeffneAendern(1);
    umschalten(schalter(el, AUSWAHL.tags[0]));
    await ruhe(3);
    knopf(el, "Speichern").click();
    await ruhe(8);
    expect([...aufrufeVon(aufrufe, "tankung_speichern")[0].werte.tags].sort()).toEqual(["Altlast", AUSWAHL.tags[0]].sort());
  });

  it("immer nur ein Formular, an der Stelle des Eintrags", async () => {
    const { el } = await liste(eintraege, { warteAuf: "K1" });
    tasten(el, "Ändern")[2].click();
    await ruhe(5);
    expect(suche(el, "label").filter((l) => l.textContent.includes("Kilometerstand"))).toHaveLength(1);
    // neueste zuerst: K3, K2, K1; zweiter Knopf gehört zu K2
    tasten(el, "Ändern")[1].click();
    await ruhe(5);
    const labels = suche(el, "label").filter((l) => l.textContent.includes("Kilometerstand"));
    expect(labels).toHaveLength(1);
    const stelle = alleElemente(el).indexOf(labels[0]);
    expect(position(el, "K3")).toBeLessThan(stelle);
    expect(stelle).toBeLessThan(position(el, "K1"));
  });

  it.each(["unauthorized", "not_found"])("%s beim Ändern: Fehler anzeigen und Liste neu laden", async (code) => {
    const { el, aufrufe } = await liste(eintraege, {
      warteAuf: "K1",
      antworten: { tankung_speichern: wirfFehler(code, "Servertext-Fehler") },
    });
    tasten(el, "Ändern")[2].click();
    await ruhe(5);
    setze(el, "Kilometerstand", "1500");
    knopf(el, "Speichern").click();
    await ruhe(8);
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
    expect(aufrufeVon(aufrufe, "tankungen")).toHaveLength(2);
  });
});

describe("Löschen in zwei Schritten", () => {
  const eintraege = [tankung(1, { id: "t1", kommentar: "Weg" })];

  async function oeffneLoeschen() {
    const spion = vi.spyOn(window, "confirm").mockReturnValue(true);
    const r = await liste(eintraege, { warteAuf: "Weg" });
    tasten(r.el, "Löschen")[0].click();
    await ruhe(5);
    return { ...r, spion };
  }

  it("fragt in der Seite, ohne Browserdialog und ohne Befehl", async () => {
    const { el, aufrufe, spion } = await oeffneLoeschen();
    expect(text(el)).toContain("In den Papierkorb?");
    expect(knopf(el, "Ja, löschen")).toBeTruthy();
    expect(knopf(el, "Abbrechen")).toBeTruthy();
    expect(aufrufeVon(aufrufe, "tankung_loeschen")).toEqual([]);
    expect(spion).not.toHaveBeenCalled();
  });

  it("Abbrechen schließt die Rückfrage ohne Befehl", async () => {
    const { el, aufrufe } = await oeffneLoeschen();
    knopf(el, "Abbrechen").click();
    await ruhe(5);
    expect(text(el)).not.toContain("In den Papierkorb?");
    expect(schreibt(aufrufe)).toEqual([]);
  });

  it("Ja, löschen sendet tankung_loeschen und lädt die Liste neu", async () => {
    const { el, aufrufe, spion } = await oeffneLoeschen();
    knopf(el, "Ja, löschen").click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "tankung_loeschen")).toEqual([{ type: "car_cost_pilot/tankung_loeschen", eintrag_id: "t1" }]);
    expect(aufrufeVon(aufrufe, "tankungen")).toHaveLength(2);
    expect(spion).not.toHaveBeenCalled();
  });

  it.each(["unauthorized", "not_found"])("%s beim Löschen: Fehler anzeigen und Liste neu laden", async (code) => {
    const spion = vi.spyOn(window, "confirm");
    const { el, aufrufe } = await liste(eintraege, {
      warteAuf: "Weg",
      antworten: { tankung_loeschen: wirfFehler(code, "Servertext-Fehler") },
    });
    tasten(el, "Löschen")[0].click();
    await ruhe(5);
    knopf(el, "Ja, löschen").click();
    await ruhe(8);
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
    expect(aufrufeVon(aufrufe, "tankungen")).toHaveLength(2);
    expect(spion).not.toHaveBeenCalled();
  });
});

describe("Maskierung fremder Texte", () => {
  const BOESE = '<img src=x onerror="window.__x=1">';

  it("zeigt Kommentar, Tags, Sorte, Fahrzeugnamen und Listen nur als Text", async () => {
    const fz = benziner(1, { name: BOESE });
    const eintrag = tankung(1, { kommentar: BOESE, tags: [BOESE], kraftstoffsorte: BOESE });
    const { el } = await liste([eintrag], {
      antworten: { fahrzeuge: { eintraege: [fz] }, auswahllisten: { tags: [BOESE], unterarten: {}, kraftstoffsorten: [BOESE] } },
      warteAuf: "onerror",
    });
    tasten(el, "Ändern")[0].click();
    await ruhe(6);
    expect(suche(el, "img")).toHaveLength(0);
    expect(window.__x).toBeUndefined();
    expect(text(el)).toContain(BOESE);
  });
});
