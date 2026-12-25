// AP7b C5 (mit AP7a D4): Ansicht "Offene Posten", Einzelansicht, "Prüfen und buchen" und Löschen.
// Ersetzt offene-posten.test.js, luecken-offen.test.js und luecken-offen-rand.test.js.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE, ruhe, suche, text, wirfFehler } from "./hilfen.js";
import { alsText, benziner, feld, knopf, schreibt, setze, ungueltig, uhr, uhrZurueck } from "./hilfen-erfassung.js";
import { ART_AUSGABE, ART_EINNAHME, artSetzen, artWahl, AUSWAHL_KOSTEN, kostenAntwort, offen, posten } from "./hilfen-kosten.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const BESTAETIGEN = "posten_bestaetigen";
const INTERN = "Interner Fehler. Details im Protokoll von Home Assistant.";
const BOESE = '<img src=x onerror="window.__o=1">';
const tasten = (el, name) => suche(el, "button").filter((b) => b.textContent.replace(/\s+/g, " ").trim() === name);

async function oeffnen({ zeilen = [], rechte = RECHTE.beides, fahrzeuge = [benziner(1)], antworten = {}, warteAuf } = {}) {
  const r = await rahmen({
    route: adr("offen"),
    rechte,
    fahrzeuge,
    antworten: { kostenposten: kostenAntwort(zeilen), auswahllisten: AUSWAHL_KOSTEN, ...antworten },
    warteAuf: warteAuf ?? zeilen[0]?.bezeichnung ?? "Keine offenen Posten.",
  });
  await ruhe(8);
  return r;
}
async function klick(ziel) {
  ziel.click();
  await ruhe(8);
}
/** Öffnet die Einzelansicht des ersten Eintrags. */
async function details(r) {
  await klick(tasten(r.el, "Details")[0]);
}
/** Öffnet "Prüfen und buchen" für den ersten Eintrag. */
async function pruefen(zeile = offen(1), rechte = RECHTE.beides, antworten = {}) {
  const r = await oeffnen({ zeilen: [zeile], rechte, antworten });
  await details(r);
  await klick(tasten(r.el, "Prüfen und buchen").at(-1));
  return r;
}
async function buchen(r) {
  await klick(knopf(r.el, "Buchen"));
}

