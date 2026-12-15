// AP7a D4: Ansicht "Offene Posten".
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE, wirfFehler } from "./hilfen.js";
import {
  alsText,
  ansichtOeffnen,
  benziner,
  feld,
  knopf,
  ruhe,
  schreibt,
  setze,
  suche,
  uhr,
  uhrZurueck,
} from "./hilfen-erfassung.js";
import {
  ART_AUSGABE,
  ART_EINNAHME,
  artSetzen,
  artWahl,
  AUSWAHL_KOSTEN,
  kostenAntwort,
  offen,
  OFFEN,
  posten,
  tasten,
  text,
} from "./hilfen-kosten.js";

beforeEach(() => uhr());
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const BESTAETIGEN = "posten_bestaetigen";

async function oeffnen({ zeilen = [], rechte = RECHTE.beides, fahrzeuge, antworten = {}, warteAuf } = {}) {
  return ansichtOeffnen(OFFEN, {
    rechte,
    antworten: {
      kostenposten: kostenAntwort(zeilen),
      auswahllisten: AUSWAHL_KOSTEN,
      ...(fahrzeuge ? { fahrzeuge: { eintraege: fahrzeuge } } : {}),
      ...antworten,
    },
    warteAuf: warteAuf ?? (zeilen[0]?.bezeichnung ?? "Keine offenen Posten."),
  });
}

async function bestaetigenOeffnen(zeile = offen(1), rechte = RECHTE.beides) {
  const r = await oeffnen({ zeilen: [zeile], rechte });
  knopf(r.el, "Bestätigen").click();
  await ruhe(6);
  return r;
}

async function buchen(r) {
  knopf(r.el, "Buchen").click();
  await ruhe(8);
}

