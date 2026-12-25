// AP7b Teil C3 bis C5 (Pflichtprüfungen 9 und 10): Dialoge, Listen, Kostenposten und Maskierung.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, ruhe, suche, text, wirfFehler, energieEintrag, oeffneEintrag } from "./hilfen.js";
import {
  benziner,
  feld,
  knopf,
  schalter,
  setze,
  tankung,
  uhr,
  uhrZurueck,
  umschalten,
} from "./hilfen-erfassung.js";
import { kategorieWaehlen, kostenAntwort, offen, posten } from "./hilfen-kosten.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const BOESE = '<img src=x onerror="window.__x=1">';
const dialoge = (el) => suche(el, "ccp-dialog");
const hatTaste = (el, name) => suche(el, "button").some((b) => b.textContent.replace(/\s+/g, " ").trim() === name);

async function kosten({ zeilen = [], rechte = RECHTE.beides, antworten = {}, narrow = false, route = "kosten" } = {}) {
  return rahmen({
    route: adr(route),
    rechte,
    narrow,
    fahrzeuge: [benziner(1)],
    antworten: { kostenposten: kostenAntwort(zeilen), ...antworten },
    warteAuf: "Testwagen 1",
  });
}
async function energie({ zeilen = [], rechte = RECHTE.beides, antworten = {}, narrow = false } = {}) {
  return rahmen({
    route: adr("tankungen"),
    rechte,
    narrow,
    fahrzeuge: [benziner(1)],
    antworten: { tankungsliste: { eintraege: zeilen }, tankungen: { eintraege: zeilen }, ...antworten },
    warteAuf: "Testwagen 1",
  });
}
async function klick(el, name) {
  knopf(el, name).click();
  await ruhe(6);
}

describe("Kostenposten: Dialoge (C3, C5)", () => {
  it("Neuer Kostenposten öffnet einen Dialog mit den immer sichtbaren Feldern und dem aufklappbaren Bereich", async () => {
    const { el } = await kosten();
    await klick(el, "Neuer Kostenposten");
    expect(dialoge(el)).toHaveLength(1);
    for (const n of ["Datum", "Kilometerstand", "Kategorie", "Bezeichnung", "Betrag"]) {
      expect(feld(el, n), n).toBeTruthy();
    }
    const d = suche(el, "details").find((x) => x.textContent.includes("Positionen, Zeitraum, Werkstatt, Kommentar"));
    expect(d).toBeTruthy();
    expect(d.open).toBe(false);
  });

  it("nach dem Speichern schließt der Dialog, die Liste wird neu geladen und Gespeichert erscheint", async () => {
    const { el, aufrufe } = await kosten();
    await klick(el, "Neuer Kostenposten");
    kategorieWaehlen(el, "pflege");
    await ruhe(3);
    setze(el, "Bezeichnung", "Wäsche");
    setze(el, "Betrag", "12,50");
    await ruhe(3);
    const vorher = aufrufeVon(aufrufe, "kostenposten").length;
    await klick(el, "Speichern");
    expect(aufrufeVon(aufrufe, "kostenposten_speichern")).toHaveLength(1);
    expect(dialoge(el)).toHaveLength(0);
    expect(aufrufeVon(aufrufe, "kostenposten").length).toBeGreaterThan(vorher);
    expect(text(el)).toContain("Gespeichert");
  });

  it("nach einem Fehler bleibt der Dialog offen und behält die Eingaben", async () => {
    const { el } = await kosten({ antworten: { kostenposten_speichern: wirfFehler("ungueltige_daten") } });
    await klick(el, "Neuer Kostenposten");
    kategorieWaehlen(el, "pflege");
    await ruhe(3);
    setze(el, "Bezeichnung", "Wäsche");
    setze(el, "Betrag", "12,50");
    await ruhe(3);
    await klick(el, "Speichern");
    expect(dialoge(el)).toHaveLength(1);
    expect(feld(el, "Bezeichnung").value).toBe("Wäsche");
    expect(feld(el, "Betrag").value).toBe("12,50");
  });

  it("das x schließt auch mit Änderung ohne Nachfrage, Abbrechen mit Änderung fragt Änderungen verwerfen?", async () => {
    const { el } = await kosten();
    await klick(el, "Neuer Kostenposten");
    dialoge(el)[0].dispatchEvent(new CustomEvent("ccp-schliessen", { bubbles: true, composed: true }));
    await ruhe(4);
    expect(text(el)).not.toContain("Änderungen verwerfen?");
    expect(dialoge(el)).toHaveLength(0);

    await klick(el, "Neuer Kostenposten");
    setze(el, "Bezeichnung", "Wäsche");
    await ruhe(3);
    dialoge(el)[0].dispatchEvent(new CustomEvent("ccp-schliessen", { bubbles: true, composed: true }));
    await ruhe(4);
    expect(text(el)).not.toContain("Änderungen verwerfen?");
    expect(dialoge(el)).toHaveLength(0);

    await klick(el, "Neuer Kostenposten");
    setze(el, "Bezeichnung", "Wäsche");
    await ruhe(3);
    await klick(el, "Abbrechen");
    expect(text(el)).toContain("Änderungen verwerfen?");
    await klick(el, "Weiter bearbeiten");
    expect(dialoge(el)).toHaveLength(1);
    expect(feld(el, "Bezeichnung").value).toBe("Wäsche");
    await klick(el, "Abbrechen");
    await klick(el, "Verwerfen");
    expect(dialoge(el)).toHaveLength(0);
  });

  it("mit Positionen ist die Summe gestrichelt dargestellt und nicht editierbar", async () => {
    const { el } = await kosten();
    await klick(el, "Neuer Kostenposten");
    const d = suche(el, "details").find((x) => x.textContent.includes("Positionen"));
    d.open = true;
    await ruhe(3);
    await klick(el, "Position hinzufügen");
    await ruhe(3);
    const summe = feld(el, "Summe der Positionen");
    expect(summe).toBeTruthy();
    expect(summe.readOnly || summe.disabled).toBe(true);
  });

  it("Prüfen und buchen öffnet den Dialog für einen offenen Posten", async () => {
    const { el } = await kosten({ zeilen: [offen(1)], route: "offen" });
    await klick(el, "Prüfen und buchen");
    expect(dialoge(el)).toHaveLength(1);
    expect(text(el)).toContain("Prüfen und buchen");
  });
});