describe("Abruf je Fahrzeug", () => {
  it("fragt jedes Fahrzeug, auch beendete, mit status offen ab", async () => {
    const fahrzeuge = [benziner(1), benziner(2, {}, { ende: "2025-01-01" }), benziner(3, { kraftstoffart: "strom", antrieb: "elektro" })];
    const posten = (n) => ({ eintraege: [offen(1, { id: n.fahrzeug_id, fahrzeug_id: n.fahrzeug_id, bezeichnung: `Rate ${n.fahrzeug_id}` })] });
    const { el, aufrufe } = await oeffnen({ fahrzeuge, antworten: { kostenposten: posten }, warteAuf: "Rate f1" });
    for (const id of ["f1", "f2", "f3"]) expect(text(el)).toContain(`Rate ${id}`);
    const abrufe = aufrufeVon(aufrufe, "kostenposten");
    expect([...new Set(abrufe.map((a) => a.fahrzeug_id))]).toEqual(["f1", "f2", "f3"]);
    for (const a of abrufe) expect(a.status).toBe("offen");
  });

  it("ohne Treffer und bei leerer Antwort steht Keine offenen Posten.", async () => {
    const { el } = await oeffnen();
    expect(text(el)).toContain("Keine offenen Posten.");
    const leer = await oeffnen({ antworten: { kostenposten: () => ({}) } });
    expect(text(leer.el)).toContain("Keine offenen Posten.");
  });

  it("sortiert nach Fälligkeit, der älteste zuerst, über Fahrzeuge hinweg", async () => {
    const zeilen = [
      offen(1, { fahrzeug_id: "f1", regel_faellig_am: "2026-12-20" }),
      offen(2, { fahrzeug_id: "f2", regel_faellig_am: "2026-11-05" }),
      offen(3, { fahrzeug_id: "f1", regel_faellig_am: "2026-12-01" }),
    ];
    const { el } = await oeffnen({ zeilen, fahrzeuge: [benziner(1), benziner(2)] });
    const t = text(el);
    expect(t.indexOf("Offen 2")).toBeLessThan(t.indexOf("Offen 3"));
    expect(t.indexOf("Offen 3")).toBeLessThan(t.indexOf("Offen 1"));
  });

  it("ohne Fälligkeit zählt das Datum, gleiche Termine und fehlende Angaben behalten ihre Reihenfolge", async () => {
    const zeilen = [
      offen(1, { regel_faellig_am: null, datum: "2026-12-10" }),
      offen(2, { regel_faellig_am: "2026-12-05" }),
      offen(3, { regel_faellig_am: "2026-12-10" }),
      offen(4, { regel_faellig_am: null, datum: "2026-11-20" }),
    ];
    const { el } = await oeffnen({ zeilen });
    const t = text(el);
    const reihe = ["Offen 4", "Offen 2", "Offen 1", "Offen 3"].map((n) => t.indexOf(n));
    expect(reihe.every((i) => i >= 0)).toBe(true);
    expect(reihe).toEqual([...reihe].sort((a, b) => a - b));
  });

  it("Posten ohne Fälligkeit und ohne Datum werden mitsortiert und angezeigt", async () => {
    const zeilen = [offen(1, { regel_faellig_am: null, datum: null }), offen(2, { regel_faellig_am: "2026-12-05" })];
    const { el } = await oeffnen({ zeilen });
    expect(text(el)).toContain("Offen 1");
    expect(text(el)).toContain("Offen 2");
  });

  it("ein Fehler bei einem Fahrzeug erscheint dort, die anderen werden gezeigt", async () => {
    const zeilen = [offen(1, { fahrzeug_id: "f1" }), offen(3, { fahrzeug_id: "f3" })];
    const { el } = await oeffnen({
      zeilen,
      fahrzeuge: [benziner(1), benziner(2), benziner(3)],
      antworten: { kostenposten: (n) => (n.fahrzeug_id === "f2" ? wirfFehler("unknown")() : kostenAntwort(zeilen)(n)) },
    });
    const t = text(el);
    expect(t).toContain("Offen 1");
    expect(t).toContain("Offen 3");
    expect(suche(el, '[role="alert"]')[0].textContent).toContain("Testwagen 2");
    expect(t).not.toContain("Keine offenen Posten.");
  });

  it("unauthorized beim Abruf lädt die Rechte neu", async () => {
    const { aufrufe } = await oeffnen({ antworten: { kostenposten: wirfFehler("unauthorized") } });
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "rechte").length).toBeGreaterThanOrEqual(2);
  });
});

describe("Liste und Einzelansicht", () => {
  it("zeigt Fahrzeug, Bezeichnung, Kategorie, fällig am, Leistungszeitraum und Betrag", async () => {
    const zeile = offen(1, {
      kategorie: "versicherung",
      bezeichnung: "Haftpflicht Beispiel",
      regel_faellig_am: "2026-12-01",
      leistung_von: "2027-01-01",
      leistung_bis: "2027-12-31",
      betrag_cent: 40000,
    });
    const r = await oeffnen({ zeilen: [zeile] });
    await details(r);
    const t = text(r.el);
    for (const s of ["Testwagen 1", "Haftpflicht Beispiel", "Versicherung", "01.12.2026", "01.01.2027", "31.12.2027", "400,00"]) {
      expect(t, s).toContain(s);
    }
    expect(t).not.toMatch(/undefined|null|NaN/);
  });

  it("nennt Kategorie und Unterart", async () => {
    const r = await oeffnen({ zeilen: [offen(1, { kategorie: "pflege", unterart: "Wäsche" })] });
    expect(text(r.el)).toContain("Pflege / Wäsche");
  });

  it("eine unbekannte Kategorie bleibt leer, ohne Fehler", async () => {
    const r = await oeffnen({ zeilen: [offen(1, { kategorie: "gibtsnicht", unterart: null })] });
    expect(text(r.el)).toContain("Offen 1");
    expect(text(r.el)).not.toMatch(/undefined|null|NaN/);
  });

  it("bietet kein Ändern an, gebuchte Posten erscheinen nicht", async () => {
    const r = await oeffnen({ zeilen: [offen(1), posten(2, { bezeichnung: "Gebucht 2" })] });
    expect(tasten(r.el, "Ändern")).toHaveLength(0);
    expect(tasten(r.el, "Bearbeiten")).toHaveLength(0);
    expect(text(r.el)).not.toContain("Gebucht 2");
    await details(r);
    expect(tasten(r.el, "Bearbeiten")).toHaveLength(0);
    expect(tasten(r.el, "Prüfen und buchen").length).toBeGreaterThan(0);
  });
});

