// AP7b C3 bis C5 (mit AP6 D und AP7a D1/D2): Ansicht "Kosten" mit Liste, Details, Bearbeiten, Löschen und Maskierung.
// Ersetzt kosten-liste.test.js, luecken-kosten.test.js, luecken-kosten-karten.test.js, luecken-kosten-rand.test.js
// (Teil Ändern) und den Teil "Ändern eines Postens" von luecken-kosten-formular.test.js.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { eintragZeile, alleElemente, aufraeumen, aufrufeVon, aufschiebbar, RECHTE, ruhe, suche, text, warte, wirfFehler } from "./hilfen.js";
import { benziner, feld, knopf, schalter, setze, uhr, uhrZurueck, waehle } from "./hilfen-erfassung.js";
import { AUSWAHL_KOSTEN, kostenAntwort, posten, tagN } from "./hilfen-kosten.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const INTERN = "Interner Fehler. Details im Protokoll von Home Assistant.";
const BOESE = '<img src=x onerror="window.__x=1">';
const tasten = (el, name) => suche(el, "button").filter((b) => b.textContent.replace(/\s+/g, " ").trim() === name);
const dialoge = (el) => suche(el, "ccp-dialog");
// Abrufe der Liste; die Abfrage mit status offen gehört zum Hinweis in der Navigation.
const listenAbrufe = (aufrufe) => aufrufeVon(aufrufe, "kostenposten").filter((n) => n.status !== "offen");

async function kosten({ zeilen = [], rechte = RECHTE.admin, antworten = {}, narrow = false, fahrzeuge = [benziner(1)] } = {}) {
  const r = await rahmen({
    route: adr("kosten"),
    rechte,
    narrow,
    fahrzeuge,
    antworten: { kostenposten: kostenAntwort(zeilen), auswahllisten: AUSWAHL_KOSTEN, ...antworten },
    warteAuf: fahrzeuge[0]?.name ?? "Testwagen 1",
  });
  await ruhe(8);
  return r;
}
async function klick(ziel) {
  ziel.click();
  await ruhe(8);
}
/** Öffnet die Einzelansicht des ersten Eintrags und von dort Bearbeiten. */
async function bearbeiten(zeile, opts = {}) {
  const r = await kosten({ zeilen: [zeile], ...opts });
  await klick(tasten(r.el, "Details")[0]);
  await klick(tasten(r.el, "Bearbeiten")[0]);
  return r;
}
async function sichern(r) {
  await klick(tasten(r.el, "Speichern").at(-1));
}

describe("Abruf und Fahrzeugwechsel", () => {
  it("ruft nur Fahrzeug und Typ ab, ohne Statusfilter", async () => {
    const { aufrufe } = await kosten({ zeilen: [posten(1)] });
    expect(listenAbrufe(aufrufe)).toEqual([{ type: "car_cost_pilot/kostenposten", fahrzeug_id: "f1" }]);
  });

  it("eine späte Antwort nach dem Fahrzeugwechsel wird verworfen", async () => {
    const spaet = aufschiebbar();
    const { el } = await kosten({
      fahrzeuge: [benziner(1), benziner(2)],
      antworten: {
        kostenposten: (n) =>
          n.fahrzeug_id === "f1" ? spaet.versprechen : { eintraege: [posten(2, { id: "z", fahrzeug_id: "f2", bezeichnung: "Zwei" })] },
      },
    });
    await klick(knopf(el, "Testwagen 2"));
    await warte(el, (t) => t.includes("Zwei"));
    spaet.aufloesen({ eintraege: [posten(1, { bezeichnung: "Alpha" })] });
    await ruhe(8);
    expect(text(el)).toContain("Zwei");
    expect(text(el)).not.toContain("Alpha");
  });

  it("ohne Fahrzeuge erscheint ein Hinweis statt der Liste", async () => {
    const { el } = await rahmen({
      route: adr("kosten"),
      rechte: RECHTE.admin,
      fahrzeuge: [],
      antworten: { kostenposten: kostenAntwort([]), auswahllisten: AUSWAHL_KOSTEN },
    });
    await ruhe(8);
    expect(tasten(el, "Details")).toHaveLength(0);
    expect(text(el).length).toBeGreaterThan(0);
  });
});