describe("Kostenposten: Liste und Einzelansicht (C4)", () => {
  const zeile = posten(1, {
    bezeichnung: "Inspektion",
    kategorie: "wartung",
    material: "Öl 5W30",
    bemerkung: "Zeile eins\nZeile zwei",
    durchgefuehrt_von: "Werkstatt Müller",
    positionen: [
      { bezeichnung: "Arbeit", betrag_cent: 12000 },
      { bezeichnung: "Teile", betrag_cent: 8000 },
    ],
    betrag_cent: 20000,
    erstellt_von: "u1",
  });

  it("ein Klick auf die Zeile öffnet den Dialog Kostenposten mit allen Werten und der Bezeichnung als Titel", async () => {
    const { el } = await kosten({ zeilen: [zeile] });
    await klick(el, "Inspektion");
    const d = dialoge(el)[0];
    expect(d).toBeTruthy();
    expect(d.titel ?? d.getAttribute("titel")).toContain("Inspektion");
    const t = text(el);
    for (const w of ["Öl 5W30", "Zeile eins", "Zeile zwei", "Werkstatt Müller", "Arbeit", "Teile", "200,00"]) {
      expect(t, w).toContain(w);
    }
  });

  it.each([
    ["admin", RECHTE.admin, true, true],
    ["nur Finanzdetails", RECHTE.finanz, false, false],
  ])("Bearbeiten und Löschen bei %s: %s/%s", async (_n, rechte, bearbeiten, loeschen) => {
    const { el } = await kosten({ zeilen: [zeile], rechte });
    await klick(el, "Inspektion");
    expect(hatTaste(el, "Bearbeiten")).toBe(bearbeiten);
    expect(hatTaste(el, "Löschen")).toBe(loeschen);
  });

  it("Löschen fragt an Ort und Stelle In den Papierkorb?", async () => {
    const { el, aufrufe } = await kosten({ zeilen: [zeile], rechte: RECHTE.admin });
    await klick(el, "Inspektion");
    await klick(el, "Löschen");
    expect(text(el)).toContain("In den Papierkorb?");
    expect(aufrufeVon(aufrufe, "kostenposten_loeschen")).toHaveLength(0);
  });

  it("Kategorien erscheinen mit dem Namen aus den Auswahllisten", async () => {
    const { el } = await kosten({
      zeilen: [posten(2, { kategorie: "wartung", bezeichnung: "Reifen" })],
      antworten: {
        auswahllisten: {
          tags: [],
          unterarten: {},
          kraftstoffsorten: { benzin: [], diesel: [], lpg: [], cng: [] },
          kategorien: [{ schluessel: "wartung", name: "Werkstattkosten", aktiv: true }],
        },
      },
    });
    expect(text(el)).toContain("Werkstattkosten");
  });
});