describe("Abruf je Fahrzeug", () => {
  it("fragt jedes Fahrzeug, auch beendete, nacheinander mit status offen ab", async () => {
    const fahrzeuge = [benziner(1), benziner(2, {}, { ende: "2025-01-01" }), benziner(3, { kraftstoffart: "strom", antrieb: "elektro" })];
    const { aufrufe } = await oeffnen({ fahrzeuge, warteAuf: "Keine offenen Posten." });
    const abrufe = aufrufeVon(aufrufe, "kostenposten");
    expect(abrufe.map((a) => a.fahrzeug_id)).toEqual(["f1", "f2", "f3"]);
    for (const a of abrufe) expect(a.status).toBe("offen");
  });

  it("ohne Treffer steht Keine offenen Posten.", async () => {
    const { el } = await oeffnen();
    expect(text(el)).toContain("Keine offenen Posten.");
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

  it("ein Fehler bei einem Fahrzeug erscheint dort, die anderen werden gezeigt", async () => {
    const zeilen = [offen(1, { fahrzeug_id: "f1" }), offen(3, { fahrzeug_id: "f3" })];
    const { el } = await oeffnen({
      zeilen,
      fahrzeuge: [benziner(1), benziner(2), benziner(3)],
      antworten: {
        kostenposten: (n) => {
          if (n.fahrzeug_id === "f2") return wirfFehler("unknown");
          return kostenAntwort(zeilen)(n);
        },
      },
    });
    const t = text(el);
    expect(t).toContain("Offen 1");
    expect(t).toContain("Offen 3");
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(suche(el, '[role="alert"]')[0].textContent).toContain("Testwagen 2");
    expect(t).not.toContain("Keine offenen Posten.");
  });
});

describe("Anzeige", () => {
  it("zeigt Fahrzeug, Bezeichnung, Kategorie, fällig am, Leistungszeitraum und Betrag", async () => {
    const zeile = offen(1, {
      kategorie: "versicherung",
      bezeichnung: "Haftpflicht Beispiel",
      regel_faellig_am: "2026-12-01",
      leistung_von: "2027-01-01",
      leistung_bis: "2027-12-31",
      betrag_cent: 40000,
    });
    const { el } = await oeffnen({ zeilen: [zeile] });
    const t = text(el);
    for (const s of ["Testwagen 1", "Haftpflicht Beispiel", "Versicherung", "01.12.2026", "01.01.2027", "31.12.2027", "400,00"]) {
      expect(t, s).toContain(s);
    }
    expect(t).not.toMatch(/undefined|null|NaN/);
  });

  it("nennt ihn offen und bietet kein Ändern an", async () => {
    const { el } = await oeffnen({ zeilen: [offen(1)] });
    expect(tasten(el, "Ändern")).toHaveLength(0);
    expect(tasten(el, "Bestätigen")).toHaveLength(1);
  });

  it("gebuchte Posten erscheinen hier nicht", async () => {
    const { el } = await oeffnen({ zeilen: [offen(1), posten(2, { bezeichnung: "Gebucht 2" })] });
    expect(text(el)).not.toContain("Gebucht 2");
  });
});

describe("Bestätigen", () => {
  it("öffnet Betrag mit Art, Datum und Bemerkung, vorbelegt aus dem Posten", async () => {
    const { el } = await bestaetigenOeffnen(offen(1, { betrag_cent: 40000, datum: "2026-12-01", bemerkung: "Notiz" }));
    expect(feld(el, "Betrag").value).toMatch(/^400[,.]00$/);
    expect(feld(el, "Datum").value).toBe("2026-12-01");
    expect(feld(el, "Bemerkung").value).toBe("Notiz");
    expect(artWahl(el)).toBe(ART_AUSGABE);
  });

  it("ein negativer Betrag erscheint ohne Vorzeichen als Erstattung/Einnahme", async () => {
    const { el } = await bestaetigenOeffnen(offen(1, { betrag_cent: -12000, kategorie: "einnahme" }));
    expect(feld(el, "Betrag").value).toMatch(/^120[,.]00$/);
    expect(artWahl(el)).toBe(ART_EINNAHME);
  });

  it("unverändert gebucht sendet nur die Eintragsnummer", async () => {
    const r = await bestaetigenOeffnen();
    await buchen(r);
    const a = aufrufeVon(r.aufrufe, BESTAETIGEN);
    expect(a).toHaveLength(1);
    expect(a[0].eintrag_id).toBe("k1");
    for (const schluessel of ["betrag_cent", "datum", "bemerkung"]) expect(a[0]).not.toHaveProperty(schluessel);
  });

  it.each([
    ["Betrag", () => setze, "Betrag", "350,50", { betrag_cent: 35050 }],
    ["Datum", () => setze, "Datum", "2026-12-10", { datum: "2026-12-10" }],
    ["Bemerkung", () => setze, "Bemerkung", "Neu", { bemerkung: "Neu" }],
  ])("nur %s geändert sendet nur dieses Feld", async (_n, _f, name, wert, erwartet) => {
    const r = await bestaetigenOeffnen(offen(1, { betrag_cent: 40000, datum: "2026-12-01" }));
    setze(r.el, name, wert);
    await buchen(r);
    const a = aufrufeVon(r.aufrufe, BESTAETIGEN)[0];
    const { type, eintrag_id: id, ...rest } = a;
    expect(id).toBe("k1");
    expect(rest).toEqual(erwartet);
  });

  it("die Art auf Erstattung/Einnahme sendet den Betrag negativ", async () => {
    const r = await bestaetigenOeffnen(offen(1, { betrag_cent: 40000 }));
    artSetzen(r.el, ART_EINNAHME);
    await ruhe(3);
    await buchen(r);
    const { type, eintrag_id: id, ...rest } = aufrufeVon(r.aufrufe, BESTAETIGEN)[0];
    expect(rest).toEqual({ betrag_cent: -40000 });
  });

  it("Betrag 0 ist erlaubt, ein ungültiger Betrag nicht", async () => {
    const r = await bestaetigenOeffnen();
    setze(r.el, "Betrag", "abc");
    await buchen(r);
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(0);
    setze(r.el, "Betrag", "0");
    await buchen(r);
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)[0].betrag_cent).toBe(0);
  });

  it("es gibt kein Speichern ohne Buchen", async () => {
    const { el } = await bestaetigenOeffnen();
    expect(tasten(el, "Speichern")).toHaveLength(0);
    expect(tasten(el, "Buchen")).toHaveLength(1);
  });

  it("Abbrechen schließt ohne Befehl", async () => {
    const r = await bestaetigenOeffnen();
    knopf(r.el, "Abbrechen").click();
    await ruhe(4);
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(0);
    expect(tasten(r.el, "Buchen")).toHaveLength(0);
  });

  it("doppeltes Tippen auf Buchen sendet einen Befehl", async () => {
    const offene = aufschiebbar();
    const r = await oeffnen({ zeilen: [offen(1)], antworten: { [BESTAETIGEN]: () => offene.versprechen } });
    knopf(r.el, "Bestätigen").click();
    await ruhe(6);
    const taste = knopf(r.el, "Buchen");
    taste.click();
    taste.click();
    await ruhe(4);
    expect(aufrufeVon(r.aufrufe, BESTAETIGEN)).toHaveLength(1);
  });

  it("nach Erfolg wird die Liste neu geladen und der Posten verschwindet", async () => {
    let gebucht = false;
    const r = await oeffnen({
      zeilen: [offen(1)],
      antworten: {
        kostenposten: () => ({ eintraege: gebucht ? [] : [offen(1)] }),
        [BESTAETIGEN]: () => {
          gebucht = true;
          return { id: "k1" };
        },
      },
    });
    knopf(r.el, "Bestätigen").click();
    await ruhe(6);
    await buchen(r);
    expect(text(r.el)).toContain("Keine offenen Posten.");
  });

  it.each(["unauthorized", "not_found", "sicherung_laeuft"])("Fehler %s: Meldung, Eingaben bleiben", async (code) => {
    const r = await oeffnen({ zeilen: [offen(1)], antworten: { [BESTAETIGEN]: wirfFehler(code) } });
    knopf(r.el, "Bestätigen").click();
    await ruhe(6);
    setze(r.el, "Bemerkung", "Bleibt");
    await buchen(r);
    expect(suche(r.el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(feld(r.el, "Bemerkung").value).toBe("Bleibt");
  });

  it("sendet nie status, regel_id oder regel_faellig_am", async () => {
    const r = await bestaetigenOeffnen();
    setze(r.el, "Bemerkung", "x");
    await buchen(r);
    expect(alsText(schreibt(r.aufrufe))).not.toMatch(/"status"|regel_id|regel_faellig_am/);
  });
});

describe("Löschen", () => {
  it("nur mit verwalten, mit dem Hinweis, dass die Regel den Posten nicht erneut anlegt", async () => {
    const r = await oeffnen({ zeilen: [offen(1)], rechte: RECHTE.admin });
    expect(tasten(r.el, "Löschen")).toHaveLength(1);
    knopf(r.el, "Löschen").click();
    await ruhe(4);
    expect(text(r.el)).toContain("Die Regel legt diesen Posten nicht erneut an.");
  });

  it("bestätigt in zwei Schritten und löscht über kostenposten_loeschen", async () => {
    const r = await oeffnen({ zeilen: [offen(1)], rechte: RECHTE.admin });
    knopf(r.el, "Löschen").click();
    await ruhe(4);
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(0);
    knopf(r.el, "Ja, löschen").click();
    await ruhe(6);
    const a = aufrufeVon(r.aufrufe, "kostenposten_loeschen");
    expect(a).toHaveLength(1);
    expect(a[0].eintrag_id).toBe("k1");
  });

  it("Abbrechen löscht nichts", async () => {
    const r = await oeffnen({ zeilen: [offen(1)], rechte: RECHTE.admin });
    knopf(r.el, "Löschen").click();
    await ruhe(4);
    knopf(r.el, "Abbrechen").click();
    await ruhe(4);
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(0);
  });

  it.each([
    ["erfassen und finanzdetails", RECHTE.beides],
  ])("ohne verwalten (%s) gibt es kein Löschen", async (_n, rechte) => {
    const { el } = await oeffnen({ zeilen: [offen(1)], rechte });
    expect(tasten(el, "Löschen")).toHaveLength(0);
  });
});

describe("Rechte und Maskierung", () => {
  it.each([
    ["nur erfassen", RECHTE.erfassen],
    ["nur finanzdetails", RECHTE.finanz],
    ["nur verwalten", RECHTE.verwalten],
    ["ohne", RECHTE.ohne],
  ])("%s: keine Abrufe von Posten, nichts Schreibendes", async (_n, rechte) => {
    const { aufrufe } = await oeffnen({ zeilen: [offen(1)], rechte, warteAuf: "Kein Zugriff" }).catch(() => ({ aufrufe: [] }));
    expect(aufrufeVon(aufrufe, "kostenposten")).toHaveLength(0);
    expect(schreibt(aufrufe)).toEqual([]);
  });

  it("zeigt Bezeichnung und Bemerkung mit Markup nur als Text", async () => {
    const BOESE = '<img src=x onerror="window.__o=1">';
    const r = await oeffnen({ zeilen: [offen(1, { bezeichnung: BOESE, bemerkung: BOESE })] });
    knopf(r.el, "Bestätigen").click();
    await ruhe(6);
    expect(suche(r.el, "img")).toHaveLength(0);
    expect(window.__o).toBeUndefined();
    expect(text(r.el)).toContain(BOESE);
  });
});
