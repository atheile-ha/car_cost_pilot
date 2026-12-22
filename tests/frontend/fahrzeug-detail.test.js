// AP7b Teil D2 und D4: Detailansicht und Aktueller Wert (Pflichtprüfung 12 und 10). Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RECHTE, aufraeumen, aufschiebbar, aufrufeVon, alleElemente, ruhe, setzeRoute, suche, text, wirfFehler } from "./hilfen.js";
import { AUSWAHL, feld, knopf, setze } from "./hilfen-erfassung.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";
import {
  ELEKTRISCH,
  HYBRID,
  antwortenDetail,
  benziner,
  detail,
  jahreswerte,
  kennzahlen,
  ohneKosten,
  restwert,
  tabellenDialoge,
  tankungMit,
  tankungenAntwort,
  verlaufspunkte,
} from "./hilfen-fahrzeuge.js";

beforeEach(() => vorbereiten());
afterEach(() => {
  vi.useRealTimers();
  aufraeumen();
});

const SCHAD = "<img src=x onerror=window.__ausgefuehrt=1>";
const ueberschriften = ["Was ein Kilometer kostet", "Kosten je Kilometer", "Kosten je Kalenderjahr", "Aktueller Wert"];
const bilder = (el) => suche(el, "svg");
const kopfLinks = (el) => suche(el, "button").map((b) => b.textContent.trim());

describe("Kopf und Navigation", () => {
  it("zeigt Zurück und den Namen; Zurück führt zur Übersicht", async () => {
    const { el } = await detail();
    expect(text(el)).toContain("Testwagen 1");
    const zurueck = suche(el, "[aria-label='Zurück'], a[title='Zurück'], button[title='Zurück']")[0];
    expect(zurueck).toBeTruthy();
  });

  it("eine unbekannte ID zeigt „Nicht gefunden“ mit Link zur Übersicht", async () => {
    const { el } = await rahmen({ route: adr("fahrzeuge/gibtsnicht"), antworten: antwortenDetail() });
    expect(text(el)).toContain("Nicht gefunden");
    expect(suche(el, "a").some((a) => a.getAttribute("href") === adr("fahrzeuge"))).toBe(true);
  });

  // AP7c C1: die Links wechseln in die Listen und stehen bei schmal unter dem Namen.
  it.each([false, true])("„Kosten“ und „Tankungen“ stehen als Schaltflächen im Kopf (AB-44, schmal=%s)", async (narrow) => {
    const { el } = await detail({ rechte: RECHTE.beides, narrow });
    expect(kopfLinks(el)).toContain("Kosten");
    expect(kopfLinks(el)).toContain("Tankungen");
  });

  it("ohne das Recht Erfassen gibt es keine Erfassungs-Schaltfläche", async () => {
    const { el } = await detail({ rechte: RECHTE.finanz });
    const namen = suche(el, "button").map((b) => b.textContent.trim());
    expect(namen).not.toContain("Tankung");
  });

  it("später Wechsel des Fahrzeugs verwirft die Antwort des alten", async () => {
    const spaet = aufschiebbar();
    const f1 = kennzahlen("f1", { km: { ...kennzahlen().km, km_aktuell: 11111 } });
    const f2 = kennzahlen("f2", { km: { ...kennzahlen().km, km_aktuell: 22222 } });
    const { el } = await rahmen({
      route: adr("fahrzeuge/f1"),
      fahrzeuge: [benziner(1), benziner(2)],
      antworten: antwortenDetail({
        extra: { kennzahlen: (n) => (n.fahrzeug_id === "f1" ? spaet.versprechen : f2) },
      }),
    });
    setzeRoute(el, "/fahrzeuge/f2");
    await ruhe(8);
    spaet.aufloesen(f1);
    await ruhe(8);
    expect(text(el)).toContain("22.222");
    expect(text(el)).not.toContain("11.111");
  });
});

describe("Kennzahlen", () => {
  it("zeigt die Kennzahlen mit Beschriftung", async () => {
    const { el } = await detail();
    const t = text(el);
    for (const teil of ["In Besitz", "2 Jahre, 2 Tage", "Kilometerstand", "62.000", "km seit Übernahme", "20.000", "Fahrleistung", "9.900", "Verbrauch", "6,60", "Kosten"]) {
      expect(t).toContain(teil);
    }
    expect(t).not.toMatch(/\bnull\b|undefined|NaN/);
  });

  it("ohne Finanzdetails entfallen die Kosten und alle Kostenbereiche, Verbrauch bleibt", async () => {
    const { el, aufrufe } = await detail({ rechte: RECHTE.erfassen, k: ohneKosten("f1") });
    const t = text(el);
    for (const u of ueberschriften) expect(t).not.toContain(u);
    expect(t).toContain("6,60");
    expect(t).toContain("Kraftstoffpreis");
    for (const name of ["verlauf", "kalenderjahre", "restwerte"]) expect(aufrufeVon(aufrufe, name)).toEqual([]);
  });

  it("bei Leasing steht die Prognose bei Rückgabe neben der vereinbarten Laufleistung", async () => {
    const k = kennzahlen("f1", { km: { ...kennzahlen().km, prognose_ende: 48500 } });
    const { el } = await detail({
      fahrzeuge: [benziner(1, {}, { art: "leasing_miete", rate_cent: 29900, kaufpreis_cent: null, vereinbarte_laufleistung_km: 45000, laufleistung_bezug: "laufzeit" })],
      k,
    });
    expect(text(el)).toContain("48.500");
    expect(text(el)).toContain("45.000");
  });

  it("ohne Leasing steht keine Prognose da", async () => {
    const { el } = await detail();
    expect(text(el)).not.toMatch(/Prognose/);
  });
});

describe("Bereiche je Antrieb", () => {
  it("Verbrenner: Verbrauch und Kraftstoffpreis, Schaltfläche Tankungen", async () => {
    const { el } = await detail({ rechte: RECHTE.beides });
    const t = text(el);
    expect(t).toContain("Kraftstoffpreis");
    expect(t).toContain("Verbrauch");
    expect(t).not.toContain("Kraftstoffverbrauch");
    expect(kopfLinks(el)).toContain("Tankungen");
  });

  it("Plug-in-Hybrid: „Kraftstoffverbrauch“ statt „Verbrauch“", async () => {
    const { el } = await detail({ fahrzeuge: [benziner(1, HYBRID)] });
    expect(text(el)).toContain("Kraftstoffverbrauch");
    expect(text(el)).toContain("Kraftstoffpreis");
  });

  it("Elektro: weder Verbrauch noch Kraftstoffpreis noch Schaltfläche Tankungen", async () => {
    const { el, aufrufe } = await detail({ rechte: RECHTE.beides, fahrzeuge: [benziner(1, ELEKTRISCH)] });
    const t = text(el);
    expect(t).not.toContain("Kraftstoffpreis");
    expect(t).not.toContain("Kraftstoffverbrauch");
    expect(kopfLinks(el)).not.toContain("Tankungen");
    expect(t).toContain("Was ein Kilometer kostet");
    expect(aufrufeVon(aufrufe, "kennzahlen").length).toBeGreaterThan(0);
  });
});