describe("Tankungen: Liste und Dialoge (C3, C4)", () => {
  const zeile = tankung(1, { km: 5000, voll: 0, fuellstand_prozent: 60, kommentar: "Notiz A\nNotiz B" });

  it("Neue Tankung öffnet einen Dialog mit dem Formular", async () => {
    const { el } = await energie();
    await klick(el, "Neue Tankung");
    expect(dialoge(el)).toHaveLength(1);
    expect(feld(el, "Kilometerstand")).toBeTruthy();
    expect(schalter(el, "Vollgetankt")).toBeTruthy();
    expect(hatTaste(el, "Speichern")).toBe(true);
  });

  it("das Formular im Dialog zeigt die Hinweise: Kilometer seit der letzten Tankung und Berechnet aus", async () => {
    const { el } = await energie({ antworten: { tankungen: { eintraege: [tankung(1, { km: 1000 })] } } });
    await klick(el, "Neue Tankung");
    expect(dialoge(el)).toHaveLength(1);
    setze(el, "Kilometerstand", "1234");
    setze(el, "Menge", "42,10");
    setze(el, "Preis je Liter", "1,459");
    await ruhe(4);
    expect(text(el)).toContain("234 km seit der letzten Tankung");
    expect(text(el)).toContain("Berechnet aus");
  });

  it("Details öffnet den Dialog Tankung mit allen Werten", async () => {
    const { el } = await energie({ zeilen: [zeile] });
    await oeffneEintrag(el);
    const d = dialoge(el)[0];
    expect(d.titel ?? d.getAttribute("titel")).toContain("Tankung");
    const t = text(el);
    for (const w of ["5.000", "Notiz A", "Notiz B", "Teilbetankung"]) expect(t, w).toContain(w);
  });

  it("Bearbeiten öffnet den Dialog Bearbeiten, Verwerfen erst nach einer Änderung", async () => {
    const { el } = await energie({ zeilen: [zeile], rechte: RECHTE.admin });
    await oeffneEintrag(el);
    await klick(el, "Bearbeiten");
    expect(dialoge(el).some((d) => (d.titel ?? d.getAttribute("titel")) === "Bearbeiten")).toBe(true);
    umschalten(schalter(el, "Vollgetankt"));
    await ruhe(3);
    await klick(el, "Abbrechen");
    expect(text(el)).toContain("Änderungen verwerfen?");
  });

  it("Löschen einer Tankung fragt zuerst In den Papierkorb?", async () => {
    const { el, aufrufe } = await energie({ zeilen: [zeile], rechte: RECHTE.admin });
    await oeffneEintrag(el);
    await klick(el, "Löschen");
    expect(text(el)).toContain("In den Papierkorb?");
    expect(aufrufeVon(aufrufe, "tankung_loeschen")).toHaveLength(0);
  });
});

