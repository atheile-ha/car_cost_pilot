// AP7a D1: Randfälle der Ansicht "Kosten" (Wiederanzeige, Fehler ohne Text, Tags, unbekannte Kategorie, Formular schließen).
import { afterEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon } from "./hilfen.js";
import { benziner, knopf, ruhe, suche } from "./hilfen-erfassung.js";
import { formularOeffnen, kostenOeffnen, posten, tasten, text } from "./hilfen-kosten.js";

afterEach(aufraeumen);

const INTERN = "Interner Fehler. Details im Protokoll von Home Assistant.";

describe("Anzeige einzelner Posten", () => {
  it("zeigt Tags und lässt eine unbekannte Kategorie leer", async () => {
    const { el } = await kostenOeffnen({
      zeilen: [posten(1, { tags: ["Winter", "Urlaub"], kategorie: "unbekannte_kategorie", unterart: "Sonderfall" })],
    });
    expect(text(el)).toContain("Winter, Urlaub");
    expect(text(el)).toContain("/ Sonderfall");
  });

  it("zeigt Posten ohne Tags und ohne Positionen", async () => {
    const { el } = await kostenOeffnen({ zeilen: [posten(1, { tags: undefined, positionen: undefined })] });
    expect(text(el)).toContain("Posten 1");
  });
});

describe("Fehler ohne Servertext", () => {
  it("Löschen zeigt den internen Fehler und lädt nicht neu", async () => {
    const { el, aufrufe } = await kostenOeffnen({
      zeilen: [posten(1)],
      antworten: { kostenposten_loeschen: { __fehler: { code: "ungueltige_daten" } } },
    });
    tasten(el, "Löschen")[0].click();
    await ruhe(5);
    knopf(el, "Ja, löschen").click();
    await ruhe(8);
    expect(text(el)).toContain(INTERN);
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(1);
  });

  it.each([
    ["mit Text", { text: "Bitte neu laden" }, "Bitte neu laden"],
    ["ohne Text", undefined, INTERN],
  ])("ccp-neuladen %s zeigt eine Meldung und lädt neu", async (_n, detail, erwartet) => {
    const { el, aufrufe } = await kostenOeffnen({ zeilen: [posten(1)] });
    tasten(el, "Ändern")[0].click();
    await ruhe(8);
    suche(el, "ccp-kosten-formular")[0].dispatchEvent(new CustomEvent("ccp-neuladen", { bubbles: true, composed: true, detail }));
    await ruhe(8);
    expect(text(el)).toContain(erwartet);
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(2);
  });
});

describe("Formular für einen neuen Posten", () => {
  it("wird über ccp-geschlossen ausgeblendet", async () => {
    const { el } = await formularOeffnen();
    expect(suche(el, "ccp-kosten-formular")).toHaveLength(1);
    suche(el, "ccp-kosten-formular")[0].dispatchEvent(new CustomEvent("ccp-geschlossen", { bubbles: true, composed: true }));
    await ruhe(6);
    expect(suche(el, "ccp-kosten-formular")).toHaveLength(0);
  });
});

describe("Wiederanzeige der Ansicht", () => {
  async function wiederEinhaengen(el) {
    const ansicht = suche(el, "ccp-kosten")[0];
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
    const { el, aufrufe } = await kostenOeffnen({ antworten: { fahrzeuge: fahrzeuge([benziner(1)]) } });
    await wiederEinhaengen(el);
    expect(aufrufeVon(aufrufe, "fahrzeuge")).toHaveLength(2);
    expect(aufrufeVon(aufrufe, "kostenposten").map((a) => a.fahrzeug_id)).toEqual(["f1"]);
  });

  it("wählt das erste aktive Fahrzeug, wenn das gewählte nicht mehr vorhanden ist", async () => {
    const { el, aufrufe } = await kostenOeffnen({ antworten: { fahrzeuge: fahrzeuge([benziner(2)]) } });
    await wiederEinhaengen(el);
    expect(aufrufeVon(aufrufe, "kostenposten").map((a) => a.fahrzeug_id)).toEqual(["f1", "f2"]);
  });

  it("wählt nichts, wenn das gewählte Fahrzeug fehlt und nur beendete vorhanden sind", async () => {
    const { el, aufrufe } = await kostenOeffnen({
      antworten: { fahrzeuge: fahrzeuge([benziner(2, {}, { ende: "2025-01-01" })]) },
    });
    await wiederEinhaengen(el);
    expect(aufrufeVon(aufrufe, "kostenposten").map((a) => a.fahrzeug_id)).toEqual(["f1"]);
  });
});