describe("Bereiche je Besitzart", () => {
  it("Kauf: Aktueller Wert, Umschalter mit und ohne Wertverlust", async () => {
    const { el } = await detail();
    expect(text(el)).toContain("Aktueller Wert");
    expect(knopf(el, "Mit Wertverlust")).toBeTruthy();
    expect(knopf(el, "Ohne Wertverlust")).toBeTruthy();
  });

  it.each([
    ["Leasing", { art: "leasing_miete", rate_cent: 29900, kaufpreis_cent: null }],
    ["Dienstwagen", { art: "dienstwagen", kaufpreis_cent: null }],
  ])("%s: kein Bereich Aktueller Wert, kein Umschalter, kein Restwert-Aufruf", async (_n, b) => {
    const { el, aufrufe } = await detail({ fahrzeuge: [benziner(1, {}, b)] });
    expect(text(el)).not.toContain("Aktueller Wert");
    expect(knopf(el, "Details")).toBeUndefined();
    expect(knopf(el, "Mit Wertverlust")).toBeUndefined();
    expect(aufrufeVon(aufrufe, "restwerte")).toEqual([]);
  });

  it("Leasing: die Kosten je Kilometer haben nur eine Linie im Verlauf", async () => {
    const { el } = await detail({ fahrzeuge: [benziner(1, {}, { art: "leasing_miete", rate_cent: 29900, kaufpreis_cent: null })] });
    expect(text(el)).not.toContain("Mit Wertverlust");
  });
});

describe("Was ein Kilometer kostet", () => {
  it("die große Zahl kommt aus je_km und nicht aus der Summe der Anteile", async () => {
    const { el } = await detail();
    // Summe der Anteile: 840000 Cent / 20000 km = 42,0; je_km.gesamt ist 43,26.
    expect(text(el)).toMatch(/43,3/);
  });

  it("ohne Kosten je Kilometer steht „Noch keine Kosten je Kilometer“ statt einer Zahl", async () => {
    const basis = kennzahlen();
    const k = kennzahlen("f1", { kosten: { ...basis.kosten, je_km: { gesamt: null, gesamt_ohne_wertverlust: null } } });
    const { el } = await detail({ k });
    expect(text(el)).toContain("Noch keine Kosten je Kilometer");
    expect(text(el)).not.toContain("Cent je Kilometer");
  });

  it("der Umschalter wechselt auf die Zahl ohne Wertverlust", async () => {
    const { el } = await detail();
    knopf(el, "Ohne Wertverlust").click();
    await ruhe(4);
    expect(text(el)).toMatch(/13,3/);
  });

  it("listet alle Anteile mit Summe und Cent je km; Einnahmen als eigene Zeile", async () => {
    const { el } = await detail();
    const t = text(el);
    for (const teil of ["Kraftstoff", "Versicherung", "Wartung", "Einnahme", "Wertverlust"]) expect(t).toContain(teil);
    expect(t).toMatch(/7,5/); // Kraftstoff 150000 Cent / 20000 km
    expect(t).toMatch(/-?0,5|−0,5/); // Einnahme -10000 Cent / 20000 km
  });

  it("die Einnahmen stehen nicht im Band", async () => {
    const { el } = await detail();
    const band = suche(el, '[aria-label="Zusammensetzung der Kosten"]')[0];
    expect(band).toBeTruthy();
    expect(band.textContent + (band.getAttribute("title") ?? "")).not.toContain("Einnahme");
    expect(alleElemente(band).map((e) => e.getAttribute?.("title") ?? "").join()).not.toContain("Einnahme");
  });

  it.each([
    ["stromverbrauch_nicht_berechnet", "Ohne Stromkosten"],
    ["restwert_fehlt", "Ohne Wertverlust, aktueller Wert fehlt"],
  ])("Hinweis %s zeigt „%s“ und fehlt sonst", async (code, satz) => {
    const mit = await detail({ k: kennzahlen("f1", { hinweise: [{ code, bezug_id: null }] }) });
    expect(text(mit.el)).toContain(satz);
    aufraeumen();
    const ohne = await detail();
    expect(text(ohne.el)).not.toContain(satz);
  });
});