describe("Prüfen und buchen", () => {
  it("öffnet Betrag mit Art, Datum und Kommentar, vorbelegt aus dem Posten", async () => {
    const { el } = await pruefen(offen(1, { betrag_cent: 40000, datum: "2026-12-01", bemerkung: "Notiz" }));
    expect(feld(el, "Betrag").value).toMatch(/^400[,.]00$/);
    expect(feld(el, "Datum").value).toBe("2026-12-01");
    expect(feld(el, "Kommentar").value).toBe("Notiz");
    expect(artWahl(el)).toBe(ART_AUSGABE);
  });

  it("ein negativer Betrag erscheint ohne Vorzeichen als Einnahme", async () => {
    const { el } = await pruefen(offen(1, { betrag_cent: -12000, kategorie: "einnahme" }));
    expect(feld(el, "Betrag").value).toMatch(/^120[,.]00$/);
    expect(artWahl(el)).toBe(ART_EINNAHME);
  });

  it("unverändert gebucht sendet nur die Eintragsnummer", async () => {
    const r = await pruefen();
    await buchen(r);
    const a = aufrufeVon(r.aufrufe, BESTAETIGEN);
    expect(a).toHaveLength(1);
    expect(a[0].eintrag_id).toBe("k1");
    for (const schluessel of ["betrag_cent", "datum", "bemerkung"]) expect(a[0]).not.toHaveProperty(schluessel);
  });

  it.each([
    ["Betrag", "350,50", { betrag_cent: 35050 }],
    ["Datum", "2026-12-10", { datum: "2026-12-10" }],
    ["Kommentar", "Neu", { bemerkung: "Neu" }],
  ])("nur %s geändert sendet nur dieses Feld", async (name, wert, erwartet) => {
    const r = await pruefen(offen(1, { betrag_cent: 40000, datum: "2026-12-01" }));
    setze(r.el, name, wert);
    await buchen(r);
    const { type, eintrag_id: id, ...rest } = aufrufeVon(r.aufrufe, BESTAETIGEN)[0];
    expect(id).toBe("k1");
    expect(rest).toEqual(erwartet);
  });

  it("die Art Einnahme sendet den Betrag negativ", async () => {
    const r = await pruefen(offen(1, { betrag_cent: 40000 }));
    artSetzen(r.el, ART_EINNAHME);
    await ruhe(3);
    await buchen(r);
    const { type, eintrag_id: id, ...rest } = aufrufeVon(r.aufrufe, BESTAETIGEN)[0];
    expect(rest).toEqual({ betrag_cent: -40000 });
  });

  it("Betrag 0 ist erlaubt, ein ungültiger Betrag nicht", async () => {
    const r = await pruefen();
    setze(r.el, "Betrag", "abc");
    await buchen(r);
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(0);
    setze(r.el, "Betrag", "0");
    await buchen(r);
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)[0].betrag_cent).toBe(0);
  });

  it.each([
    ["Betrag", ""],
    ["Datum", ""],
    ["Datum", "01.12.2026"],
  ])("%s mit Wert '%s': Fehler am Feld, nichts gesendet", async (name, wert) => {
    const r = await pruefen();
    setze(r.el, name, wert);
    await buchen(r);
    expect(ungueltig(r.el)).toHaveLength(1);
    expect(feld(r.el, name).getAttribute("aria-invalid")).toBe("true");
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(0);
  });

  it("ein Posten ohne Datum verlangt ein Datum", async () => {
    const r = await pruefen(offen(1, { datum: null }));
    await buchen(r);
    expect(feld(r.el, "Datum").getAttribute("aria-invalid")).toBe("true");
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(0);
  });

  it("ein Posten ohne Fälligkeit, Datum und Bezeichnung lässt sich öffnen und verlangt ein Datum", async () => {
    const r = await oeffnen({ zeilen: [offen(1, { regel_faellig_am: null, datum: null, bezeichnung: null })], warteAuf: "Testwagen 1" });
    await details(r);
    await klick(tasten(r.el, "Prüfen und buchen").at(-1));
    await buchen(r);
    expect(feld(r.el, "Datum").getAttribute("aria-invalid")).toBe("true");
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(0);
    expect(text(r.el)).not.toMatch(/undefined|null|NaN/);
  });

  it("ein geleerter Kommentar wird als null gesendet", async () => {
    const r = await pruefen(offen(1, { bemerkung: "alt" }));
    setze(r.el, "Kommentar", "");
    await buchen(r);
    const { type, eintrag_id: id, ...rest } = aufrufeVon(r.aufrufe, BESTAETIGEN)[0];
    expect(rest).toEqual({ bemerkung: null });
  });

  it("das Formular lässt sich nicht abschicken, die Seite lädt nicht neu", async () => {
    const r = await pruefen();
    const ereignis = new Event("submit", { bubbles: true, cancelable: true });
    suche(r.el, "form")[0].dispatchEvent(ereignis);
    expect(ereignis.defaultPrevented).toBe(true);
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(0);
  });

  it("es gibt Buchen, aber kein Speichern", async () => {
    const { el } = await pruefen();
    expect(tasten(el, "Speichern")).toHaveLength(0);
    expect(tasten(el, "Buchen")).toHaveLength(1);
  });

  it("Abbrechen schließt ohne Befehl", async () => {
    const r = await pruefen();
    await klick(knopf(r.el, "Abbrechen"));
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(0);
    expect(tasten(r.el, "Buchen")).toHaveLength(0);
  });

  it("doppeltes Tippen auf Buchen sendet einen Befehl", async () => {
    const offene = aufschiebbar();
    const r = await pruefen(offen(1), RECHTE.beides, { [BESTAETIGEN]: () => offene.versprechen });
    const taste = knopf(r.el, "Buchen");
    taste.click();
    taste.click();
    await ruhe(4);
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(1);
    offene.aufloesen({ id: "k1" });
    await ruhe(4);
  });

  it("nach Erfolg schließt der Dialog, die Liste lädt neu und der Posten verschwindet", async () => {
    let gebucht = false;
    const r = await pruefen(offen(1), RECHTE.beides, {
      kostenposten: () => ({ eintraege: gebucht ? [] : [offen(1)] }),
      [BESTAETIGEN]: () => {
        gebucht = true;
        return { id: "k1" };
      },
    });
    await buchen(r);
    expect(tasten(r.el, "Buchen")).toHaveLength(0);
    expect(text(r.el)).toContain("Keine offenen Posten.");
    expect(text(r.el)).toContain("Gespeichert");
  });

  it.each(["unauthorized", "not_found", "sicherung_laeuft"])("Fehler %s: Meldung, Dialog und Eingaben bleiben", async (code) => {
    const r = await pruefen(offen(1), RECHTE.beides, { [BESTAETIGEN]: wirfFehler(code) });
    setze(r.el, "Kommentar", "Bleibt");
    await buchen(r);
    expect(suche(r.el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(feld(r.el, "Kommentar").value).toBe("Bleibt");
    expect(tasten(r.el, "Buchen")).toHaveLength(1);
  });

  it("ein Fehler ohne Servertext zeigt den allgemeinen Text, der Dialog bleibt offen", async () => {
    const r = await pruefen(offen(1), RECHTE.beides, { [BESTAETIGEN]: wirfFehler("intern") });
    await buchen(r);
    expect(text(r.el)).toContain(INTERN);
    expect(tasten(r.el, "Buchen")).toHaveLength(1);
  });

  it("sendet nie status, regel_id oder regel_faellig_am", async () => {
    const r = await pruefen();
    setze(r.el, "Kommentar", "x");
    await buchen(r);
    expect(alsText(schreibt(r.aufrufe))).not.toMatch(/"status"|regel_id|regel_faellig_am/);
  });
});

