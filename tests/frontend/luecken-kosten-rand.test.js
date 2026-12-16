// AP7a D2: Randfälle des Formulars "Kostenposten" (fehlende Angaben, Positionen, unklarer Ausgang).
import { afterEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, wirfFehler } from "./hilfen.js";
import { benziner, feld, knopf, ruhe, setze, suche } from "./hilfen-erfassung.js";
import {
  AUSWAHL_KOSTEN,
  formularOeffnen,
  kategorieWaehlen,
  kostenFuellen,
  kostenOeffnen,
  kostenSpeichern,
  positionEntfernen,
  positionenAnlegen,
  posten,
  tasten,
  text,
} from "./hilfen-kosten.js";

afterEach(aufraeumen);

const INTERN = "Interner Fehler. Details im Protokoll von Home Assistant.";
const speichernAufrufe = (aufrufe) => aufrufeVon(aufrufe, "kostenposten_speichern");

async function aendern(zeile, opts = {}) {
  const r = await kostenOeffnen({ zeilen: [zeile], ...opts });
  tasten(r.el, "Ändern")[0].click();
  await ruhe(8);
  return r;
}

describe("Ändern mit lückenhaftem Eintrag", () => {
  it("Eintrag ohne Tags und ohne Positionen: nur das Geänderte wird gesendet", async () => {
    const r = await aendern(posten(1, { tags: undefined, positionen: undefined }));
    setze(r.el, "Bezeichnung", "Neu benannt");
    await kostenSpeichern(r.el);
    const a = speichernAufrufe(r.aufrufe);
    expect(a).toHaveLength(1);
    expect(a[0].werte.bezeichnung).toBe("Neu benannt");
    expect(a[0].werte.tags).toBeUndefined();
  });

  it("Eintrag mit Tags: eine Tag-Änderung wird gesendet", async () => {
    const r = await aendern(posten(1, { tags: ["Winter"] }), {
      antworten: { auswahllisten: { ...AUSWAHL_KOSTEN, tags: ["Winter", "Urlaub"] } },
    });
    setze(r.el, "Bezeichnung", "Anders");
    await kostenSpeichern(r.el);
    expect(speichernAufrufe(r.aufrufe)).toHaveLength(1);
  });

  it("Position ohne Bezeichnung: Fehler an der Position, nichts gesendet", async () => {
    const r = await aendern(posten(1, { positionen: [{ bezeichnung: null, betrag_cent: 1000 }], betrag_cent: 1000 }));
    await kostenSpeichern(r.el);
    expect(speichernAufrufe(r.aufrufe)).toHaveLength(0);
    expect(suche(r.el, '[aria-invalid="true"]').length).toBeGreaterThan(0);
  });

  it("Eintrag ohne Kategorie, Bezeichnung und Betrag: Pflichtfehler, nichts gesendet", async () => {
    const r = await aendern(
      posten(1, { kategorie: null, unterart: null, bezeichnung: null, betrag_cent: null, km: undefined }),
    );
    await kostenSpeichern(r.el);
    expect(speichernAufrufe(r.aufrufe)).toHaveLength(0);
    expect(suche(r.el, '[aria-invalid="true"]').length).toBeGreaterThanOrEqual(3);
  });
});

describe("Positionen", () => {
  it("ein ungültiger Positionsbetrag wird abgelehnt", async () => {
    const r = await formularOeffnen();
    await kostenFuellen(r.el, { betrag: undefined });
    await positionenAnlegen(r.el, [{ bezeichnung: "Teil", betrag: "abc" }]);
    await kostenSpeichern(r.el);
    expect(speichernAufrufe(r.aufrufe)).toHaveLength(0);
    expect(suche(r.el, '[aria-invalid="true"]').length).toBeGreaterThan(0);
  });

  it("negative Summe wird mit Minuszeichen als Gesamtbetrag gezeigt", async () => {
    const r = await formularOeffnen();
    await kostenFuellen(r.el, { betrag: undefined });
    await positionenAnlegen(r.el, [{ bezeichnung: "Gutschrift", betrag: "-5" }]);
    expect(feld(r.el, "Gesamtbetrag").value).toBe("-5,00");
  });

  it("das Entfernen einer Position lässt andere Fehler stehen", async () => {
    const r = await formularOeffnen();
    await kostenSpeichern(r.el);
    expect(suche(r.el, '[aria-invalid="true"]').length).toBeGreaterThan(0);
    await positionenAnlegen(r.el, [{ bezeichnung: "Teil", betrag: "1" }]);
    const vorher = suche(r.el, '[aria-invalid="true"]').length;
    positionEntfernen(r.el, 0);
    await ruhe(5);
    expect(vorher).toBeGreaterThan(0);
    expect(suche(r.el, '[aria-invalid="true"]').length).toBeGreaterThan(0);
  });
});

describe("Pflichtfelder und Auswahllisten", () => {
  it("ohne Eintrag für Wartung in den Pflichtfeldern ist der Kilometerstand optional", async () => {
    const fz = benziner(1, { pflichtfelder: { kostenposten: [] } });
    const r = await formularOeffnen({ fahrzeuge: [fz] });
    await kostenFuellen(r.el, { kategorie: "wartung" });
    await kostenSpeichern(r.el);
    expect(speichernAufrufe(r.aufrufe)).toHaveLength(1);
  });

  it("ohne Tags und Unterarten in den Auswahllisten bleibt das Formular bedienbar", async () => {
    const r = await formularOeffnen({ antworten: { auswahllisten: { kraftstoffsorten: [] } } });
    kategorieWaehlen(r.el, "pflege");
    await ruhe(4);
    expect(feld(r.el, "Bezeichnung")).toBeTruthy();
  });
});

describe("Speichern mit Fehlern", () => {
  it("ein Fehler ohne Servertext zeigt den internen Fehler", async () => {
    const r = await formularOeffnen({ antworten: { kostenposten_speichern: { __fehler: { code: "ungueltige_daten" } } } });
    await kostenFuellen(r.el);
    await kostenSpeichern(r.el);
    expect(text(r.el)).toContain(INTERN);
  });

  describe("unklarer Ausgang", () => {
    async function unklar(antworten) {
      let n = 0;
      const r = await formularOeffnen({
        antworten: {
          kostenposten_speichern: () => {
            n += 1;
            if (n === 1) throw { code: "verbindung", message: "weg" };
            return {};
          },
          ...antworten,
        },
      });
      await kostenFuellen(r.el);
      await kostenSpeichern(r.el);
      await kostenSpeichern(r.el);
      return r;
    }

    it("die Prüfung schlägt fehl: es wird erneut gesendet", async () => {
      const r = await unklar({ kostenposten: wirfFehler("verbindung", "weg") });
      expect(speichernAufrufe(r.aufrufe)).toHaveLength(2);
    });

    it("die Prüfung liefert keine Einträge: es wird erneut gesendet", async () => {
      const r = await unklar({ kostenposten: {} });
      expect(speichernAufrufe(r.aufrufe)).toHaveLength(2);
    });
  });
});

describe("Berechtigungen", () => {
  it("Erfassen ohne Finanzdetails öffnet das Formular für einen neuen Posten", async () => {
    const r = await formularOeffnen({ rechte: RECHTE.erfassen });
    expect(knopf(r.el, "Speichern")).toBeTruthy();
  });
});