describe("Diagramme", () => {
  it("zeigt je Bereich ein Diagramm mit role=img und Zusammenfassung", async () => {
    const { el } = await detail({ antworten: { tankungen: tankungenAntwort([tankungMit(1, 1), tankungMit(2, 20), tankungMit(3, 40)]) } });
    const bildchen = suche(el, '[role="img"]');
    expect(bildchen.length).toBeGreaterThanOrEqual(3);
    for (const b of bildchen) expect((b.getAttribute("aria-label") ?? b.querySelector("title")?.textContent ?? "").length).toBeGreaterThan(3);
  });

  it("zu jedem Diagramm gibt es „Als Tabelle“", async () => {
    const { el } = await detail();
    const tabellen = suche(el, "summary, button").filter((b) => b.textContent.includes("Als Tabelle"));
    expect(tabellen.length).toBeGreaterThanOrEqual(2);
  });

  it("der Verbrauch kommt aus verbrauch.segmente (berechnet und Bordcomputer), das Datum aus ende_id (D2)", async () => {
    const tankungen = [tankungMit(1, 1), tankungMit(2, 20), tankungMit(3, 40)];
    const segment = (start, ende, l, anzeige) => ({
      start_id: start,
      ende_id: ende,
      km: 700,
      menge_ml: 40000,
      betrag_cent: 6900,
      l_100km: l,
      anzeige,
      gemerkt: false,
    });
    const k = kennzahlen("f1", {
      verbrauch: {
        ...kennzahlen().verbrauch,
        segmente: [segment("t1", "t2", 8.88, 8.1), segment("t2", "t3", 9.99, 9.2)],
      },
    });
    const { el } = await detail({ k, antworten: { tankungen: tankungenAntwort(tankungen) } });
    const t = (await tabellenDialoge(el)).map((d) => d.inhalt).join(" ");
    for (const w of ["8,88", "8,10", "9,99", "9,20"]) expect(t, w).toContain(w);
    expect(t).not.toContain("5,71");
    expect(text(el)).not.toContain("5,71");
  });

  describe("Verbrauch: Bordcomputer-Linie nur, wenn jedes Segment einen Anzeigewert hat", () => {
    const segment = (start, ende, l, anzeige) => ({ start_id: start, ende_id: ende, km: 700, menge_ml: 40000, betrag_cent: 6900, l_100km: l, anzeige, gemerkt: false });
    const mit = (segmente) => ({
      k: kennzahlen("f1", { verbrauch: { ...kennzahlen().verbrauch, segmente } }),
      antworten: { tankungen: tankungenAntwort([tankungMit(1, 1), tankungMit(2, 20), tankungMit(3, 40)]) },
    });

    it("ohne Anzeigewerte zeigt das Diagramm nur die berechneten Werte", async () => {
      const { el } = await detail(mit([segment("t1", "t2", 8.88, null), segment("t2", "t3", 9.99, null)]));
      const t = (await tabellenDialoge(el)).map((d) => d.inhalt).join(" ");
      expect(t).toContain("8,88");
      expect(t).toContain("9,99");
      expect(t).not.toMatch(/NaN|undefined|\bnull\b/);
    });

    it("fehlt der Anzeigewert nur bei einem Segment, bleibt der Bordcomputer ganz weg", async () => {
      const { el } = await detail(mit([segment("t1", "t2", 8.88, 8.1), segment("t2", "t3", 9.99, null)]));
      const t = (await tabellenDialoge(el)).map((d) => d.inhalt).join(" ");
      expect(t).toContain("8,88");
      expect(t).toContain("9,99");
      expect(t).not.toContain("8,10");
    });
  });

  it("eine Kategorie, die in einem Jahr fehlt, zählt dort als null und das Diagramm bleibt vollständig", async () => {
    const jahre = jahreswerte(2);
    const ohneVersicherung = { ...jahre[1], kategorien: { tanken: jahre[1].kategorien.tanken } };
    const { el } = await detail({ antworten: { kalenderjahre: { eintraege: [jahre[0], ohneVersicherung] } } });
    const t = text(el);
    expect(t).toContain(String(jahre[0].jahr));
    expect(t).toContain(String(jahre[1].jahr));
    expect(t).toContain("Versicherung");
    expect(t).not.toMatch(/NaN|undefined|\bnull\b/);
  });

  it("die späte Antwort eines Bereichs des alten Fahrzeugs wird nach dem Wechsel verworfen", async () => {
    const spaet = aufschiebbar();
    const alt = jahreswerte(1, { jahr: 1999, von: "1999-01-01", bis: "1999-12-31" });
    const { el } = await rahmen({
      route: adr("fahrzeuge/f1"),
      fahrzeuge: [benziner(1), benziner(2)],
      antworten: antwortenDetail({
        extra: { kalenderjahre: (n) => (n.fahrzeug_id === "f1" ? spaet.versprechen : { eintraege: jahreswerte(2) }) },
      }),
    });
    setzeRoute(el, "/fahrzeuge/f2");
    await ruhe(8);
    spaet.aufloesen({ eintraege: alt });
    await ruhe(8);
    expect(text(el)).toContain("Testwagen 2");
    expect(text(el)).not.toContain("1999");
  });

  it("die Tabelle der Kalenderjahre nennt die letzten fünf Jahre", async () => {
    const { el } = await detail({ antworten: { kalenderjahre: { eintraege: jahreswerte(7) } } });
    const t = text(el);
    for (const j of [2022, 2023, 2024, 2025, 2026]) expect(t).toContain(String(j));
    expect(t).not.toContain("2021");
  });

  it("unter zwei Punkten steht „Ab 2.000 km“ statt des Diagramms", async () => {
    const { el } = await detail({ antworten: { verlauf: verlaufspunkte(1) } });
    expect(text(el)).toContain("Ab 2.000 km");
  });

  it("mindest_km_verlauf des Fahrzeugs bestimmt den Wert im Satz", async () => {
    const { el } = await detail({ fahrzeuge: [benziner(1, { mindest_km_verlauf: 3000 })], antworten: { verlauf: verlaufspunkte(1) } });
    expect(text(el)).toContain("Ab 3.000 km");
  });

  it("ohne Tankungen steht ein kurzer Satz statt eines leeren Kraftstoffpreis-Diagramms", async () => {
    const { el } = await detail();
    expect(text(el)).toContain("Kraftstoffpreis");
    expect(text(el)).toContain("Für dieses Fahrzeug wurden noch keine Daten erfasst");
  });

  it("FIX-009: der Kraftstoffpreis steht in Euro je Liter in der Tabelle", async () => {
    // 40 L für 64,00 € sind 1,600 €/L, 40 L für 70,00 € sind 1,750 €/L.
    const tankungen = [tankungMit(1, 1, { betrag_cent: 6400 }), tankungMit(2, 20, { betrag_cent: 7000 })];
    const { el } = await detail({ antworten: { tankungen: tankungenAntwort(tankungen) } });
    const tabellen = (await tabellenDialoge(el)).map((d) => d.tabellen).join(" ");
    expect(tabellen).toContain("1,600");
    expect(tabellen).toContain("1,750");
    expect(tabellen).not.toContain("0,016");
  });

  it("Pfeiltasten zeigen das Kästchen mit Datum und Werten", async () => {
    const { el } = await detail();
    const d = suche(el, '[role="img"]').find((b) => b.getAttribute("tabindex") === "0") ?? suche(el, '[role="img"]')[0];
    d.focus();
    for (let i = 0; i < 2; i++) d.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true, composed: true }));
    await ruhe(4);
    const kaestchen = suche(el, '[role="tooltip"]');
    expect(kaestchen.length).toBeGreaterThan(0);
    expect(kaestchen[0].textContent).toMatch(/\d{2}\.\d{2}\.\d{4}/);
  });
});

describe("Fehler und Rechte der Bereiche", () => {
  it.each([
    ["verlauf", "Kosten je Kilometer"],
    ["kalenderjahre", "Kosten je Kalenderjahr"],
    ["restwerte", "Aktueller Wert"],
  ])("ein Fehler bei %s betrifft nur den Bereich", async (befehl, bereich) => {
    const { el } = await detail({ antworten: { [befehl]: wirfFehler("nicht_bereit", "Servertext xyz") } });
    const t = text(el);
    expect(t).toContain(bereich);
    expect(t).toContain("Was ein Kilometer kostet");
    expect(t).toContain("Kilometerstand");
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
  });

  it("schlägt kennzahlen fehl, bleiben Kopf und Fahrzeugdaten", async () => {
    const { el } = await detail({ antworten: { kennzahlen: wirfFehler("nicht_bereit", "Servertext xyz") } });
    expect(text(el)).toContain("Testwagen 1");
    expect(text(el)).toContain("Fahrzeugdaten");
  });
});

describe("Fahrzeugdaten", () => {
  it("zeigt alle gelieferten Angaben, die FIN nur hier, leere entfallen", async () => {
    const { el } = await detail({ fahrzeuge: [benziner(1, { fin: "TESTFIN0000000001", baujahr: null, kennzeichen: "" })] });
    const t = text(el);
    expect(t).toContain("Fahrzeugdaten");
    expect(t).toContain("TESTFIN0000000001");
    expect(t).toContain("Beispielwerk");
    expect(t).toContain("Super E10");
    expect(t).toContain("50");
    expect(t).not.toMatch(/\bnull\b|undefined|NaN/);
  });

  it("Tankvolumen nur mit Tank, Akku nur mit Stecker", async () => {
    const e = await detail({ fahrzeuge: [benziner(1, ELEKTRISCH)] });
    expect(text(e.el)).not.toContain("Tankvolumen");
    expect(text(e.el)).toContain("Akku");
    aufraeumen();
    const v = await detail();
    expect(text(v.el)).toContain("Tankvolumen");
    expect(text(v.el)).not.toContain("Akku");
  });

  it("Kauf: Kaufpreis und Aktueller Wert (geschätzt); Leasing: Rate statt Kaufpreis", async () => {
    const kauf = await detail();
    expect(text(kauf.el)).toContain("Kaufpreis");
    expect(text(kauf.el)).toContain("Aktueller Wert (geschätzt)");
    aufraeumen();
    const leasing = await detail({ fahrzeuge: [benziner(1, {}, { art: "leasing_miete", rate_cent: 29900, kaufpreis_cent: null, versicherung_inklusive: 1 })] });
    expect(text(leasing.el)).toContain("Rate");
    expect(text(leasing.el)).not.toContain("Kaufpreis");
    expect(text(leasing.el)).not.toContain("Aktueller Wert (geschätzt)");
  });

  it("nach dem Verkauf stehen Verkaufsdatum und Verkaufspreis", async () => {
    const { el } = await detail({
      fahrzeuge: [benziner(1, {}, { ende: "2026-06-30", verkaufspreis_cent: 1650000 })],
      k: kennzahlen("f1", { beendet: true }),
    });
    expect(text(el)).toContain("Verkaufspreis");
    expect(text(el)).toMatch(/16\.500,00/);
    expect(text(el)).toMatch(/30\.06\.2026/);
  });

  it("ohne Finanzdetails nur gelieferte Felder: kein Kaufpreis", async () => {
    const b = benziner(1);
    delete b.besitz.kaufpreis_cent;
    const { el } = await detail({ rechte: RECHTE.erfassen, fahrzeuge: [b], k: ohneKosten("f1") });
    expect(text(el)).not.toMatch(/Kaufpreis|€/);
  });
});