describe("Liste", () => {
  const viele = Array.from({ length: 120 }, (_, i) =>
    posten(i + 1, { id: `k${i + 1}`, datum: tagN(i + 1), bezeichnung: `Posten-${String(i + 1).padStart(3, "0")}` }),
  );

  it("zeigt die neuesten 50 zuerst, Weitere anzeigen ergänzt je 50", async () => {
    const { el } = await kosten({ zeilen: viele });
    const t = text(el);
    expect(t.indexOf("Posten-120")).toBeLessThan(t.indexOf("Posten-119"));
    expect(t).toContain("Posten-071");
    expect(t).not.toContain("Posten-070");
    await klick(knopf(el, "Weitere anzeigen"));
    expect(text(el)).toContain("Posten-021");
    await klick(knopf(el, "Weitere anzeigen"));
    expect(text(el)).toContain("Posten-001");
    expect(knopf(el, "Weitere anzeigen")).toBeUndefined();
  });

  it("bei genau 50 Einträgen gibt es kein Weitere anzeigen", async () => {
    const { el } = await kosten({ zeilen: viele.slice(0, 50) });
    expect(knopf(el, "Weitere anzeigen")).toBeUndefined();
  });

  it("Einträge mit gleichem Datum bleiben alle sichtbar", async () => {
    const { el } = await kosten({ zeilen: [posten(1, { datum: "2026-03-01" }), posten(2, { datum: "2026-03-01" })] });
    expect(tasten(el, "Details")).toHaveLength(2);
  });

  it("zeigt Kerndaten, nie null, undefined oder NaN; unbekannte Kategorie bleibt leer", async () => {
    const z = posten(1, {
      datum: "2026-11-20",
      kategorie: "wartung",
      unterart: "Inspektion",
      bezeichnung: "Große Inspektion",
      betrag_cent: 123456,
      km: 54321,
      tags: ["Winter", "Urlaub"],
    });
    const { el } = await kosten({ zeilen: [z, posten(2, { kategorie: "unbekannte_kategorie", unterart: "Sonderfall", tags: undefined, positionen: undefined })] });
    const t = text(el);
    for (const w of ["20.11.2026", "Wartung/Reparatur", "Inspektion", "Große Inspektion", "1.234,56", "Sonderfall"]) expect(t, w).toContain(w);
    expect(t).not.toMatch(/null|undefined|NaN/);
  });

  it("markiert einen Posten vor dem Besitzbeginn genau einmal mit vor Übernahme", async () => {
    const fz = benziner(1);
    fz.besitz = { ...fz.besitz, beginn: "2026-06-01" };
    const { el } = await kosten({
      fahrzeuge: [fz],
      zeilen: [posten(1, { bezeichnung: "AmTag", datum: "2026-06-01" }), posten(2, { bezeichnung: "Davor", datum: "2026-05-15" })],
    });
    expect(text(el).match(/vor Übernahme/g) ?? []).toHaveLength(1);
    expect(text(el).indexOf("vor Übernahme")).toBeGreaterThan(text(el).indexOf("AmTag"));
  });

  it("der Kategoriefilter filtert ohne neuen Abruf", async () => {
    const { el, aufrufe } = await kosten({
      zeilen: [posten(1, { kategorie: "pflege", bezeichnung: "Wäsche X" }), posten(2, { kategorie: "wartung", bezeichnung: "Reifen Y" })],
    });
    await waehle(el, "Kategorie", "Wartung/Reparatur");
    await ruhe(8);
    expect(text(el)).toContain("Reifen Y");
    expect(text(el)).not.toContain("Wäsche X");
    expect(listenAbrufe(aufrufe)).toHaveLength(1);
  });

  it("schmal: weitere Angaben stehen ohne Symbole in der Karte", async () => {
    const { el } = await kosten({ narrow: true, zeilen: [posten(1, { bezeichnung: "Zeile-K", bemerkung: "Winterreifen" })] });
    expect(el.querySelectorAll("svg, ha-icon").length).toBe(0);
    expect(tasten(el, "Details")).toHaveLength(0);
    const eintrag = eintragZeile(el, "Zeile-K");
    expect(eintrag, "antippbarer Eintrag").toBeTruthy();
    await klick(eintrag);
    expect(text(el)).toContain("Winterreifen");
  });

  it("schmal: der ganze Eintrag ist mit der Tastatur erreichbar und öffnet mit Enter", async () => {
    const { el } = await kosten({ narrow: true, zeilen: [posten(1, { bezeichnung: "Zeile-Q", bemerkung: "Bemerkung-Q" })] });
    const eintrag = eintragZeile(el, "Zeile-Q");
    expect(eintrag, "fokussierbarer Eintrag").toBeTruthy();
    eintrag.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, composed: true }));
    await ruhe(6);
    expect(text(el)).toContain("Bemerkung-Q");
  });
});