describe("Ladungen in „Energie“ (A2, C2, C3, C6)", () => {
  const laden = {
    id: "l1", fahrzeug_id: "f1", start: "2026-11-05T10:00:00+01:00", km: 2000, wh_gemessen: 20000, betrag_cent: 877,
    soc_vor: null, soc_nach: 100, erstellt_von: "u1", tags: [],
  };
  const hybrid = () => benziner(1, { antrieb: "phev", akku_netto_wh: 12000 });
  const elektro = () => benziner(1, { antrieb: "elektro", kraftstoffart: "strom" });
  async function liste({ fahrzeug = hybrid(), tankungen = [], narrow = false } = {}) {
    return rahmen({
      route: adr("tankungen"),
      rechte: RECHTE.admin,
      narrow,
      fahrzeuge: [fahrzeug],
      antworten: {
        tankungsliste: { eintraege: tankungen },
        tankungen: { eintraege: tankungen },
        ladungen: { eintraege: [laden] },
      },
      warteAuf: "8,77",
    });
  }

  it("test_p7_Plug-in-Hybrid: eine Liste, Filter Alle, Tankungen, Ladungen", async () => {
    const { el } = await liste({ tankungen: [tankung(1, { km: 5000, betrag_cent: 6543 })] });
    const zeigt = () => ["65,43", "8,77"].map((w) => text(el).includes(w));
    expect(zeigt()).toEqual([true, true]);
    await klick(el, "Ladungen");
    expect(zeigt()).toEqual([false, true]);
    await klick(el, "Tankungen");
    expect(zeigt()).toEqual([true, false]);
    await klick(el, "Alle");
    expect(zeigt()).toEqual([true, true]);
  });

  it("test_p7_Elektrofahrzeug nennt die Menge in kWh", async () => {
    const { el } = await liste({ fahrzeug: elektro() });
    expect(text(el)).toContain("kWh");
  });

  it("test_p4_eine Ladung wird erst nach der Nachfrage gelöscht", async () => {
    const { el, aufrufe } = await liste({ fahrzeug: elektro() });
    await oeffneEintrag(el);
    await klick(el, "Löschen");
    expect(aufrufeVon(aufrufe, "ladung_loeschen")).toHaveLength(0);
    await klick(el, "Ja, löschen");
    expect(aufrufeVon(aufrufe, "ladung_loeschen").map((a) => a.eintrag_id)).toEqual(["l1"]);
    expect(aufrufeVon(aufrufe, "tankung_loeschen")).toHaveLength(0);
  });

  it("test_p6_das x der kleinen Nachfrage nimmt nur die Frage zurück", async () => {
    const { el, aufrufe } = await liste({ fahrzeug: elektro() });
    await oeffneEintrag(el);
    await klick(el, "Löschen");
    expect(dialoge(el)).toHaveLength(2);
    const frage = dialoge(el).find((d) => text(d).includes("In den Papierkorb?"));
    frage.dispatchEvent(new CustomEvent("ccp-schliessen", { bubbles: true, composed: true }));
    await ruhe(6);
    expect(dialoge(el)).toHaveLength(1);
    expect(aufrufeVon(aufrufe, "ladung_loeschen")).toHaveLength(0);
  });

  it.each(["Enter", " "])("test_p9_Handy: der Eintrag öffnet sich mit der Taste „%s“", async (key) => {
    const { el } = await liste({ fahrzeug: elektro(), narrow: true });
    const eintrag = suche(el, "[role=button][tabindex]").find((b) => b.textContent.includes("8,77"));
    eintrag.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, composed: true, cancelable: true }));
    await ruhe(6);
    expect(dialoge(el)).toHaveLength(1);
  });
});