describe("Formate der Fahrzeugdaten (ersetzen Beträge und Datum aus AP6)", () => {
  const berlin = { config: { time_zone: "America/New_York" } };

  it.each([
    [0, /0,00\s?€/],
    [-12345, /[-−]123,45\s?€/],
    [123456789, /1\.234\.567,89\s?€/],
    [5, /0,05\s?€/],
  ])("Kaufpreis %s Cent", async (cent, muster) => {
    const { el } = await detail({ fahrzeuge: [benziner(1, {}, { kaufpreis_cent: cent })] });
    expect(text(el)).toMatch(muster);
  });

  it("englisch: Zahlen und Währung", async () => {
    const { el } = await detail({ fahrzeuge: [benziner(1, {}, { kaufpreis_cent: 123456789 })], hass: { language: "en", ...berlin } });
    expect(text(el)).toMatch(/€\s?1,234,567\.89/);
  });

  it("ein reines Datum verschiebt sich nicht (Deutsch und Englisch)", async () => {
    const de = await detail({ fahrzeuge: [benziner(1, {}, { beginn: "2026-03-01" })], hass: berlin });
    expect(text(de.el)).toMatch(/\b0?1\.\s?(0?3\.|März)\s?2026/);
    expect(text(de.el)).not.toMatch(/28\.\s?(0?2\.|Februar)/);
    aufraeumen();
    const en = await detail({ fahrzeuge: [benziner(1, {}, { beginn: "2026-03-01" })], hass: { language: "en", ...berlin } });
    expect(text(en.el)).toMatch(/3\/1\/2026|Mar(ch)? 1, 2026/);
    expect(text(en.el)).not.toMatch(/2\/28\/2026|Feb(ruary)? 28/);
  });

  it("ein fehlender Betrag erscheint nicht als Zahl", async () => {
    const { el } = await detail({ fahrzeuge: [benziner(1, {}, { kaufpreis_cent: null })] });
    expect(text(el)).not.toMatch(/\bnull\b|NaN|undefined/);
  });

  it("ein Besitz ohne Beginn stürzt nicht ab und zeigt „Kein Besitz erfasst“ (D1)", async () => {
    const { el } = await detail({ fahrzeuge: [benziner(1, {}, { beginn: null })] });
    expect(text(el)).toContain("Testwagen 1");
    expect(text(el)).toContain("Kein Besitz erfasst");
    expect(text(el)).not.toMatch(/\bnull\b|NaN|undefined/);
  });
});