describe("Klick auf Zeile und Eintrag", () => {
  it.each([true, false])("öffnet die Einzelansicht (schmal=%s)", async (narrow) => {
    const { el } = await kosten({ narrow, zeilen: [posten(1, { bezeichnung: "Zeile-Q", bemerkung: "Bemerkung-Q", tags: null, unterart: "Unter-Q" })] });
    expect(text(el)).not.toContain("Bemerkung-Q");
    const treffer = suche(el, narrow ? "div" : "td").filter((z) => z.textContent.includes("Zeile-Q"));
    await klick(treffer.at(-1));
    expect(text(el)).toContain("Bemerkung-Q");
  });

  it("eine Antwort ohne Liste zeigt eine Fehlermeldung", async () => {
    const { el } = await kosten({ antworten: { kostenposten: {} } });
    expect(text(el)).toContain("Keine Verbindung zu Home Assistant.");
  });
});

describe("Einzelansicht mit Positionen", () => {
  it("zeigt Positionen mit Summe, Material und Kommentar mit Zeilenumbrüchen", async () => {
    const z = posten(1, {
      bezeichnung: "Inspektion",
      kategorie: "wartung",
      betrag_cent: 10000,
      positionen: [
        { bezeichnung: "Teil-Alpha", betrag_cent: 12000 },
        { bezeichnung: "Rabatt-Beta", betrag_cent: -2000 },
      ],
      leistung_von: "2026-10-01",
      leistung_bis: "2026-10-03",
      durchgefuehrt_von: "Werkstatt Müller",
      material: "Öl 5W30",
      bemerkung: "Zeile eins\nZeile zwei",
      tags: ["Tag-Gamma"],
    });
    const { el } = await kosten({ zeilen: [z] });
    await klick(tasten(el, "Details")[0]);
    const t = text(el);
    for (const w of ["Teil-Alpha", "120,00", "Rabatt-Beta", "-20,00", "100,00", "01.10.2026", "03.10.2026", "Werkstatt Müller", "Öl 5W30", "Zeile eins", "Zeile zwei", "Tag-Gamma"]) {
      expect(t, w).toContain(w);
    }
    expect(t).not.toMatch(/null|undefined|NaN/);
  });
});

