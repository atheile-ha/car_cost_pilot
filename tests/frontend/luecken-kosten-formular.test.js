// AP7a D2/D3: weitere Verhaltensfälle des Kostenformulars (Fehlerzustände, Positionen, Ändern).
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, wirfFehler, wirfOhneCode } from "./hilfen.js";
import { benziner, feld, istAn, knopf, ruhe, schalter, setze, suche, uhr, uhrZurueck, umschalten, ungueltig } from "./hilfen-erfassung.js";
import {
  artWahl,
  ART_EINNAHME,
  formularOeffnen,
  gesamtFeld,
  kategorieWaehlen,
  kostenFuellen,
  kostenOeffnen,
  kostenSpeichern,
  positionenAnlegen,
  positionEntfernen,
  positionsBetraege,
  positionsBezeichnungen,
  posten,
  tasten,
} from "./hilfen-kosten.js";

beforeEach(() => uhr());
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const SPEICHERN = "kostenposten_speichern";
const profil = (kostenposten) => ({ pflichtfelder: { tankung: [], kostenposten, wartung: ["km"] } });
const gueltig = (c) => c.getAttribute("aria-invalid") !== "true";

describe("Fehlerzustände im Neu-Formular", () => {
  it("ein Kategoriewechsel nimmt den Fehler der Unterart zurück", async () => {
    const { el, aufrufe } = await formularOeffnen({ fahrzeuge: [benziner(1, profil(["unterart"]))] });
    await kostenFuellen(el, { kategorie: "pflege" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(feld(el, "Unterart"))).toBe(false);
    kategorieWaehlen(el, "wartung");
    await ruhe(5);
    expect(gueltig(feld(el, "Unterart"))).toBe(true);
  });

  it("Eingaben in einer Position nehmen deren Fehler zurück, Entfernen räumt alle Positionsfehler ab", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await positionenAnlegen(el, [{ bezeichnung: "", betrag: "" }]);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(positionsBezeichnungen(el)[0])).toBe(false);
    expect(gueltig(positionsBetraege(el)[0])).toBe(false);

    const name = positionsBezeichnungen(el)[0];
    name.value = "Teil A";
    name.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    await ruhe(3);
    expect(gueltig(positionsBezeichnungen(el)[0])).toBe(true);
    expect(gueltig(positionsBetraege(el)[0])).toBe(false);

    const betrag = positionsBetraege(el)[0];
    betrag.value = "5,00";
    betrag.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    await ruhe(3);
    expect(gueltig(positionsBetraege(el)[0])).toBe(true);

    betrag.value = "";
    betrag.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    await kostenSpeichern(el);
    expect(gueltig(positionsBetraege(el)[0])).toBe(false);
    positionEntfernen(el, 0);
    await ruhe(4);
    expect(positionsBetraege(el)).toHaveLength(0);
    expect(ungueltig(el).filter((c) => /pos/.test(c.id))).toHaveLength(0);
  });

  it("Positionen über der Höchstsumme werden als Betragsfehler abgelehnt", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await positionenAnlegen(el, [
      { bezeichnung: "A", betrag: "999999,99" },
      { bezeichnung: "B", betrag: "999999,99" },
    ]);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(gesamtFeld(el))).toBe(false);
  });

  it("der Gesamtbetrag mit Positionen ist nur lesbar: eine Eingabe ändert die Summe nicht", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await positionenAnlegen(el, [{ bezeichnung: "A", betrag: "10,00" }]);
    const gesamt = gesamtFeld(el);
    expect(gesamt.readOnly).toBe(true);
    gesamt.value = "99,00";
    gesamt.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    gesamt.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)[0].werte.betrag_cent).toBe(1000);
  });

  it("Abschicken des Formulars über die Tastatur lädt die Seite nicht neu und sendet nichts", async () => {
    const { el, aufrufe } = await formularOeffnen();
    const form = suche(el, "form")[0];
    const ev = new Event("submit", { bubbles: true, cancelable: true });
    form.dispatchEvent(ev);
    expect(ev.defaultPrevented).toBe(true);
    await ruhe(3);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
  });

  it("nach unklarem Ausgang und fehlgeschlagener Kontrolle wird erneut gesendet", async () => {
    let versuche = 0;
    const { el, aufrufe } = await formularOeffnen({
      antworten: {
        kostenposten_speichern: () => (versuche++ === 0 ? wirfOhneCode() : { id: "neu" }),
      },
    });
    await kostenFuellen(el);
    await kostenSpeichern(el);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
    // Die Kontrolle (Abruf der Liste) scheitert: Speichern wird nochmals gesendet.
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN).length).toBeGreaterThanOrEqual(2);
  });
});