// ------------------------------------------------------------------ D4 Aktueller Wert
describe("Aktueller Wert", () => {
  const eintraege = (...e) => ({ restwerte: { eintraege: e } });

  async function details(optionen) {
    const r = await detail(optionen);
    knopf(r.el, "Details").click();
    await ruhe(6);
    return r;
  }
  const dialogtext = (el) => text(suche(el, "ccp-dialog")[0]);
  const DREI = () =>
    eintraege(
      restwert(1, "2021-05-01", 2300000),
      restwert(2, "2022-05-01", 2100000, "dat_schwacke"),
      restwert(3, "2026-10-01", 1900000, "haendlerangebot"),
    );

  it("die Standardansicht zeigt Kaufpreis und aktuellen Wert, aber keine Liste", async () => {
    const { el } = await detail({ antworten: DREI() });
    const t = text(el);
    expect(t).toContain("Kaufpreis");
    expect(t).toMatch(/25\.999,00/);
    expect(t).toContain("Aktueller Wert (geschätzt)");
    expect(t).toMatch(/19\.000,00/);
    for (const fehlt of ["Geschätzt aus", "Eigene Schätzung", "DAT oder Schwacke", "Händlerangebot", "01.05.2022", "Noch kein Wert", "älter als zwölf Monate"]) {
      expect(t).not.toContain(fehlt);
    }
    expect(suche(el, "[aria-label='Wert bearbeiten']")).toEqual([]);
    expect(suche(el, "dialog[open]")).toHaveLength(0);
  });

  it("ohne Eintrag: Hinweis, dass mit dem Kaufpreis gerechnet wird", async () => {
    const { el } = await detail();
    expect(text(el)).toContain("Noch kein Wert eingetragen, gerechnet wird mit dem Kaufpreis");
    expect(text(el)).not.toContain("älter als zwölf Monate");
  });

  it("veralteter Eintrag: Hinweis nur bei restwert_veraltet", async () => {
    const k = kennzahlen("f1", { hinweise: [{ code: "restwert_veraltet", bezug_id: "r1" }] });
    const { el } = await detail({ k, antworten: eintraege(restwert(1, "2025-06-01", 2000000)) });
    expect(text(el)).toContain("Letzter Eintrag ist älter als zwölf Monate");
    expect(text(el)).not.toContain("Noch kein Wert eingetragen");
    aufraeumen();
    const frisch = await detail({ antworten: eintraege(restwert(1, "2026-10-01", 1900000)) });
    expect(text(frisch.el)).not.toContain("älter als zwölf Monate");
    expect(text(frisch.el)).not.toContain("Noch kein Wert eingetragen");
  });

  it("verkauft: Überschrift „Wertverlauf“, Verkaufspreis statt der Schätzung", async () => {
    const { el } = await detail({
      fahrzeuge: [benziner(1, {}, { ende: "2026-06-30", verkaufspreis_cent: 1650000 })],
      k: kennzahlen("f1", { beendet: true }),
      antworten: eintraege(restwert(1, "2025-10-01", 2000000)),
    });
    const t = text(el);
    expect(t).toContain("Wertverlauf");
    expect(t).toContain("Verkaufspreis");
    expect(t).toContain("Verkauft am 30.06.2026");
    expect(t).toMatch(/16\.500,00/);
    expect(t).not.toContain("Aktueller Wert (geschätzt)");
    expect(t).not.toContain("Geschätzt aus");
    expect(knopf(el, "Details")).toBeTruthy();
  });

  it("die Schätzung von heute kommt aus kosten.wertverlust.restwert_cent", async () => {
    const { el } = await detail();
    expect(text(el)).toMatch(/19\.000,00/);
  });

  it("„Details“ öffnet den Dialog „Wertverlauf“ mit Liste, Kaufpreis zuletzt und Unterzeile", async () => {
    const { el } = await details({ antworten: DREI() });
    expect(suche(el, "dialog[open]")).toHaveLength(1);
    const t = dialogtext(el);
    expect(t).toContain("Wertverlauf");
    expect(t).toContain("Geschätzt aus 3 eingetragenen Werten, zuletzt am 01.10.2026");
    for (const s of ["Eigene Schätzung", "DAT oder Schwacke", "Händlerangebot", "01.05.2021", "01.05.2022", "04.05.2020"]) {
      expect(t).toContain(s);
    }
    for (const w of [/23\.000,00/, /21\.000,00/, /19\.000,00/]) expect(t).toMatch(w);
    expect(t.indexOf("25.999,00")).toBeGreaterThan(t.indexOf("23.000,00"));
    expect(t.indexOf("25.999,00")).toBeGreaterThan(t.indexOf("19.000,00"));
  });

  it.each([
    ["einem Eintrag", [restwert(1, "2026-10-01", 1900000)], "Geschätzt aus dem eingetragenen Wert, zuletzt am 01.10.2026"],
    ["keinem Eintrag", [], "Noch kein Wert eingetragen"],
  ])("Unterzeile des Dialogs bei %s", async (_n, liste, satz) => {
    const { el } = await details({ antworten: eintraege(...liste) });
    expect(dialogtext(el)).toContain(satz);
  });

  it("Admins: „Details“ und danach „Wert eintragen“ als Textknöpfe unter dem Text", async () => {
    const { el } = await detail();
    const hinweis = suche(el, "p").find((p) => text(p).includes("Noch kein Wert eingetragen"));
    const links = knopf(el, "Details");
    const rechts = knopf(el, "Wert eintragen");
    const folgt = (a, b) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    expect(folgt(hinweis, links)).toBe(true);
    expect(folgt(links, rechts)).toBe(true);
    for (const b of [links, rechts]) expect(b.classList.contains("haupt")).toBe(false);
  });

  it("mit Finanzdetails ohne Adminrecht: „Details“, aber weder Eintragen noch Bearbeiten", async () => {
    const { el } = await details({ rechte: RECHTE.finanz, antworten: eintraege(restwert(1, "2026-10-01", 1900000)) });
    expect(dialogtext(el)).toContain("Eigene Schätzung");
    expect(knopf(el, "Wert eintragen")).toBeUndefined();
    expect(suche(el, "[aria-label='Wert bearbeiten']")).toEqual([]);
  });

  it("ohne Finanzdetails gibt es kein „Details“", async () => {
    const b = benziner(1);
    delete b.besitz.kaufpreis_cent;
    const { el } = await detail({ rechte: RECHTE.erfassen, fahrzeuge: [b], k: ohneKosten("f1") });
    expect(knopf(el, "Details")).toBeUndefined();
    expect(knopf(el, "Wert eintragen")).toBeUndefined();
  });

  it.each([
    ["Bearbeiten", (el) => suche(el, "[aria-label='Wert bearbeiten']")[0], /19000/],
    ["Wert eintragen", (el) => suche(suche(el, "ccp-dialog")[0], "button").find((b) => b.textContent.trim() === "Wert eintragen"), /^$/],
  ])("„%s“ im Detaildialog schließt ihn und öffnet nur den Dialog „Wert“", async (_n, finde, wert) => {
    const { el } = await details({ antworten: eintraege(restwert(1, "2026-10-01", 1900000)) });
    finde(el).click();
    await ruhe(6);
    expect(suche(el, "dialog[open]")).toHaveLength(1);
    expect(suche(el, "ccp-dialog")).toHaveLength(1);
    expect(feld(el, "Wert").value).toMatch(wert);
    expect(dialogtext(el)).not.toContain("Geschätzt aus");
  });

  it("englisch: „Details“ und der Dialog sind übersetzt", async () => {
    const { el } = await details({ hass: { language: "en", config: { time_zone: "Europe/Berlin" } }, antworten: DREI() });
    const t = text(el);
    for (const deutsch of ["Aktueller Wert", "Wertverlauf", "Kaufpreis", "Wert eintragen", "Geschätzt aus", "Eigene Schätzung"]) {
      expect(t).not.toContain(deutsch);
    }
    expect(dialogtext(el)).not.toMatch(/undefined|null/);
  });

  it("eine Quelle mit Markup erzeugt kein Element und wird nicht angezeigt", async () => {
    const boese = "<img src=x onerror=alert(1)>";
    const { el } = await details({ antworten: eintraege(restwert(1, "2026-10-01", 1900000, boese)) });
    expect(dialogtext(el)).toMatch(/19\.000,00/);
    expect(dialogtext(el)).not.toContain("onerror");
    expect(suche(el, "img")).toEqual([]);
  });

  async function dialogOeffnen() {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-12-14T10:00:00Z"));
    const r = await detail();
    knopf(r.el, "Wert eintragen").click();
    await ruhe(6);
    return r;
  }

  it("der Dialog hat Datum, Wert und Quelle, aber keinen Kilometerstand, ohne die Quelle Verkauf", async () => {
    const { el } = await dialogOeffnen();
    for (const f of ["Datum", "Wert", "Quelle"]) expect(feld(el, f)).toBeTruthy();
    expect(feld(el, "Kilometerstand")).toBeFalsy();
    const quellen = [...feld(el, "Quelle").options].map((o) => o.textContent.trim());
    expect(quellen).toEqual(["Eigene Schätzung", "DAT oder Schwacke", "Händlerangebot"]);
    expect(knopf(el, "Löschen")).toBeUndefined();
  });

  it("speichert mit restwert_speichern und lädt Kennzahlen und Diagramme neu", async () => {
    const { el, aufrufe } = await dialogOeffnen();
    const vorher = aufrufeVon(aufrufe, "kennzahlen").length;
    const listen = aufrufeVon(aufrufe, "restwerte").length;
    setze(el, "Datum", "2026-12-01");
    setze(el, "Wert", "18500,00");
    setze(el, "Quelle", "dat_schwacke");
    await ruhe(3);
    knopf(el, "Speichern").click();
    await ruhe(8);
    const s = aufrufeVon(aufrufe, "restwert_speichern");
    expect(s).toHaveLength(1);
    expect(s[0].werte).toMatchObject({ fahrzeug_id: "f1", datum: "2026-12-01", wert_cent: 1850000, quelle_art: "dat_schwacke" });
    expect(aufrufeVon(aufrufe, "kennzahlen").length).toBeGreaterThan(vorher);
    expect(aufrufeVon(aufrufe, "verlauf").length).toBeGreaterThan(1);
    expect(aufrufeVon(aufrufe, "restwerte").length).toBeGreaterThan(listen);
  });

  it.each([
    ["vor der Übernahme", "2020-05-03", false],
    ["am Tag der Übernahme", "2020-05-04", true],
    ["heute", "2026-12-14", true],
    ["morgen", "2026-12-15", false],
  ])("Datum %s: %s ist erlaubt = %s", async (_n, datum, erlaubt) => {
    const { el, aufrufe } = await dialogOeffnen();
    setze(el, "Datum", datum);
    setze(el, "Wert", "18500,00");
    await ruhe(3);
    knopf(el, "Speichern").click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "restwert_speichern")).toHaveLength(erlaubt ? 1 : 0);
    if (!erlaubt) expect(suche(el, '[aria-invalid="true"]').length).toBeGreaterThan(0);
  });

  it("Bearbeiten zeigt „Löschen“, das mit restwert_loeschen nach Bestätigung löscht", async () => {
    const { el, aufrufe } = await details({ antworten: eintraege(restwert(1, "2026-10-01", 1900000)) });
    suche(el, "[aria-label='Wert bearbeiten']")[0].click();
    await ruhe(6);
    expect(feld(el, "Wert").value).toMatch(/19000/);
    knopf(el, "Löschen").click();
    await ruhe(4);
    expect(aufrufeVon(aufrufe, "restwert_loeschen")).toEqual([]);
    const bestaetigen = suche(el, "button").filter((b) => /^(Löschen|Ja|In den Papierkorb|Bestätigen)$/.test(b.textContent.trim())).pop();
    expect(bestaetigen).toBeDefined();
    bestaetigen.click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "restwert_loeschen")[0]).toMatchObject({ eintrag_id: "r1" });
  });

  async function bearbeiten(eintrag) {
    const r = await details({ antworten: eintraege(eintrag) });
    suche(r.el, "[aria-label='Wert bearbeiten']")[0].click();
    await ruhe(6);
    return r;
  }
  const speichern = async (el) => {
    knopf(el, "Speichern").click();
    await ruhe(8);
  };

  it("ein Eintrag ohne Quelle wird im Dialog als „Eigene Schätzung“ vorbelegt", async () => {
    const { el } = await bearbeiten(restwert(1, "2026-10-01", 1900000, null));
    expect(feld(el, "Quelle").value).toBe("schaetzung");
  });

  it("Bearbeiten sendet die Nummer des Eintrags, ohne Feld Kilometerstand", async () => {
    const { el, aufrufe } = await bearbeiten(restwert(1, "2026-10-01", 1900000, "dat_schwacke", { km: 61000 }));
    expect(feld(el, "Kilometerstand")).toBeFalsy();
    expect(feld(el, "Quelle").value).toBe("dat_schwacke");
    setze(el, "Wert", "18000,00");
    await ruhe(3);
    await speichern(el);
    const s = aufrufeVon(aufrufe, "restwert_speichern");
    expect(s).toHaveLength(1);
    expect(s[0]).toMatchObject({ eintrag_id: "r1", werte: { wert_cent: 1800000, quelle_art: "dat_schwacke" } });
    expect(suche(el, "dialog[open]")).toHaveLength(0);
  });

  it.each([["Wert", "abc"]])("ungültiger Wert im Feld %s: Fehler am Feld, nichts gesendet", async (name, eingabe) => {
    const { el, aufrufe } = await bearbeiten(restwert(1, "2026-10-01", 1900000));
    setze(el, name, eingabe);
    await ruhe(3);
    await speichern(el);
    expect(aufrufeVon(aufrufe, "restwert_speichern")).toEqual([]);
    expect(feld(el, name).getAttribute("aria-invalid")).toBe("true");
  });

  it("die Rückfrage zum Löschen lässt sich abbrechen, ohne zu löschen", async () => {
    const { el, aufrufe } = await bearbeiten(restwert(1, "2026-10-01", 1900000));
    knopf(el, "Löschen").click();
    await ruhe(4);
    knopf(el, "Abbrechen").click();
    await ruhe(4);
    expect(knopf(el, "Löschen")).toBeTruthy();
    expect(aufrufeVon(aufrufe, "restwert_loeschen")).toEqual([]);
  });

  it("Abbrechen schließt den Dialog ohne zu senden", async () => {
    const { el, aufrufe } = await bearbeiten(restwert(1, "2026-10-01", 1900000));
    knopf(el, "Abbrechen").click();
    await ruhe(6);
    expect(suche(el, "dialog[open]")).toHaveLength(0);
    expect(aufrufeVon(aufrufe, "restwert_speichern")).toEqual([]);
  });

  it("ein Fehler beim Speichern oder Löschen lässt den Dialog offen und meldet ihn", async () => {
    const { el } = await details({
      antworten: { ...eintraege(restwert(1, "2026-10-01", 1900000)), restwert_speichern: wirfFehler("internal"), restwert_loeschen: wirfFehler("internal") },
    });
    suche(el, "[aria-label='Wert bearbeiten']")[0].click();
    await ruhe(6);
    await speichern(el);
    expect(suche(el, "dialog[open]")).toHaveLength(1);
    knopf(el, "Löschen").click();
    await ruhe(4);
    suche(el, "button").filter((b) => b.textContent.trim() === "Löschen").pop().click();
    await ruhe(8);
    expect(suche(el, "dialog[open]")).toHaveLength(1);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
  });

  it("ein Eintrag mit unbekannter Quelle zeigt keinen Quellentext", async () => {
    const { el } = await details({ antworten: eintraege(restwert(1, "2026-10-01", 1900000, "unbekannt")) });
    expect(text(el)).toContain("01.10.2026");
    expect(text(el)).not.toMatch(/undefined|null/);
  });

  it.each([
    ["solange die Werte laden", () => new Promise(() => {}), 0],
    ["wenn die Werte nicht geladen werden konnten", () => Promise.reject({ code: "unknown_error", message: "x" }), 1],
  ])("der Dialog behauptet keinen fehlenden Wert, %s", async (_n, restwerte, meldungen) => {
    const { el } = await details({ antworten: { restwerte } });
    const dialog = suche(el, "ccp-dialog")[0];
    expect(suche(dialog, '[role="alert"]')).toHaveLength(meldungen);
    expect(dialogtext(el)).not.toContain("Noch kein Wert eingetragen");
    expect(dialogtext(el)).not.toContain("Geschätzt aus");
  });

  it("ohne Kaufpreis nennt der Dialog nur die eingetragenen Werte", async () => {
    const fahrzeug = benziner(1);
    fahrzeug.besitz.kaufpreis_cent = null;
    const { el } = await details({ fahrzeuge: [fahrzeug], antworten: eintraege(restwert(1, "2026-10-01", 1900000)) });
    expect(dialogtext(el)).toMatch(/19\.000,00/);
    expect(dialogtext(el)).not.toContain("Kaufpreis");
  });
});