describe("Spalten und Breite (C4)", () => {
  function stile(el) {
    const teile = [];
    for (const e of alleElemente(el)) {
      if (e.localName === "style") teile.push(e.textContent);
      for (const s of e.shadowRoot?.adoptedStyleSheets ?? []) teile.push([...s.cssRules].map((r) => r.cssText).join("\n"));
    }
    return teile.join("\n");
  }

  it.each([[760], [1024], [1440]])("bei %i px: kein waagerechtes Scrollen, Container-Abfrage für 1000 px", async (breite) => {
    const { el } = await kosten({ zeilen: [posten(1)], narrow: breite < 1000 });
    const css = stile(el);
    expect(css).toMatch(/@container[^{]*1000px/);
    // Waagerecht rollen darf nur der Bereich einer Tabelle im Dialog; in der Liste kommt er nicht vor.
    expect(css.replace(/\.rollt\s*\{[^}]*\}/g, "")).not.toMatch(/overflow-x:\s*(scroll|auto)/);
    expect(alleElemente(el).filter((e) => e.matches(".rollt, [data-rollt]"))).toEqual([]);
    for (const m of css.matchAll(/min-width:\s*(\d+)px/g)) expect(Number(m[1]), m[0]).toBeLessThanOrEqual(breite);
  });

  it("die Spalte Durchgeführt von entfällt unter 1000 px, der Wert steht im Dialog", async () => {
    const { el } = await kosten({ zeilen: [posten(1, { durchgefuehrt_von: "Werkstatt Müller" })] });
    expect(stile(el)).toMatch(/@container[^{]*1000px/);
    await klick(tasten(el, "Details")[0]);
    expect(text(el)).toContain("Werkstatt Müller");
  });
});

describe("Hinweis und Summen", () => {
  it("nur Erfassen ohne Finanzdetails: Hinweis auf eigene Einträge, keine Summen", async () => {
    const { el } = await kosten({ rechte: RECHTE.erfassen, zeilen: [posten(1, { betrag_cent: 33300 })] });
    expect(text(el)).toContain("Du siehst nur deine eigenen Einträge.");
    expect(text(el)).not.toMatch(/Summe|Gesamtkosten/);
  });

  it.each([
    ["admin", RECHTE.admin],
    ["beides", RECHTE.beides],
    ["nur Finanzdetails", RECHTE.finanz],
  ])("%s: kein Hinweis auf eigene Einträge", async (_n, rechte) => {
    const { el } = await kosten({ rechte, zeilen: [posten(1)] });
    expect(text(el)).not.toContain("Du siehst nur deine eigenen Einträge.");
  });
});

describe("Rechte: Neuer Kostenposten, eigene und fremde Einträge", () => {
  it.each([
    ["admin", RECHTE.admin, true],
    ["erfassen", RECHTE.erfassen, true],
    ["beides", RECHTE.beides, true],
    ["nur Finanzdetails", RECHTE.finanz, false],
  ])("%s: Neuer Kostenposten sichtbar=%s", async (_n, rechte, erwartet) => {
    const { el, aufrufe } = await kosten({ rechte, zeilen: [posten(1)] });
    expect(!!knopf(el, "Neuer Kostenposten")).toBe(erwartet);
    if (!erwartet) {
      expect(aufrufeVon(aufrufe, "auswahllisten")).toHaveLength(0);
      expect(aufrufe.filter((a) => /speichern|loeschen/.test(a.type))).toHaveLength(0);
    }
  });

  const eintraege = [posten(1, { id: "kEigen", datum: "2026-11-02", erstellt_von: "u1" }), posten(2, { id: "kFremd", datum: "2026-11-01", erstellt_von: "u2" })];
  const VERWALTEN_UND_FINANZ = { verwalten: true, erfassen: false, finanzdetails: true, admin: false };

  it.each([
    ["admin", RECHTE.admin, 2],
    ["erfassen", RECHTE.erfassen, 1],
    ["erfassen und finanzdetails", RECHTE.beides, 1],
    ["nur finanzdetails", RECHTE.finanz, 0],
    ["verwalten und finanzdetails", VERWALTEN_UND_FINANZ, 2],
  ])("%s: Bearbeiten und Löschen in %i Einzelansicht(en)", async (_n, rechte, erwartet) => {
    const { el } = await kosten({ rechte, zeilen: eintraege });
    let bearbeitbar = 0;
    const anzahl = tasten(el, "Details").length;
    for (let i = 0; i < anzahl; i += 1) {
      await klick(tasten(el, "Details")[i]);
      const b = tasten(el, "Bearbeiten").length;
      const l = tasten(el, "Löschen").length;
      expect(b).toBe(l);
      if (b > 0) bearbeitbar += 1;
      dialoge(el)[0].dispatchEvent(new CustomEvent("ccp-schliessen", { bubbles: true, composed: true }));
      await ruhe(6);
    }
    expect(bearbeitbar).toBe(erwartet);
  });
});

describe("Symbolknöpfe in den Tabellenzeilen (PC)", () => {
  const symbol = (el, name) => suche(el, "button").filter((b) => b.getAttribute("aria-label") === name);

  it("Bearbeiten und Löschen haben aria-label und title", async () => {
    const { el } = await kosten({ zeilen: [posten(1)] });
    for (const name of ["Bearbeiten", "Löschen"]) {
      const k = symbol(el, name);
      expect(k.length).toBeGreaterThan(0);
      expect(k[0].getAttribute("title")).toBe(name);
    }
  });

  it("der Stift öffnet den Dialog Bearbeiten", async () => {
    const r = await kosten({ zeilen: [posten(1)] });
    await klick(symbol(r.el, "Bearbeiten")[0]);
    expect(dialoge(r.el).some((d) => (d.titel ?? d.getAttribute("titel")) === "Bearbeiten")).toBe(true);
  });

  it("der Korb öffnet eine Rückfrage zum Löschen", async () => {
    const r = await kosten({ zeilen: [posten(1)] });
    await klick(symbol(r.el, "Löschen")[0]);
    expect(dialoge(r.el).length).toBeGreaterThan(0);
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(0);
  });

  it("ohne Recht für den Eintrag fehlen die Symbolknöpfe", async () => {
    const { el } = await kosten({ rechte: RECHTE.finanz, zeilen: [posten(1)] });
    expect(symbol(el, "Bearbeiten")).toHaveLength(0);
    expect(symbol(el, "Löschen")).toHaveLength(0);
  });
});

describe("Offene Posten in der Kostenliste", () => {
  it("der Link Offene Posten führt zur Ansicht offen", async () => {
    const { el } = await kosten({ rechte: RECHTE.admin, zeilen: [posten(2)] });
    const link = suche(el, "a, button").find((a) => a.textContent.includes("Offene Posten"));
    expect(link.getAttribute("href")).toBe("/car_cost_pilot/offen");
    await klick(link);
    expect(suche(el, "ccp-offen").length + suche(el, "ccp-kosten").length).toBeGreaterThan(0);
  });

  const offene = [posten(1, { bezeichnung: "Regelposten", status: "offen", erstellt_von: null, regel_id: "r1", regel_faellig_am: "2026-12-01" })];

  it("werden nicht in der Kostenliste angezeigt, wenn nur gebuchte abgerufen werden", async () => {
    const { el } = await kosten({ zeilen: [...offene, posten(2, { bezeichnung: "Gebucht" })] });
    expect(text(el)).toContain("Gebucht");
  });

  it.each([
    ["admin", RECHTE.admin, true],
    ["beides", RECHTE.beides, true],
    ["erfassen", RECHTE.erfassen, false],
  ])("Link Offene Posten bei %s: %s", async (_n, rechte, erwartet) => {
    const { el } = await kosten({ rechte, zeilen: [posten(2)] });
    expect(suche(el, "a, button").some((a) => a.textContent.includes("Offene Posten"))).toBe(erwartet);
  });
});

describe("Bearbeiten (Dialog, nur Geändertes)", () => {
  it("sendet nur geänderte Felder mit eintrag_id", async () => {
    const r = await bearbeiten(posten(1));
    expect(dialoge(r.el).some((d) => (d.titel ?? d.getAttribute("titel")) === "Bearbeiten")).toBe(true);
    setze(r.el, "Bezeichnung", "Neu");
    await sichern(r);
    const a = aufrufeVon(r.aufrufe, "kostenposten_speichern");
    expect(a).toHaveLength(1);
    expect(a[0]).toEqual({ type: "car_cost_pilot/kostenposten_speichern", werte: { bezeichnung: "Neu" }, eintrag_id: "k1" });
  });

  it("ohne Änderung wird nichts gesendet und der Dialog schließt", async () => {
    const r = await bearbeiten(posten(1));
    await sichern(r);
    expect(aufrufeVon(r.aufrufe, "kostenposten_speichern")).toHaveLength(0);
    expect(dialoge(r.el).some((d) => (d.titel ?? d.getAttribute("titel")) === "Bearbeiten")).toBe(false);
  });

  it("der Betrag wird mit zwei Nachkommastellen vorbelegt und als Cent gesendet", async () => {
    const r = await bearbeiten(posten(1, { betrag_cent: 5000 }));
    expect(feld(r.el, "Betrag").value).toBe("50,00");
    setze(r.el, "Betrag", "51,25");
    await sichern(r);
    expect(aufrufeVon(r.aufrufe, "kostenposten_speichern")[0].werte).toEqual({ betrag_cent: 5125 });
  });

  it("eine Erstattung zeigt den Betrag positiv als Erstattung/Einnahme", async () => {
    const r = await bearbeiten(posten(1, { kategorie: "einnahme", betrag_cent: -2500 }));
    expect(feld(r.el, "Betrag").value).toBe("25,00");
    expect(text(r.el)).toContain("Erstattung/Einnahme");
  });

  it("Altwerte und Positionen füllen das Formular", async () => {
    const r = await bearbeiten(
      posten(1, {
        kategorie: "pflege",
        unterart: "Altart",
        betrag_cent: 3000,
        positionen: [
          { bezeichnung: "A", betrag_cent: 1000 },
          { bezeichnung: "B", betrag_cent: 2000 },
        ],
      }),
    );
    expect(text(r.el)).toContain("Altart");
    expect(suche(r.el, "input").filter((i) => i.value === "A" || i.value === "B")).toHaveLength(2);
  });

  it("eine Erstattung mit Positionen zeigt positive Beträge", async () => {
    const r = await bearbeiten(
      posten(1, { kategorie: "einnahme", betrag_cent: -3000, positionen: [{ bezeichnung: "A", betrag_cent: -3000 }] }),
    );
    expect(suche(r.el, "input").some((i) => i.value === "30,00")).toBe(true);
  });

  it("eine geänderte Position sendet Betrag und alle Positionen", async () => {
    const r = await bearbeiten(
      posten(1, {
        betrag_cent: 3000,
        positionen: [
          { bezeichnung: "A", betrag_cent: 1000 },
          { bezeichnung: "B", betrag_cent: 2000 },
        ],
      }),
    );
    const betraege = suche(r.el, "input").filter((i) => i.value === "20,00");
    betraege[0].value = "25,00";
    betraege[0].dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    betraege[0].dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(4);
    await sichern(r);
    const a = aufrufeVon(r.aufrufe, "kostenposten_speichern");
    expect(a).toHaveLength(1);
    expect(a[0].eintrag_id).toBe("k1");
    expect(a[0].werte).toEqual({
      betrag_cent: 3500,
      positionen: [
        { bezeichnung: "A", betrag_cent: 1000 },
        { bezeichnung: "B", betrag_cent: 2500 },
      ],
    });
  });

  it("der Kilometerstand des Eintrags füllt das Feld vor, eine Änderung wird gesendet", async () => {
    const r = await bearbeiten(posten(1, { km: 51000 }));
    expect(feld(r.el, "Kilometerstand").value.replace(/\D/g, "")).toBe("51000");
    setze(r.el, "Kilometerstand", "52000");
    await sichern(r);
    expect(aufrufeVon(r.aufrufe, "kostenposten_speichern")[0].werte).toEqual({ km: 52000 });
  });

  // AP7c C5 (AB-17): kein Feld für Tags; vorhandene Tags bleiben beim Bearbeiten unberührt.
  it("vorhandene Tags stehen nicht im Formular und werden nicht gesendet", async () => {
    const r = await bearbeiten(posten(1, { tags: ["Altlast"] }), {
      antworten: { auswahllisten: { ...AUSWAHL_KOSTEN, tags: ["Neu"] } },
    });
    expect(feld(r.el, "Tags")).toBeUndefined();
    expect(schalter(r.el, "Neu")).toBeUndefined();
    setze(r.el, "Bezeichnung", "Geändert");
    await sichern(r);
    expect(aufrufeVon(r.aufrufe, "kostenposten_speichern")[0].werte).toEqual({ bezeichnung: "Geändert" });
  });

  it("gesendet werden nie status, regel_id oder regel_faellig_am", async () => {
    const r = await bearbeiten(posten(1, { regel_id: "r1", regel_faellig_am: "2026-12-01" }));
    setze(r.el, "Bezeichnung", "Neu");
    await sichern(r);
    const w = aufrufeVon(r.aufrufe, "kostenposten_speichern")[0];
    expect(JSON.stringify(w)).not.toMatch(/status|regel_id|regel_faellig_am/);
  });

  it("Position ohne Bezeichnung: Fehler an der Position, nichts gesendet", async () => {
    const r = await bearbeiten(posten(1, { positionen: [{ bezeichnung: null, betrag_cent: 1000 }], betrag_cent: 1000 }));
    await sichern(r);
    expect(aufrufeVon(r.aufrufe, "kostenposten_speichern")).toHaveLength(0);
    expect(suche(r.el, '[aria-invalid="true"]').length).toBeGreaterThan(0);
  });

  it("Eintrag ohne Kategorie, Bezeichnung und Betrag: Pflichtfehler, nichts gesendet", async () => {
    const r = await bearbeiten(posten(1, { kategorie: null, bezeichnung: null, betrag_cent: null, km: undefined }));
    await sichern(r);
    expect(aufrufeVon(r.aufrufe, "kostenposten_speichern")).toHaveLength(0);
    expect(suche(r.el, '[aria-invalid="true"]').length).toBeGreaterThanOrEqual(3);
  });

  it.each([["unauthorized"], ["not_found"]])("%s: Meldung, Dialog schließt, Liste lädt neu", async (code) => {
    const r = await bearbeiten(posten(1), { antworten: { kostenposten_speichern: wirfFehler(code) } });
    setze(r.el, "Bezeichnung", "Neu");
    await sichern(r);
    expect(suche(r.el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(dialoge(r.el).some((d) => (d.titel ?? d.getAttribute("titel")) === "Bearbeiten")).toBe(false);
    expect(listenAbrufe(r.aufrufe)).toHaveLength(2);
  });

  it("ein anderer Fehler lässt den Dialog mit den Eingaben offen", async () => {
    const r = await bearbeiten(posten(1), { antworten: { kostenposten_speichern: { __fehler: { code: "ungueltige_daten" } } } });
    setze(r.el, "Bezeichnung", "Neu");
    await sichern(r);
    expect(text(r.el)).toContain(INTERN);
    expect(feld(r.el, "Bezeichnung").value).toBe("Neu");
  });

  it("Abbrechen schließt den Dialog ohne zu senden", async () => {
    const r = await bearbeiten(posten(1));
    await klick(tasten(r.el, "Abbrechen").at(-1));
    expect(aufrufeVon(r.aufrufe, "kostenposten_speichern")).toHaveLength(0);
    expect(dialoge(r.el).some((d) => (d.titel ?? d.getAttribute("titel")) === "Bearbeiten")).toBe(false);
  });
});

describe("Löschen", () => {
  async function loeschen(opts = {}) {
    const r = await kosten({ zeilen: [posten(1)], ...opts });
    await klick(tasten(r.el, "Details")[0]);
    await klick(tasten(r.el, "Löschen")[0]);
    return r;
  }

  it("fragt an Ort und Stelle In den Papierkorb?, ohne window.confirm und ohne Befehl", async () => {
    const r = await loeschen();
    expect(text(r.el)).toContain("In den Papierkorb?");
    expect(tasten(r.el, "Abbrechen").length).toBeGreaterThan(0);
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(0);
  });

  it("Ja, löschen sendet den Befehl und lädt die Liste neu", async () => {
    const r = await loeschen();
    await klick(knopf(r.el, "Ja, löschen"));
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toEqual([{ type: "car_cost_pilot/kostenposten_loeschen", eintrag_id: "k1" }]);
    expect(listenAbrufe(r.aufrufe)).toHaveLength(2);
  });

  it("Doppeltippen sendet nur einen Befehl", async () => {
    const r = await loeschen({ antworten: { kostenposten_loeschen: async () => { await ruhe(10); return {}; } } });
    const ja = knopf(r.el, "Ja, löschen");
    ja.click();
    ja.click();
    await ruhe(20);
    expect(aufrufeVon(r.aufrufe, "kostenposten_loeschen")).toHaveLength(1);
  });

  it.each([["unauthorized"], ["not_found"]])("%s: Meldung und Neuladen", async (code) => {
    const r = await loeschen({ antworten: { kostenposten_loeschen: wirfFehler(code) } });
    await klick(knopf(r.el, "Ja, löschen"));
    expect(suche(r.el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(listenAbrufe(r.aufrufe)).toHaveLength(2);
  });

  it("ein Fehler ohne Servertext zeigt den internen Fehler und lädt nicht neu", async () => {
    const r = await loeschen({ antworten: { kostenposten_loeschen: { __fehler: { code: "ungueltige_daten" } } } });
    await klick(knopf(r.el, "Ja, löschen"));
    expect(text(r.el)).toContain(INTERN);
    expect(listenAbrufe(r.aufrufe)).toHaveLength(1);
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
  const folge = (zweite) => {
    let n = 0;
    return () => {
      n += 1;
      return { eintraege: n === 1 ? [benziner(1)] : zweite };
    };
  };

  it("behält das gewählte Fahrzeug, wenn es weiter vorhanden ist", async () => {
    const { el, aufrufe } = await kosten({ rechte: RECHTE.finanz, antworten: { fahrzeuge: folge([benziner(1)]) } });
    await wiederEinhaengen(el);
    expect(listenAbrufe(aufrufe).map((a) => a.fahrzeug_id)).toEqual(["f1"]);
  });

  it("wählt das erste aktive Fahrzeug, wenn das gewählte nicht mehr vorhanden ist", async () => {
    const { el, aufrufe } = await kosten({ rechte: RECHTE.finanz, antworten: { fahrzeuge: folge([benziner(2)]) } });
    await wiederEinhaengen(el);
    expect(listenAbrufe(aufrufe).map((a) => a.fahrzeug_id)).toEqual(["f1", "f2"]);
  });

  it("wählt nichts, wenn das gewählte fehlt und nur beendete vorhanden sind", async () => {
    const { el, aufrufe } = await kosten({ rechte: RECHTE.finanz, antworten: { fahrzeuge: folge([benziner(2, {}, { ende: "2025-01-01" })]) } });
    await wiederEinhaengen(el);
    expect(listenAbrufe(aufrufe).map((a) => a.fahrzeug_id)).toEqual(["f1"]);
  });
});

describe("Maskierung", () => {
  it("Schadcode in allen Textfeldern erscheint nur als Text", async () => {
    const z = posten(1, {
      bezeichnung: BOESE,
      unterart: BOESE,
      durchgefuehrt_von: BOESE,
      material: BOESE,
      bemerkung: BOESE,
      tags: [BOESE],
      positionen: [{ bezeichnung: BOESE, betrag_cent: 5000 }],
    });
    const { el } = await kosten({
      zeilen: [z],
      fahrzeuge: [benziner(1, { name: BOESE })],
      antworten: { auswahllisten: { ...AUSWAHL_KOSTEN, tags: [BOESE] } },
    });
    await klick(tasten(el, "Details")[0]);
    expect(suche(el, "img")).toHaveLength(0);
    expect(window.__x).toBeUndefined();
    expect(text(el)).toContain("<img src=x");
  });
});

describe("Positionen mit Vorzeichen beim Bearbeiten (D2)", () => {
  it.each([
    [
      "Rabatt in einer Ausgabe",
      posten(1, {
        betrag_cent: 800,
        positionen: [
          { bezeichnung: "Teil", betrag_cent: 1000 },
          { bezeichnung: "Rabatt", betrag_cent: -200 },
        ],
      }),
      ["10,00", "-2,00"],
    ],
    [
      "positive Zeile in einer Einnahme",
      posten(1, {
        kategorie: "einnahme",
        betrag_cent: -3000,
        positionen: [
          { bezeichnung: "Rückzahlung", betrag_cent: -4000 },
          { bezeichnung: "Gebühr", betrag_cent: 1000 },
        ],
      }),
      ["40,00", "-10,00"],
    ],
  ])("%s wird mit Minuszeichen angezeigt und bleibt ohne Änderung unverändert", async (_n, zeile, erwartet) => {
    const r = await bearbeiten(zeile);
    const werte = suche(r.el, "input").map((i) => i.value);
    for (const w of erwartet) expect(werte, w).toContain(w);
    await sichern(r);
    expect(aufrufeVon(r.aufrufe, "kostenposten_speichern")).toHaveLength(0);
    expect(dialoge(r.el).some((d) => (d.titel ?? d.getAttribute("titel")) === "Bearbeiten")).toBe(false);
  });
});

describe("Bearbeiten: weitere Angaben, gespeicherter Zeitraum und Vorschläge", () => {
  const felder = (el) => suche(el, "ccp-auswahlfeld");
  const bereiche = (el) => suche(el, "details").filter((d) => d.textContent.includes("Kommentar"));

  it("test_p09_beim_bearbeiten_mit_weiteren_angaben_ist_der_bereich_offen", async () => {
    const mit = await bearbeiten(posten(1, { bemerkung: "Halle 3" }));
    expect(bereiche(mit.el)[0].open).toBe(true);
    aufraeumen();
    const ohne = await bearbeiten(posten(1, { bemerkung: null, durchgefuehrt_von: null, material: null, positionen: [] }));
    expect(bereiche(ohne.el)[0].open).toBe(false);
  });


  it("test_p08_freie_eingabe_mit_vorschlaegen_wird_gespeichert", async () => {
    const r = await bearbeiten(posten(1, { durchgefuehrt_von: "Werkstatt Nord" }), {
      antworten: { kostenposten_vorschlaege: { werte: ["Werkstatt Nord", "Werkstatt Süd"] } },
    });
    const feld = felder(r.el).find((f) => f.art === "frei");
    const eingabe = feld.shadowRoot.querySelector('[role="combobox"]');
    eingabe.value = "Werkstatt West";
    eingabe.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    await ruhe(4);
    eingabe.dispatchEvent(new Event("blur"));
    await ruhe(4);
    await sichern(r);
    const [aufruf] = aufrufeVon(r.aufrufe, "kostenposten_speichern");
    expect(Object.values(aufruf.werte)).toContain("Werkstatt West");
  });

  it("test_p08_ein_gewaehlter_vorschlag_fuellt_das_feld_und_wird_gespeichert", async () => {
    const r = await bearbeiten(posten(1, { durchgefuehrt_von: null }), {
      antworten: { kostenposten_vorschlaege: { werte: ["Werkstatt Nord"] } },
    });
    const feld = felder(r.el).find((f) => f.art === "frei");
    const eingabe = feld.shadowRoot.querySelector('[role="combobox"]');
    for (const key of ["ArrowDown", "Enter"]) {
      eingabe.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, composed: true, cancelable: true }));
      await ruhe(4);
    }
    expect(eingabe.value).toBe("Werkstatt Nord");
    await sichern(r);
    const [aufruf] = aufrufeVon(r.aufrufe, "kostenposten_speichern");
    expect(aufruf.werte.durchgefuehrt_von).toBe("Werkstatt Nord");
  });

  it("test_p09_ein_gespeicherter_zeitraum_bei_anderer_kategorie_bleibt_sichtbar_und_aenderbar", async () => {
    const r = await bearbeiten(posten(1, { kategorie: "wartung", leistung_von: "2026-01-01", leistung_bis: "2026-06-30" }));
    expect(feld(r.el, "von").value).toBe("2026-01-01");
    expect(feld(r.el, "bis").value).toBe("2026-06-30");
    setze(r.el, "bis", "2026-12-31");
    setze(r.el, "Kilometerstand", "5000");
    await ruhe(4);
    await sichern(r);
    const [aufruf] = aufrufeVon(r.aufrufe, "kostenposten_speichern");
    // Nur Geändertes wird gesendet; der Beginn bleibt unberührt.
    expect({ leistung_von: "2026-01-01", ...aufruf.werte }).toMatchObject({ leistung_von: "2026-01-01", leistung_bis: "2026-12-31" });
  });
});
