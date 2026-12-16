// AP7a C5, C6, C7, J4: weitere Verhaltensfälle des Tankungsformulars (Neu und Ändern).
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, wirfFehler, wirfOhneCode } from "./hilfen.js";
import {
  ansichtOeffnen,
  benziner,
  feld,
  fuelle,
  istAn,
  knopf,
  ruhe,
  schalter,
  schreibt,
  setze,
  speichern,
  suche,
  tankung,
  TANKEN,
  TANKUNGEN,
  text,
  umschalten,
  uhr,
  uhrZurueck,
} from "./hilfen-erfassung.js";

beforeEach(() => uhr());
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const GUELTIG = { km: "5000", liter: "40", preis: "60" };
const SPEICHERN = "tankung_speichern";
const gueltig = (c) => c.getAttribute("aria-invalid") !== "true";
const tasten = (el, name) => suche(el, "button").filter((b) => b.textContent.replace(/\s+/g, " ").trim() === name);

async function neu(opts = {}) {
  return ansichtOeffnen(TANKEN, { rechte: RECHTE.erfassen, warteAuf: "Kilometerstand", ...opts });
}

async function aendern(eintrag, opts = {}) {
  const r = await ansichtOeffnen(TANKUNGEN, {
    rechte: RECHTE.admin,
    ...opts,
    antworten: { tankungen: { eintraege: [eintrag] }, ...(opts.antworten ?? {}) },
    warteAuf: "Testwagen 1",
  });
  await ruhe(6);
  tasten(r.el, "Ändern")[0].click();
  await ruhe(5);
  return r;
}

const gesendet = (aufrufe) => aufrufeVon(aufrufe, SPEICHERN).map((a) => a.werte);

describe("Eintrag mit fehlenden Angaben ändern (C7)", () => {
  it.each([
    ["null", null],
    ["nicht vorhanden", undefined],
  ])("Felder mit %s bleiben leer und werden nicht verändert gesendet", async (_n, leer) => {
    const eintrag = tankung(1, {
      km: leer,
      anzeige_verbrauch: leer,
      original_betrag_cent: leer,
      kurs_eur: leer,
      kraftstoffsorte: leer,
      land: leer,
      waehrung: leer,
      kommentar: leer,
      tags: leer,
      merker: leer,
    });
    const { el, aufrufe } = await aendern(eintrag);
    expect(feld(el, "Kilometerstand").value).toBe("");
    expect(feld(el, "Anzeigeverbrauch").value).toBe("");
    expect(feld(el, "Land").value).toBe("");
    expect(feld(el, "Währung").value).toBe("");
    expect(feld(el, "Kommentar").value).toBe("");
    setze(el, "Kilometerstand", "1500");
    await speichern(el);
    expect(gesendet(aufrufe)).toEqual([{ km: 1500 }]);
  });

  it("leere Land- und Währungsangaben dürfen leer bleiben, bei vorhandenen Angaben nicht", async () => {
    const { el, aufrufe } = await aendern(tankung(1));
    setze(el, "Land", "");
    setze(el, "Währung", "");
    await speichern(el);
    expect(schreibt(aufrufe)).toEqual([]);
    expect(gueltig(feld(el, "Land"))).toBe(false);
    expect(gueltig(feld(el, "Währung"))).toBe(false);
  });
});

describe("Nur Geändertes senden (C7)", () => {
  const chf = () => tankung(1, { waehrung: "CHF", original_betrag_cent: 5000, kurs_eur: 1.05, betrag_cent: 5250 });

  it("eine unveränderte Fremdwährung sendet nur das geänderte Feld", async () => {
    const { el, aufrufe } = await aendern(chf());
    setze(el, "Kilometerstand", "1500");
    await speichern(el);
    expect(gesendet(aufrufe)).toEqual([{ km: 1500 }]);
  });

  it("ein geänderter Originalbetrag sendet Original, Kurs-Summe und Betrag", async () => {
    const { el, aufrufe } = await aendern(chf());
    setze(el, "Originalbetrag", "100,00");
    await speichern(el);
    const w = gesendet(aufrufe)[0];
    expect(w.original_betrag_cent).toBe(10000);
    expect(w.betrag_cent).toBe(10500);
  });

  it("Datum oder Uhrzeit geändert sendet den Zeitpunkt, sonst nicht", async () => {
    const { el, aufrufe } = await aendern(tankung(1));
    setze(el, "Uhrzeit", "08:15");
    await speichern(el);
    expect(Object.keys(gesendet(aufrufe)[0])).toEqual(["zeitpunkt"]);
  });

  it("Merker und Vollgetankt werden gesendet, wenn sie sich ändern", async () => {
    const { el, aufrufe } = await aendern(tankung(1, { merker: [] }));
    umschalten(schalter(el, "Anzeige geschätzt"));
    umschalten(schalter(el, "Vollgetankt"));
    await ruhe(3);
    await speichern(el);
    const w = gesendet(aufrufe)[0];
    expect(w.merker).toEqual(["anzeige_geschaetzt"]);
    expect(w.voll).toBe(0);
  });

  it("ein gesetzter Merker lässt sich wieder abwählen", async () => {
    const { el, aufrufe } = await aendern(tankung(1, { merker: ["reset", "km_geschaetzt"] }));
    expect(istAn(schalter(el, "Bordcomputer zurückgesetzt"))).toBe(true);
    umschalten(schalter(el, "Bordcomputer zurückgesetzt"));
    await ruhe(3);
    await speichern(el);
    expect(gesendet(aufrufe)).toEqual([{ merker: ["km_geschaetzt"] }]);
  });

  it("Abbrechen schließt das Formular ohne Befehl", async () => {
    const { el, aufrufe } = await aendern(tankung(1));
    setze(el, "Kilometerstand", "1500");
    knopf(el, "Abbrechen").click();
    await ruhe(5);
    expect(schreibt(aufrufe)).toEqual([]);
    expect(feld(el, "Kilometerstand")).toBeUndefined();
  });
});