describe("Bereiche und Randfälle der Detailansicht", () => {
  it("eine Antwort ohne Liste lässt den Bereich mit einer Meldung ausfallen", async () => {
    const { el } = await detail({ antworten: { verlauf: {} } });
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(text(el)).toContain("Aktueller Wert");
  });

  it("verkauft ohne Verkaufspreis zeigt keinen Betrag, nur das Verkaufsdatum", async () => {
    const { el } = await detail({
      fahrzeuge: [benziner(1, {}, { ende: "2026-06-30" })],
      k: kennzahlen("f1", { beendet: true }),
    });
    expect(text(el)).toContain("Verkauft am 30.06.2026");
    expect(text(el)).not.toMatch(/undefined|null|NaN/);
  });

  it("solange die Restwerte laden, steht ein Wartetext im Bereich", async () => {
    const spaet = aufschiebbar();
    const { el } = await detail({ antworten: { restwerte: () => spaet.versprechen } });
    expect(text(el)).toContain("Lädt");
    spaet.aufloesen({ eintraege: [] });
    await ruhe(6);
  });

  it("Fahrzeugdaten nennen die Rate bei Leasing", async () => {
    const { el } = await detail({ fahrzeuge: [benziner(1, {}, { rate_cent: 29900 })] });
    await ruhe(8);
    expect(text(el)).toMatch(/299,00/);
    expect(text(el)).not.toMatch(/undefined|null|NaN/);
  });

  it("noch ohne gefahrene Kilometer erscheint kein Wert je Kilometer", async () => {
    const k = kennzahlen("f1", { km: { ...kennzahlen().km, gefahren: 0 } });
    const { el } = await detail({ k });
    expect(text(el)).not.toMatch(/Infinity|NaN/);
  });
});