describe("Fußzeile der Formulardialoge (B4, C3)", () => {
  const fuss = (el) => suche(el, '[slot="fuss"]').filter((f) => dialoge(el).some((d) => d.contains(f)));
  const tasten = (f) => f.flatMap((x) => suche(x, "button"));
  const namen = (bs) => bs.map((b) => b.textContent.replace(/\s+/g, " ").trim());

  const faelle = [
    ["Neuer Kostenposten", () => kosten(), "Kostenposten"],
    ["Neue Tankung", () => energie(), "Tankung"],
  ];

  it.each(faelle)("%s: die Fußzeile hat Abbrechen und genau eine Hauptschaltfläche Speichern", async (knopfName, start) => {
    const { el } = await start();
    await klick(el, knopfName);
    const f = fuss(el);
    expect(f.length).toBeGreaterThan(0);
    const bs = tasten(f);
    expect(namen(bs)).toContain("Abbrechen");
    const haupt = bs.filter((b) => b.classList.contains("haupt"));
    expect(haupt).toHaveLength(1);
    expect(namen(haupt)).toEqual(["Speichern"]);
  });

  it.each(faelle)("%s: Abbrechen ohne Änderung schließt den Dialog sofort", async (knopfName, start) => {
    const { el } = await start();
    await klick(el, knopfName);
    const abbrechen = tasten(fuss(el)).find((b) => b.textContent.trim() === "Abbrechen");
    abbrechen.click();
    await ruhe(5);
    expect(text(el)).not.toContain("Änderungen verwerfen?");
    expect(dialoge(el)).toHaveLength(0);
  });

  it.each(faelle)("%s: nach einer Änderung fragt ein kleiner Dialog über dem offenen Dialog", async (knopfName, start) => {
    const { el } = await start();
    await klick(el, knopfName);
    setze(el, knopfName === "Neue Tankung" ? "Kilometerstand" : "Bezeichnung", knopfName === "Neue Tankung" ? "1234" : "Wäsche");
    await ruhe(3);
    const abbrechen = () => tasten(fuss(el)).find((b) => b.textContent.trim() === "Abbrechen");
    abbrechen().click();
    await ruhe(5);
    expect(dialoge(el)).toHaveLength(2);
    const frage = dialoge(el).find((d) => text(d).includes("Änderungen verwerfen?") && !suche(d, "input").length);
    expect(frage, "Rückfrage als eigener Dialog").toBeTruthy();
    expect(namen(suche(frage, "button"))).toEqual(expect.arrayContaining(["Verwerfen", "Weiter bearbeiten"]));
    await klick(el, "Weiter bearbeiten");
    expect(dialoge(el)).toHaveLength(1);
    abbrechen().click();
    await ruhe(5);
    await klick(el, "Verwerfen");
    expect(dialoge(el)).toHaveLength(0);
  });

  it("beim Bearbeiten hat die Fußzeile Abbrechen und Speichern, Speichern ist die einzige Hauptschaltfläche", async () => {
    const { el } = await energie({ zeilen: [tankung(1, { km: 5000 })], rechte: RECHTE.admin });
    await oeffneEintrag(el);
    await klick(el, "Bearbeiten");
    const bs = tasten(fuss(el).filter((f) => dialoge(el).at(-1).contains(f)));
    expect(namen(bs)).toEqual(expect.arrayContaining(["Abbrechen", "Speichern"]));
    expect(bs.filter((b) => b.classList.contains("haupt"))).toHaveLength(1);
  });
});

describe("Maskierung (Pflichtprüfung 10)", () => {
  it("Schadcode in Kostenposten erscheint nur als Text, auch in title-Attributen", async () => {
    const { el } = await kosten({
      zeilen: [posten(3, { bezeichnung: BOESE, bemerkung: BOESE, material: BOESE, tags: [BOESE], durchgefuehrt_von: BOESE })],
    });
    expect(suche(el, "img")).toHaveLength(0);
    expect(text(el)).toContain("<img src=x");
    await klick(el, BOESE);
    expect(suche(el, "img")).toHaveLength(0);
    expect(window.__x).toBeUndefined();
  });

  it("Schadcode in Tankungen und Listenwerten erscheint nur als Text", async () => {
    const { el } = await energie({
      zeilen: [tankung(1, { kommentar: BOESE, tags: [BOESE], kraftstoffsorte: BOESE })],
    });
    await oeffneEintrag(el);
    expect(suche(el, "img")).toHaveLength(0);
    expect(text(el)).toContain("<img src=x");
    expect(window.__x).toBeUndefined();
  });

  it("Schadcode in Kategorienamen erscheint nur als Text", async () => {
    const { el } = await kosten({
      zeilen: [posten(4, { kategorie: "wartung" })],
      antworten: {
        auswahllisten: {
          tags: [BOESE],
          unterarten: { wartung: [BOESE] },
          kraftstoffsorten: { benzin: [BOESE], diesel: [], lpg: [], cng: [] },
          kategorien: [{ schluessel: "wartung", name: BOESE, aktiv: true }],
        },
      },
    });
    expect(suche(el, "img")).toHaveLength(0);
    expect(window.__x).toBeUndefined();
  });
});
