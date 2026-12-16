// AP7a C1: Randfälle der Ansicht "Tanken" (Fahrzeugwechsel, unvollständige Antworten, fremde Speicherereignisse).
import { afterEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE } from "./hilfen.js";
import { ansichtOeffnen, benziner, knopf, ruhe, suche, TANKEN, text } from "./hilfen-erfassung.js";

afterEach(aufraeumen);

async function tanken(antworten = {}, warteAuf = "Kilometerstand") {
  return ansichtOeffnen(TANKEN, { rechte: RECHTE.erfassen, antworten, warteAuf });
}

async function wiederEinhaengen(el) {
  const ansicht = suche(el, "ccp-tanken")[0];
  const eltern = ansicht.parentNode;
  ansicht.remove();
  eltern.appendChild(ansicht);
  await ruhe(10);
}

const gespeichert = (el, detail) =>
  suche(el, "ccp-tankung-formular")[0].dispatchEvent(new CustomEvent("ccp-gespeichert", { bubbles: true, composed: true, detail }));

describe("Tankungen des gewählten Fahrzeugs", () => {
  it("kommt mit einer Antwort ohne Einträge zurecht", async () => {
    const { el } = await tanken({ tankungen: {} });
    await ruhe(6);
    expect(text(el)).toContain("Kilometerstand");
  });

  it.each([
    ["ohne Eintrag", {}],
    ["ohne Ereignisdaten", undefined],
    ["eines anderen Fahrzeugs", { eintrag: { id: "tx", fahrzeug_id: "f9" } }],
    ["des gewählten Fahrzeugs", { eintrag: { id: "tx", fahrzeug_id: "f1", km: 500 } }],
  ])("verarbeitet ein Speicherereignis %s", async (_n, detail) => {
    const { el } = await tanken();
    gespeichert(el, detail);
    await ruhe(6);
    expect(suche(el, "ccp-tankung-formular")).toHaveLength(1);
  });
});

describe("Wiederanzeige der Ansicht", () => {
  function fahrzeuge(zweite) {
    let n = 0;
    return () => {
      n += 1;
      return { eintraege: n === 1 ? [benziner(1)] : zweite };
    };
  }

  it("behält das gewählte Fahrzeug, wenn es weiter vorhanden ist", async () => {
    const { el, aufrufe } = await tanken({ fahrzeuge: fahrzeuge([benziner(1), benziner(2)]) });
    await wiederEinhaengen(el);
    expect(aufrufeVon(aufrufe, "fahrzeuge")).toHaveLength(2);
    expect(knopf(el, "Testwagen 1")).toBeTruthy();
  });

  it("verwirft die Wahl, wenn das Fahrzeug nicht mehr vorhanden ist", async () => {
    const { el } = await tanken({ fahrzeuge: fahrzeuge([benziner(2), benziner(3)]) });
    await wiederEinhaengen(el);
    expect(suche(el, "ccp-tankung-formular")).toHaveLength(0);
    expect(knopf(el, "Testwagen 2")).toBeTruthy();
  });
});