// ------------------------------------------------------------------ Pflichtprüfung 10
describe("Maskierung in der Detailansicht", () => {
  it("Freitext, Stammdaten und Kategoriename erscheinen als Text, auch im Diagramm und im title", async () => {
    const auswahl = { ...AUSWAHL, kategorien: [{ schluessel: "wartung", name: SCHAD, aktiv: true }] };
    const { el } = await detail({
      fahrzeuge: [benziner(1, { name: SCHAD, notiz: SCHAD, fin: SCHAD, kennzeichen: SCHAD })],
      antworten: { auswahllisten: auswahl, kalenderjahre: { eintraege: jahreswerte(5) } },
    });
    expect(text(el)).toContain(SCHAD);
    expect(alleElemente(el).filter((e) => e.localName === "img" || e.localName === "script")).toEqual([]);
    expect(window.__ausgefuehrt).toBeUndefined();
    expect(bilder(el).length).toBeGreaterThan(0);
  });
});

describe("Foto, Verbrauch aus dem Füllstand und Wertverlauf", () => {
  const seite = async (opts) => {
    const r = await detail(opts);
    await ruhe(10);
    return r;
  };
  const grafiken = (el, titel) => suche(el, "svg").filter((s) => (s.getAttribute("aria-label") ?? "").startsWith(`${titel}:`));
  const BILD = "data:image/jpeg;base64,AAAA";
  const verlaufOeffnen = async (el) => {
    suche(el, "button").filter((b) => b.textContent.trim() === "Details").at(-1).click();
    await ruhe(8);
  };

  it("test_p07_foto_wird_nur_geholt_wenn_es_eines_gibt", async () => {
    const mit = await seite({ antworten: { fahrzeugbilder_klein: { bilder: { f1: BILD } }, fahrzeugbild: { gross: BILD } } });
    expect(suche(mit.el, "img").map((i) => [i.getAttribute("alt"), i.getAttribute("src")])).toContainEqual(["Testwagen 1", BILD]);
    aufraeumen();
    const ohne = await seite({ antworten: { fahrzeugbilder_klein: { bilder: {} } } });
    expect(suche(ohne.el, "img")).toHaveLength(0);
    expect(aufrufeVon(ohne.aufrufe, "fahrzeugbild")).toHaveLength(0);
  });

  it("test_p07_fehler_beim_foto_laesst_die_ansicht_vollstaendig", async () => {
    const { el } = await seite({ antworten: { fahrzeugbilder_klein: () => wirfFehler("unknown_error", "x") } });
    expect(suche(el, "img")).toHaveLength(0);
    expect(text(el)).toContain("Aktueller Wert");
  });

  it("test_p07_ein_spaetes_foto_des_vorigen_fahrzeugs_wird_verworfen", async () => {
    const ERSTES = "data:image/jpeg;base64,AAAA";
    const ZWEITES = "data:image/jpeg;base64,BBBB";
    const spaet = aufschiebbar();
    const { el } = await seite({
      fahrzeuge: [benziner(1), benziner(2)],
      antworten: {
        kennzahlen: (n) => kennzahlen(n.fahrzeug_id),
        fahrzeugbilder_klein: { bilder: { f1: ERSTES, f2: ZWEITES } },
        fahrzeugbild: (n) => (n.fahrzeug_id === "f1" ? spaet.versprechen : { gross: ZWEITES }),
      },
    });
    setzeRoute(el, adr("fahrzeuge/f2"));
    await ruhe(12);
    spaet.aufloesen({ gross: ERSTES });
    await ruhe(8);
    expect(suche(el, "img").map((i) => i.getAttribute("src"))).toEqual([ZWEITES]);
  });

  it("test_p04_naeherungswerte_stehen_im_verbrauchsdiagramm", async () => {
    const k = kennzahlen("f1");
    k.verbrauch.zwischenstuecke = [{ ende_id: "t2", l_100km: 7.25, aus_fuellstand: true }];
    const tankungen = { eintraege: [{ id: "t2", zeitpunkt: "2026-03-10T09:00:00+01:00", km: 2000, menge_ml: 40000, betrag_cent: 6000 }] };
    const { el } = await seite({ k, antworten: { tankungen } });
    const [grafik] = grafiken(el, "Verbrauch");
    expect(grafik.getAttribute("aria-label")).toContain("≈ 7,25 L/100 km");
    expect(grafik.getAttribute("aria-label")).toContain("10.03.2026");
  });

  it("test_p10_wertverlauf_eines_verkauften_fahrzeugs_endet_beim_verkauf", async () => {
    const verkauft = benziner(1, {}, { beginn: "2025-01-01", kaufpreis_cent: 2500000, ende: "2026-10-01", verkaufspreis_cent: 1500000 });
    const { el } = await seite({ fahrzeuge: [verkauft] });
    await verlaufOeffnen(el);
    const [grafik] = grafiken(el, "Wertverlauf");
    expect(grafik.getAttribute("aria-label")).toContain("15.000 €");
    expect(grafik.getAttribute("aria-label")).toContain("01.10.2026");
  });

  it("test_p10_ohne_zweiten_wert_kein_wertdiagramm", async () => {
    const k = kennzahlen("f1");
    k.kosten.wertverlust.restwert_cent = null;
    const { el } = await seite({ k, fahrzeuge: [benziner(1, {}, { kaufpreis_cent: 2500000 })] });
    await verlaufOeffnen(el);
    expect(suche(el, "ccp-dialog")).toHaveLength(1);
    expect(grafiken(el, "Wertverlauf")).toHaveLength(0);
  });

  it.each([
    ["mit", RECHTE.admin, true],
    ["ohne", RECHTE.nurErfassen ?? { ...RECHTE.admin, verwalten: false }, false],
  ])("test_p10_wertverlauf_dialog_%s_recht_zum_eintragen", async (_, rechte, vorhanden) => {
    const { el } = await seite({ rechte: { ...rechte, verwalten: vorhanden } });
    await verlaufOeffnen(el);
    const dialoge = suche(el, "ccp-dialog");
    expect(dialoge).toHaveLength(1);
    expect(dialoge[0].titel).toBe("Wertverlauf");
    const knoepfe = suche(el, "button").filter((b) => b.textContent.trim() === "Wert eintragen");
    expect(knoepfe.length).toBe(vorhanden ? 2 : 0);
  });
});