describe("Löschen", () => {
  async function loeschen(antworten = {}) {
    const r = await oeffnen({ zeilen: [offen(1)], rechte: RECHTE.admin, antworten });
    await details(r);
    await klick(tasten(r.el, "Löschen").at(-1));
    return r;
  }

  it("nur mit verwalten, mit dem Hinweis, dass die Regel den Posten nicht erneut anlegt", async () => {
    const r = await loeschen();
    expect(text(r.el)).toContain("Die Regel legt diesen Posten nicht erneut an.");
  });

  it("bestätigt in zwei Schritten und löscht über kostenposten_loeschen", async () => {
    const r = await loeschen();
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(0);
    await klick(knopf(r.el, "Ja, löschen"));
    const a = aufrufeVon(r.aufrufe, "kostenposten_loeschen");
    expect(a).toHaveLength(1);
    expect(a[0].eintrag_id).toBe("k1");
  });

  it("Abbrechen löscht nichts", async () => {
    const r = await loeschen();
    await klick(knopf(r.el, "Abbrechen"));
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(0);
  });

  it("Fehler beim Löschen: Meldung, Bestätigung geschlossen, Löschen weiter möglich", async () => {
    const r = await loeschen({ kostenposten_loeschen: wirfFehler("not_found", "Servertext-Fehler") });
    await klick(knopf(r.el, "Ja, löschen"));
    expect(knopf(r.el, "Ja, löschen")).toBeUndefined();
    expect(suche(r.el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(tasten(r.el, "Löschen").length).toBeGreaterThan(0);
  });

  it("zweites Tippen während des Löschens sendet nicht erneut", async () => {
    const offene = aufschiebbar();
    const r = await loeschen({ kostenposten_loeschen: () => offene.versprechen });
    const taste = knopf(r.el, "Ja, löschen");
    taste.click();
    taste.click();
    await ruhe(4);
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(1);
    offene.aufloesen({});
    await ruhe(4);
  });

  it("ohne verwalten (erfassen und finanzdetails) gibt es kein Löschen", async () => {
    const r = await oeffnen({ zeilen: [offen(1)], rechte: RECHTE.beides });
    await details(r);
    expect(tasten(r.el, "Löschen")).toHaveLength(0);
  });
});

describe("Rechte und Maskierung", () => {
  it.each([
    ["nur erfassen", RECHTE.erfassen],
    ["nur finanzdetails", RECHTE.finanz],
    ["nur verwalten", RECHTE.verwalten],
    ["ohne", RECHTE.ohne],
  ])("%s: keine Abrufe von Posten, nichts Schreibendes", async (_n, rechte) => {
    const { aufrufe } = await oeffnen({ zeilen: [offen(1)], rechte, warteAuf: "Testwagen 1" }).catch(() => ({ aufrufe: [] }));
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(0);
    expect(schreibt(aufrufe)).toEqual([]);
  });

  it("zeigt Bezeichnung und Kommentar mit Markup nur als Text", async () => {
    const r = await oeffnen({ zeilen: [offen(1, { bezeichnung: BOESE, bemerkung: BOESE })] });
    await details(r);
    await klick(tasten(r.el, "Prüfen und buchen").at(-1));
    expect(suche(r.el, "img")).toHaveLength(0);
    expect(window.__o).toBeUndefined();
    expect(text(r.el)).toContain(BOESE);
  });
});
