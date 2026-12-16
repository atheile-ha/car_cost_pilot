// AP7a C3, C7: Randfälle der Ansicht "Tankungen" (Ladefehler, Löschfehler, Karten, Fahrzeugwechsel).
import { afterEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, wirfFehler } from "./hilfen.js";
import {
  ansichtOeffnen,
  benziner,
  knopf,
  ruecklauf,
  ruhe,
  suche,
  tankung,
  TANKUNGEN,
  text,
} from "./hilfen-erfassung.js";

afterEach(aufraeumen);

const tasten = (el, name) => suche(el, "button").filter((b) => b.textContent.replace(/\s+/g, " ").trim() === name);

async function liste(eintraege, { zeilen = [], antworten = {}, narrow = false, warteAuf } = {}) {
  return ansichtOeffnen(TANKUNGEN, {
    rechte: RECHTE.admin,
    narrow,
    antworten: { tankungen: { eintraege }, tankungsliste: { eintraege: zeilen }, ...antworten },
    warteAuf: warteAuf ?? (eintraege.length ? (eintraege.find((e) => e.kommentar)?.kommentar ?? "Tankungen") : "Testwagen 1"),
  });
}

describe("Ladefehler der Liste", () => {
  it("zeigt den Text des Servers, wenn die Belege nicht geladen werden können", async () => {
    const { el } = await liste([], { antworten: { tankungen: wirfFehler("ungueltige_daten", "Belege kaputt") } });
    await ruhe(8);
    expect(text(el)).toContain("Belege kaputt");
  });

  it("meldet fehlende Verbindung, wenn die Antwort keine Einträge enthält", async () => {
    const { el } = await liste([], { antworten: { tankungen: {} } });
    await ruhe(8);
    expect(text(el)).toContain("Keine Verbindung zu Home Assistant.");
  });

  it.each([
    ["die berechneten Werte nicht geladen werden", wirfFehler("ungueltige_daten", "Werte kaputt")],
    ["die berechneten Werte ohne Einträge antworten", {}],
  ])("zeigt die Belege weiter, wenn %s", async (_n, antwort) => {
    const { el } = await liste([tankung(1, { kommentar: "Beleg bleibt" })], { antworten: { tankungsliste: antwort } });
    await ruhe(8);
    expect(text(el)).toContain("Beleg bleibt");
  });
});

describe("Anzeige einzelner Felder", () => {
  it("lässt fehlende Währung, unbekannte Merker und fehlende Tags leer", async () => {
    const e = tankung(1, {
      kommentar: "Fremd",
      original_betrag_cent: 10500,
      waehrung: null,
      merker: ["unbekannter_merker"],
      tags: undefined,
    });
    const { el } = await liste([e], { zeilen: [ruecklauf({ gefahren: null })] });
    await ruhe(6);
    expect(text(el)).toContain("105,00");
    expect(text(el)).not.toContain("unbekannter_merker");
  });

  it("zeigt Karten ohne Währung und ohne Merker für Einträge mit fehlenden Werten", async () => {
    const e = tankung(1, { kommentar: "Karte", km: null, betrag_cent: null, kraftstoffsorte: null, land: null, merker: undefined });
    const { el } = await liste([e], { narrow: true });
    await ruhe(6);
    expect(text(el)).toContain("Karte");
  });
});

describe("Karten und Formular", () => {
  it("öffnet in der schmalen Ansicht das Formular innerhalb der Karte", async () => {
    const { el } = await liste([tankung(1, { kommentar: "Karte" })], { narrow: true });
    tasten(el, "Ändern")[0].click();
    await ruhe(8);
    expect(suche(el, "ccp-tankung-formular")).toHaveLength(1);
    expect(suche(el, "table")).toHaveLength(0);
  });

  it.each([
    ["mit Text", { text: "Bitte neu laden" }, "Bitte neu laden"],
    ["ohne Text", undefined, "Interner Fehler. Details im Protokoll von Home Assistant."],
  ])("ccp-neuladen %s zeigt eine Meldung, schließt das Formular und lädt neu", async (_n, detail, erwartet) => {
    const { el, aufrufe } = await liste([tankung(1, { kommentar: "Neu" })]);
    tasten(el, "Ändern")[0].click();
    await ruhe(8);
    suche(el, "ccp-tankung-formular")[0].dispatchEvent(new CustomEvent("ccp-neuladen", { bubbles: true, composed: true, detail }));
    await ruhe(8);
    expect(text(el)).toContain(erwartet);
    expect(suche(el, "ccp-tankung-formular")).toHaveLength(0);
    expect(aufrufeVon(aufrufe, "tankungen")).toHaveLength(2);
  });
});

