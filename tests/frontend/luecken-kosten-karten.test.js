// AP7a D1/D2: Kostenliste in der schmalen Ansicht, gleiche Datumswerte, ohne Fahrzeuge; Abbrechen im Änderungsformular.
import { afterEach, describe, expect, it } from "vitest";
import { aufraeumen } from "./hilfen.js";
import { ruhe, suche } from "./hilfen-erfassung.js";
import { kostenOeffnen, posten, tasten } from "./hilfen-kosten.js";

afterEach(aufraeumen);

describe("Kostenliste", () => {
  it("schmale Ansicht zeigt weitere Angaben als eigene Absätze und öffnet das Formular in der Karte", async () => {
    const r = await kostenOeffnen({
      narrow: true,
      zeilen: [posten(1, { bemerkung: "Winterreifen", km: 12345 })],
    });
    expect(suche(r.el, "article.eintrag p").some((p) => p.textContent.includes("Winterreifen"))).toBe(true);
    tasten(r.el, "Ändern")[0].click();
    await ruhe(8);
    expect(suche(r.el, "article.eintrag ccp-kosten-formular")).toHaveLength(1);
  });

  it("Einträge mit gleichem Datum bleiben alle sichtbar", async () => {
    const r = await kostenOeffnen({
      zeilen: [posten(1, { datum: "2026-03-01" }), posten(2, { datum: "2026-03-01" })],
    });
    expect(suche(r.el, "tr.eintrag")).toHaveLength(2);
  });

  it("ohne Fahrzeuge erscheint der Hinweis statt der Liste", async () => {
    const r = await kostenOeffnen({ antworten: { fahrzeuge: { eintraege: [] } }, warteAuf: "Kosten" });
    expect(suche(r.el, "tr.eintrag")).toHaveLength(0);
    expect(suche(r.el, "p").length).toBeGreaterThan(0);
  });

  it("Abbrechen im Änderungsformular schließt es ohne zu senden", async () => {
    const r = await kostenOeffnen({ zeilen: [posten(1)] });
    tasten(r.el, "Ändern")[0].click();
    await ruhe(8);
    tasten(r.el, "Abbrechen")[0].click();
    await ruhe(8);
    expect(suche(r.el, "ccp-kosten-formular")).toHaveLength(0);
    expect(suche(r.el, "tr.eintrag")).toHaveLength(1);
  });
});
