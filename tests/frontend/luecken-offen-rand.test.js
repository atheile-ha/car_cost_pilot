// AP7a D4: Randfälle der Ansicht "Offene Posten" (fehlende Angaben, Fehler ohne Text, fehlende Rechte).
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE } from "./hilfen.js";
import { ansichtOeffnen, feld, knopf, ruhe, setze, suche, uhr, uhrZurueck, ungueltig } from "./hilfen-erfassung.js";
import { AUSWAHL_KOSTEN, kostenAntwort, offen, OFFEN, text } from "./hilfen-kosten.js";

beforeEach(() => uhr());
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

async function oeffnen({ zeilen = [], rechte = RECHTE.beides, antworten = {}, warteAuf } = {}) {
  return ansichtOeffnen(OFFEN, {
    rechte,
    antworten: { kostenposten: kostenAntwort(zeilen), auswahllisten: AUSWAHL_KOSTEN, ...antworten },
    warteAuf: warteAuf ?? (zeilen[0]?.bezeichnung ?? "Keine offenen Posten."),
  });
}

describe("Abruf", () => {
  it("eine Antwort ohne Einträge ergibt keine offenen Posten", async () => {
    const { el } = await oeffnen({ antworten: { kostenposten: {} } });
    expect(text(el)).toContain("Keine offenen Posten.");
  });

  it("ohne Recht zum Erfassen und für Finanzdetails werden keine Posten abgerufen", async () => {
    const { el, aufrufe } = await ansichtOeffnen(OFFEN, {
      rechte: RECHTE.erfassen,
      antworten: { kostenposten: kostenAntwort([offen(1)]), auswahllisten: AUSWAHL_KOSTEN },
    });
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "kostenposten")).toEqual([]);
    expect(text(el)).not.toContain("Offen 1");
  });

  it("Posten ohne Fälligkeit und ohne Datum werden mit sortiert", async () => {
    const zeilen = [
      offen(1, { regel_faellig_am: null, datum: null }),
      offen(2, { regel_faellig_am: null, datum: null }),
      offen(3, { regel_faellig_am: "2026-12-05" }),
    ];
    const { el } = await oeffnen({ zeilen });
    const t = text(el);
    expect(t.indexOf("Offen 1")).toBeLessThan(t.indexOf("Offen 3"));
    expect(t.indexOf("Offen 2")).toBeGreaterThan(t.indexOf("Offen 1"));
  });
});

describe("Anzeige", () => {
  it("lässt eine unbekannte Kategorie leer", async () => {
    const { el } = await oeffnen({ zeilen: [offen(1, { kategorie: "unbekannte_kategorie" })] });
    expect(text(el)).toContain("Offen 1");
  });
});

describe("Bestätigen", () => {
  async function formular(zeile) {
    const r = await oeffnen({ zeilen: [zeile] });
    knopf(r.el, "Bestätigen").click();
    await ruhe(6);
    return r;
  }

  it("ein Posten ohne Datum erzwingt die Eingabe eines Datums", async () => {
    const r = await formular(offen(1, { regel_faellig_am: null, datum: null }));
    knopf(r.el, "Buchen").click();
    await ruhe(8);
    expect(feld(r.el, "Datum").getAttribute("aria-invalid")).toBe("true");
    expect(aufrufeVon(r.aufrufe, "posten_bestaetigen")).toHaveLength(0);
  });

  it("ein Datum in falschem Format wird abgelehnt, nichts gesendet", async () => {
    const r = await formular(offen(1, { regel_faellig_am: null, datum: "01.12.2026" }));
    knopf(r.el, "Buchen").click();
    await ruhe(8);
    expect(ungueltig(r.el)).toHaveLength(1);
    expect(aufrufeVon(r.aufrufe, "posten_bestaetigen")).toHaveLength(0);
  });

  it("ein Fehler ohne Servertext zeigt den internen Fehler und lässt das Formular offen", async () => {
    const r = await oeffnen({
      zeilen: [offen(1)],
      antworten: { posten_bestaetigen: { __fehler: { code: "ungueltige_daten" } } },
    });
    knopf(r.el, "Bestätigen").click();
    await ruhe(6);
    setze(r.el, "Bemerkung", "neu");
    knopf(r.el, "Buchen").click();
    await ruhe(8);
    expect(text(r.el)).toContain("Interner Fehler. Details im Protokoll von Home Assistant.");
    expect(suche(r.el, "form")).toHaveLength(1);
  });
});