describe("Ändern eines Postens", () => {
  const mitPositionen = posten(1, {
    bezeichnung: "Mit Teilen",
    betrag_cent: 3000,
    positionen: [
      { bezeichnung: "Teil A", betrag_cent: 1000 },
      { bezeichnung: "Teil B", betrag_cent: 2000 },
    ],
    tags: ["Altlast"],
    kategorie: "pflege",
    unterart: "Altart",
  });
  const erstattung = posten(2, {
    bezeichnung: "Erstattung",
    kategorie: "einnahme",
    betrag_cent: -3000,
    positionen: [{ bezeichnung: "Rückzahlung", betrag_cent: -3000 }],
  });

  async function aendern(zeile, extra = {}) {
    const r = await kostenOeffnen({ zeilen: [zeile], warteAuf: zeile.bezeichnung, ...extra });
    tasten(r.el, "Ändern")[0].click();
    await ruhe(6);
    return r;
  }

  it("ohne Änderung schließt das Formular und es wird nichts gesendet (mit Positionen, Tags, Altwerten)", async () => {
    const { el, aufrufe } = await aendern(mitPositionen);
    expect(feld(el, "Unterart").value).toBe("Altart");
    expect(istAn(schalter(el, "Altlast"))).toBe(true);
    expect(positionsBezeichnungen(el)).toHaveLength(2);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(suche(el, "ccp-kosten-formular")).toHaveLength(0);
  });

  it("eine Erstattung mit Positionen zeigt positive Beträge und bleibt ohne Änderung unverändert", async () => {
    const { el, aufrufe } = await aendern(erstattung);
    expect(artWahl(el)).toBe(ART_EINNAHME);
    expect(positionsBetraege(el)[0].value).toBe("30,00");
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
  });

  it("eine geänderte Position sendet die Positionen und den neuen Betrag", async () => {
    const { el, aufrufe } = await aendern(mitPositionen);
    const betrag = positionsBetraege(el)[1];
    betrag.value = "25,00";
    betrag.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    await ruhe(3);
    await kostenSpeichern(el);
    const aufruf = aufrufeVon(aufrufe, SPEICHERN)[0];
    expect(aufruf.eintrag_id).toBe("k1");
    expect(aufruf.werte.betrag_cent).toBe(3500);
    expect(aufruf.werte.positionen).toEqual([
      { bezeichnung: "Teil A", betrag_cent: 1000 },
      { bezeichnung: "Teil B", betrag_cent: 2500 },
    ]);
    expect(Object.keys(aufruf.werte).sort()).toEqual(["betrag_cent", "positionen"]);
  });

  it("ein geänderter Tag sendet die Tags vollständig, sonst nichts", async () => {
    const { el, aufrufe } = await aendern(mitPositionen);
    umschalten(schalter(el, "Altlast"));
    await ruhe(3);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)[0].werte).toEqual({ tags: [] });
  });

  it.each(["unauthorized", "not_found"])("%s beim Ändern: Meldung, Formular zu, Liste neu geladen", async (code) => {
    const { el, aufrufe } = await aendern(mitPositionen, {
      antworten: { kostenposten_speichern: wirfFehler(code, "Servertext-Fehler") },
    });
    const vorher = aufrufeVon(aufrufe, "kostenposten").length;
    setze(el, "Bezeichnung", "Anders");
    await kostenSpeichern(el);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(suche(el, "ccp-kosten-formular")).toHaveLength(0);
    expect(aufrufeVon(aufrufe, "kostenposten").length).toBeGreaterThan(vorher);
  });

  it("anderer Fehler beim Ändern: Meldung, Formular bleibt offen", async () => {
    const { el } = await aendern(mitPositionen, {
      antworten: { kostenposten_speichern: wirfFehler("unknown_error", "Servertext-Fehler") },
    });
    setze(el, "Bezeichnung", "Anders");
    await kostenSpeichern(el);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(suche(el, "ccp-kosten-formular")).toHaveLength(1);
  });
});

void RECHTE;
void knopf;