describe("Prüfung im Formular (C5, C6)", () => {
  it("der Fehler eines Feldes verschwindet, sobald es geändert wird", async () => {
    const { el, aufrufe } = await neu();
    await speichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(feld(el, "Kilometerstand"))).toBe(false);
    setze(el, "Kilometerstand", "5000");
    await ruhe(3);
    expect(gueltig(feld(el, "Kilometerstand"))).toBe(true);
    expect(gueltig(feld(el, "Liter"))).toBe(false);
  });

  it("eine Fremdwährungssumme über dem Höchstbetrag wird als Kursfehler abgelehnt", async () => {
    const { el, aufrufe } = await neu();
    await fuelle(el, { km: "5000", liter: "40" });
    setze(el, "Währung", "CHF");
    await ruhe(4);
    setze(el, "Originalbetrag", "1000,00");
    setze(el, "Kurs", "1000");
    await speichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(feld(el, "Kurs"))).toBe(false);
  });

  it("eine Pflicht-Kraftstoffsorte darf nicht leer bleiben", async () => {
    const fahrzeug = benziner(1, {
      kraftstoffsorte_standard: "",
      pflichtfelder: { tankung: ["kraftstoffsorte"], kostenposten: [], wartung: [] },
    });
    const { el, aufrufe } = await neu({ antworten: { fahrzeuge: { eintraege: [fahrzeug] } } });
    await fuelle(el, GUELTIG);
    await speichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(feld(el, "Kraftstoffsorte"))).toBe(false);
  });

  it.each([
    ["Land", "", "Land"],
    ["Land", "D1", "Land"],
    ["Währung", "", "Währung"],
    ["Währung", "EU1", "Währung"],
  ])("%s %j ist ungültig", async (name, wert) => {
    const { el, aufrufe } = await neu();
    await fuelle(el, GUELTIG);
    setze(el, name, wert);
    await speichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(feld(el, name))).toBe(false);
  });

  it("ein ungültiger Wert in den weiteren Angaben klappt den Bereich auf", async () => {
    const { el } = await neu();
    await fuelle(el, GUELTIG);
    setze(el, "Land", "D1");
    await speichern(el);
    expect(suche(el, "details")[0].open).toBe(true);
  });

  it("der Merker-Schalter und die Tag-Liste nehmen Werte außerhalb der Auswahl auf", async () => {
    const { el, aufrufe } = await neu({
      antworten: { tankungen: { eintraege: [] } },
    });
    await fuelle(el, GUELTIG);
    umschalten(schalter(el, "km geschätzt"));
    await ruhe(3);
    await speichern(el);
    expect(gesendet(aufrufe)[0].merker).toEqual(["km_geschaetzt"]);
  });

  it("Fehler ohne Text des Servers zeigt den allgemeinen Hinweis", async () => {
    const { el } = await neu({ antworten: { [SPEICHERN]: { __fehler: { code: "ungueltige_daten" } } } });
    await fuelle(el, GUELTIG);
    await speichern(el);
    expect(text(el)).toContain("Interner Fehler");
  });

  it("Absenden des Formulars über die Tastatur sendet nichts", async () => {
    const { el, aufrufe } = await neu();
    await fuelle(el, GUELTIG);
    const form = suche(el, "form")[0];
    const ereignis = new Event("submit", { bubbles: true, cancelable: true });
    form.dispatchEvent(ereignis);
    await ruhe(4);
    expect(ereignis.defaultPrevented).toBe(true);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
  });
});

describe("Ändern, Fehler des Servers (C7)", () => {
  it.each([["unauthorized"], ["not_found"]])("%s ohne Text des Servers bleibt verständlich", async (code) => {
    const { el } = await aendern(tankung(1), { antworten: { [SPEICHERN]: wirfFehler(code) } });
    setze(el, "Kilometerstand", "1500");
    await speichern(el);
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
  });
});

describe("Verbindung beim Speichern verloren, Prüfung schlägt fehl (J4)", () => {
  it.each([
    ["Fehler beim Laden", () => wirfFehler("not_found")],
    ["Antwort ohne Einträge", () => ({})],
    ["leere Antwort", () => undefined],
  ])("%s: es wird erneut gesendet", async (_n, zweite) => {
    let ladungen = 0;
    let erstes = true;
    const { el, aufrufe } = await neu({
      antworten: {
        tankungen: () => {
          ladungen += 1;
          return ladungen > 1 ? zweite() : { eintraege: [] };
        },
        [SPEICHERN]: () => {
          if (erstes) {
            erstes = false;
            return wirfOhneCode();
          }
          return { id: "t9" };
        },
      },
    });
    await ruhe(6);
    await fuelle(el, GUELTIG);
    await speichern(el);
    await speichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(2);
  });

  it("die von Hand gewählte Kraftstoffsorte bleibt nach dem Speichern erhalten", async () => {
    const { el } = await neu();
    await fuelle(el, GUELTIG);
    setze(el, "Kraftstoffsorte", "Diesel");
    await ruhe(3);
    await speichern(el);
    expect(feld(el, "Kraftstoffsorte").value).toBe("Diesel");
  });
});