describe("Löschen mit Fehler ohne Servertext", () => {
  it("zeigt den internen Fehler und lädt die Liste nicht neu", async () => {
    const { el, aufrufe } = await liste([tankung(1, { kommentar: "Weg" })], {
      antworten: { tankung_loeschen: { __fehler: { code: "ungueltige_daten" } } },
    });
    tasten(el, "Löschen")[0].click();
    await ruhe(5);
    knopf(el, "Ja, löschen").click();
    await ruhe(8);
    expect(text(el)).toContain("Interner Fehler. Details im Protokoll von Home Assistant.");
    expect(aufrufeVon(aufrufe, "tankungen")).toHaveLength(1);
  });
});

describe("Fahrzeugliste", () => {
  it("zeigt einen Hinweis, wenn kein Fahrzeug mit Kraftstoffantrieb vorhanden ist", async () => {
    const { el } = await liste([], { antworten: { fahrzeuge: { eintraege: [] } }, warteAuf: "Noch keine Fahrzeuge erfasst." });
    expect(text(el)).toContain("Noch keine Fahrzeuge erfasst.");
  });

  it("wählt kein Fahrzeug vor, wenn alle beendet sind, und zeigt keine Liste", async () => {
    const { el, aufrufe } = await liste([], {
      antworten: { fahrzeuge: { eintraege: [benziner(2, {}, { ende: "2025-01-01" })] } },
      warteAuf: "Testwagen 2",
    });
    await ruhe(6);
    expect(aufrufeVon(aufrufe, "tankungen")).toEqual([]);
    expect(text(el)).not.toContain("Noch keine Tankungen erfasst.");
  });
});

describe("Wiederanzeige der Ansicht", () => {
  async function wiederEinhaengen(el) {
    const ansicht = suche(el, "ccp-tankungen")[0];
    const eltern = ansicht.parentNode;
    ansicht.remove();
    eltern.appendChild(ansicht);
    await ruhe(10);
  }

  function fahrzeuge(zweite) {
    let n = 0;
    return () => {
      n += 1;
      return { eintraege: n === 1 ? [benziner(1)] : zweite };
    };
  }

  it("behält das gewählte Fahrzeug, wenn es weiter vorhanden ist", async () => {
    const { el, aufrufe } = await liste([], { antworten: { fahrzeuge: fahrzeuge([benziner(1)]) } });
    await wiederEinhaengen(el);
    expect(aufrufeVon(aufrufe, "fahrzeuge")).toHaveLength(2);
    expect(text(el)).toContain("Testwagen 1");
  });

  it("wählt das erste aktive Fahrzeug, wenn das gewählte nicht mehr vorhanden ist", async () => {
    const { el, aufrufe } = await liste([], { antworten: { fahrzeuge: fahrzeuge([benziner(2)]) } });
    await wiederEinhaengen(el);
    expect(aufrufeVon(aufrufe, "tankungen").map((a) => a.fahrzeug_id)).toEqual(["f1", "f2"]);
  });

  it("wählt nichts, wenn das gewählte Fahrzeug fehlt und nur beendete vorhanden sind", async () => {
    const { el, aufrufe } = await liste([], {
      antworten: { fahrzeuge: fahrzeuge([benziner(2, {}, { ende: "2025-01-01" })]) },
    });
    await wiederEinhaengen(el);
    expect(aufrufeVon(aufrufe, "tankungen").map((a) => a.fahrzeug_id)).toEqual(["f1"]);
    expect(text(el)).toContain("Testwagen 2");
  });
});