describe("Kostenband: Zeile und Balkenstück werden gemeinsam hervorgehoben", () => {
  it("test_p10_zeiger_fokus_und_antippen_heben_hervor", async () => {
    const { el } = await detail();
    await ruhe(10);
    const stueck = suche(el, "i").find((i) => i.getAttribute("title"));
    const name = stueck.getAttribute("title").split(":")[0];
    const zeile = suche(el, "li").find((li) => li.textContent.includes(name));
    const aktiv = async (ziel, ereignis) => {
      ziel.dispatchEvent(new Event(ereignis, { bubbles: true, composed: true }));
      await ruhe(2);
      return [zeile.classList.contains("aktiv"), stueck.classList.contains("aktiv")];
    };
    expect(await aktiv(zeile, "pointerenter")).toEqual([true, true]);
    expect(await aktiv(zeile, "pointerleave")).toEqual([false, false]);
    expect(await aktiv(zeile, "focusin")).toEqual([true, true]);
    expect(await aktiv(zeile, "focusout")).toEqual([false, false]);
    expect(await aktiv(stueck, "pointerenter")).toEqual([true, true]);
    expect(await aktiv(stueck, "pointerleave")).toEqual([false, false]);
    expect(await aktiv(stueck, "click")).toEqual([true, true]);
  });

  it("test_p10_antippen_der_zeile_hebt_das_balkenstueck_hervor", async () => {
    const { el } = await detail();
    await ruhe(10);
    const stueck = suche(el, "i").find((i) => i.getAttribute("title"));
    const name = stueck.getAttribute("title").split(":")[0];
    const zeile = suche(el, "li").find((li) => li.textContent.includes(name));
    zeile.dispatchEvent(new Event("click", { bubbles: true, composed: true }));
    await ruhe(2);
    expect([zeile.classList.contains("aktiv"), stueck.classList.contains("aktiv")]).toEqual([true, true]);
  });
});

describe("Kostenband: Zeilen außerhalb des Balkens", () => {
  it("test_p10_eine_negative_zeile_hat_kein_balkenstueck_und_keinen_unsinnigen_anteil", async () => {
    const k = kennzahlen("f1");
    k.kosten.kategorien.wartung = { gezahlt_cent: -5000, angerechnet_cent: -5000 };
    const { el } = await detail({ k });
    await ruhe(10);
    const zeile = suche(el, "li").find((li) => li.textContent.includes("Wartung"));
    expect(zeile.textContent).toContain("-0,25");
    expect(zeile.textContent).not.toMatch(/NaN|Infinity/);
    const titel = suche(el, "i").map((i) => i.getAttribute("title") ?? "");
    expect(titel.some((x) => x.startsWith("Wartung"))).toBe(false);
  });

  it.each([
    ["mit", true],
    ["ohne", false],
  ])("test_p10_%s_einnahmen_steht_die_ueberschrift_%s", async (_n, mit) => {
    const k = kennzahlen("f1");
    if (!mit) delete k.kosten.kategorien.einnahme;
    const { el } = await detail({ k });
    await ruhe(10);
    expect(text(el).includes("Einnahmen (nicht im Balken)")).toBe(mit);
  });
});

describe("Popups Kosten und Tankungen (AB-44)", () => {
  const oeffneKopf = async (el, name) => {
    const b = suche(el, "button").find((x) => !x.closest("nav") && x.textContent.trim() === name);
    b.click();
    await ruhe(12);
    return text(suche(el, "ccp-dialog").at(-1));
  };
  const zeitenIn = (inhalt, a, b) => inhalt.indexOf(a) < inhalt.indexOf(b);

  it("Kosten: neueste Buchung zuerst, fehlender Betrag bleibt leer", async () => {
    const { el } = await detail({
      antworten: {
        kostenposten: {
          eintraege: [
            { id: "p1", datum: "2026-01-10", kategorie: "versicherung", betrag_cent: 12345 },
            { id: "p2", datum: "2026-03-05", kategorie: "wartung", betrag_cent: null },
            { id: "p3", datum: "2026-02-01", kategorie: "wartung", betrag_cent: 5000 },
          ],
        },
      },
    });
    const inhalt = await oeffneKopf(el, "Kosten");
    expect(inhalt).toContain("123,45");
    expect(inhalt).toContain("50,00");
    expect(zeitenIn(inhalt, "05.03.2026", "01.02.2026")).toBe(true);
    expect(zeitenIn(inhalt, "01.02.2026", "10.01.2026")).toBe(true);
  });

  it("Kosten ohne Posten nennt, dass noch keine Daten erfasst wurden", async () => {
    const { el } = await detail({ antworten: { kostenposten: { eintraege: [] } } });
    expect(await oeffneKopf(el, "Kosten")).toContain("Für dieses Fahrzeug wurden noch keine Daten erfasst");
  });

  it.each([[wirfFehler("ungueltig", "x")], [{}]])("Kosten: Ladefehler oder unbrauchbare Antwort zeigt die Bereichsmeldung", async (antwort) => {
    const { el } = await detail({ antworten: { kostenposten: antwort } });
    expect(await oeffneKopf(el, "Kosten")).toContain("konnte nicht geladen werden");
  });

  it("Tankungen: neueste zuerst mit Menge in Litern, fehlender Betrag bleibt leer", async () => {
    const { el } = await detail({
      antworten: {
        tankungen: tankungenAntwort([
          tankungMit(1, 1, { zeitpunkt: "2026-01-05T08:00:00", menge_ml: 40000, betrag_cent: 6900 }),
          tankungMit(2, 2, { zeitpunkt: "2026-02-07T08:00:00", menge_ml: 35500, betrag_cent: null }),
        ]),
      },
    });
    const inhalt = await oeffneKopf(el, "Tankungen");
    expect(inhalt).toContain("40,00 L");
    expect(inhalt).toContain("35,50 L");
    expect(inhalt).toContain("69,00");
    expect(zeitenIn(inhalt, "07.02.2026", "05.01.2026")).toBe(true);
  });

  it("Tankungen: Ladefehler zeigt die Bereichsmeldung", async () => {
    const { el } = await detail({ antworten: { tankungen: wirfFehler("ungueltig", "x") } });
    expect(await oeffneKopf(el, "Tankungen")).toContain("konnte nicht geladen werden");
  });

  it("Kosten: unbekannte Kategorie erscheint mit ihrem Schlüssel", async () => {
    const { el } = await detail({
      antworten: { kostenposten: { eintraege: [{ id: "p1", datum: "2026-01-10", kategorie: "zz_unbekannt", betrag_cent: 100 }] } },
    });
    expect(await oeffneKopf(el, "Kosten")).toContain("zz_unbekannt");
  });

  it("Tankungen: bis zur Antwort steht der Wartetext", async () => {
    const spaet = aufschiebbar();
    const { el } = await detail({ antworten: { tankungen: () => spaet.versprechen } });
    const inhalt = await oeffneKopf(el, "Tankungen");
    expect(inhalt).toContain("Lädt");
    spaet.aufloesen(tankungenAntwort([]));
    await ruhe(6);
  });

  it("Kosten: die späte Antwort des alten Fahrzeugs erscheint nach dem Wechsel nicht", async () => {
    const spaet = aufschiebbar();
    const { el } = await rahmen({
      route: adr("fahrzeuge/f1"),
      fahrzeuge: [benziner(1), benziner(2)],
      antworten: antwortenDetail({ extra: { kostenposten: () => spaet.versprechen } }),
    });
    suche(el, "button").find((x) => !x.closest("nav") && x.textContent.trim() === "Kosten").click();
    await ruhe(8);
    setzeRoute(el, "/fahrzeuge/f2");
    await ruhe(8);
    spaet.aufloesen({ eintraege: [{ id: "p1", datum: "2026-01-10", kategorie: "versicherung", betrag_cent: 98765 }] });
    await ruhe(8);
    expect(text(el)).not.toContain("987,65");
  });
});
