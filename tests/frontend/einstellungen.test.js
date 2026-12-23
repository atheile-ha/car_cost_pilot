// AP7b Teil E, Pflichtprüfung 14: Ansicht „Einstellungen“ (Adresse verwaltung). Alle Daten sind erfunden.
// Ersetzt die Beschreibung „Verwaltung“ aus ansichten.test.js (Version, Papierkorb, Protokoll, Ladefehler).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RECHTE, VERSION, aufraeumen, aufrufeVon, alleElemente, aufschiebbar, ruhe, suche, text, wirfFehler } from "./hilfen.js";
import { feld, knopf, setze } from "./hilfen-erfassung.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => vorbereiten());
afterEach(() => {
  vi.useRealTimers();
  aufraeumen();
});

const SCHAD = "<img src=x onerror=window.__ausgefuehrt=1>";
const KAT = ["versicherung", "behoerde", "wartung", "pflege", "leasing_miete", "dienstwagen", "sonstiges", "einnahme", "einnahme_energie"];

const liste = (extra = {}) => ({
  tags: ["Urlaub", "Arbeit"],
  unterarten: { ...Object.fromEntries(KAT.map((k) => [k, []])), wartung: ["Inspektion", "Reifen"], ...extra.unterarten },
  kraftstoffsorten: { benzin: ["Super E10", "Super E5"], diesel: ["Diesel"], lpg: [], cng: [] },
  kategorien: KAT.map((schluessel, i) => ({ schluessel, name: `Kat ${i + 1}`, aktiv: true })),
  ...extra.rest,
});

async function oeffnen({ auswahl = liste(), antworten = {}, rechte = RECHTE.admin, bereich = "" } = {}) {
  const r = await rahmen({
    route: adr(bereich ? `verwaltung/${bereich}` : "verwaltung"),
    rechte,
    antworten: {
      auswahllisten: auswahl,
      auswahlliste_speichern: {},
      auswahlwert_umbenennen: { geaendert: 3 },
      einstellungen: { papierkorb_tage: 30, protokoll_monate: 24, sync: {} },
      einstellungen_speichern: { papierkorb_tage: 30, protokoll_monate: 24, sync: {} },
      ...antworten,
    },
  });
  return r;
}

/** Zeile (Listenelement) zu einem sichtbaren Namen. */
function zeile(el, name) {
  const treffer = alleElemente(el).filter((e) => !e.children.length && e.textContent.trim() === name);
  const feldMitWert = suche(el, "input").filter((i) => i.value === name);
  const start = treffer[0] ?? feldMitWert[0];
  return start?.closest("li, tr, [role=listitem], [role=row]") ?? undefined;
}
const inZeile = (z, name) => [...z.querySelectorAll("button")].find((b) => (b.getAttribute("aria-label") ?? b.textContent).trim().startsWith(name));
const sendungen = (aufrufe, name) => aufrufeVon(aufrufe, name);
/** Verschieben über den Griff einer Zeile mit den Pfeiltasten. */
const pfeil = (z, key) =>
  inZeile(z, "Verschieben").dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, composed: true, cancelable: true }));
/** Jeder Bereich hat sein eigenes „Speichern“; gemeint ist das auf die Aufbewahrungsfelder folgende. */
function speichernAufbewahrung(el) {
  const alle = alleElemente(el);
  return alle
    .slice(alle.indexOf(feld(el, "Protokoll")))
    .find((e) => e.localName === "button" && e.textContent.trim() === "Speichern");
}

describe("Zugang", () => {
  it("zeigt Titel Einstellungen, Version, und die Bereiche", async () => {
    const { el } = await oeffnen();
    const t = text(el);
    for (const teil of ["Einstellungen", "Kategorien", "Unterarten", "Kraftstoffsorten", "Tags", "Papierkorb", "Protokoll", "Version", VERSION]) {
      expect(t).toContain(teil);
    }
  });

  it.each([
    ["nur Erfassen", RECHTE.erfassen],
    ["nur Finanzdetails", RECHTE.finanz],
    ["beides", RECHTE.beides],
  ])("test_p21 %s: erreichbar, ohne Verwaltungsbereiche und ohne Abruf der Einstellungen", async (_n, rechte) => {
    const { el, aufrufe } = await oeffnen({ rechte });
    expect(suche(el, "nav a").some((a) => a.textContent.includes("Einstellungen"))).toBe(true);
    for (const teil of ["Aufbewahrung", "Papierkorb", "Protokoll"]) expect(text(el)).not.toContain(teil);
    expect(sendungen(aufrufe, "einstellungen")).toEqual([]);
  });

  it("ohne Recht ist die Ansicht nicht erreichbar und es wird nichts geladen", async () => {
    const { el, aufrufe } = await oeffnen({ rechte: RECHTE.ohne });
    expect(text(el)).not.toContain("Aufbewahrung");
    expect(suche(el, "nav a")).toEqual([]);
    expect(sendungen(aufrufe, "einstellungen")).toEqual([]);
  });

  it("ein Fehler beim Laden der Einstellungen zeigt eine Meldung", async () => {
    const { el } = await oeffnen({ antworten: { einstellungen: wirfFehler("nicht_bereit", "x") } });
    expect(text(el)).toContain("Car Cost Pilot ist nicht geladen.");
  });

  it("test_ab52 zeigt die gespeicherten Aufbewahrungswerte im Bereich Papierkorb", async () => {
    const { el } = await oeffnen({ bereich: "papierkorb" });
    expect(feld(el, "Papierkorb").value).toBe("30");
    expect(feld(el, "Protokoll").value).toBe("24");
  });
});

describe("Kategorien", () => {
  it("benennt eine Kategorie um und sendet die ganze Liste", async () => {
    const { el, aufrufe } = await oeffnen();
    const z = zeile(el, "Kat 3");
    expect(z).toBeTruthy();
    const eingabe = [...z.querySelectorAll("input[type=text], input:not([type])")][0];
    eingabe.value = "Technik";
    eingabe.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    eingabe.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(8);
    const s = sendungen(aufrufe, "auswahlliste_speichern");
    expect(s).toHaveLength(1);
    expect(s[0].liste).toBe("kategorien");
    expect(s[0].werte).toHaveLength(9);
    expect(s[0].werte.find((w) => w.schluessel === "wartung")).toMatchObject({ name: "Technik", aktiv: true });
    expect(s[0].werte.filter((w) => w.name !== "Technik" && w.name !== null).length).toBe(8);
  });

  it("ein leerer Name setzt den Standardnamen (null)", async () => {
    const { el, aufrufe } = await oeffnen();
    const eingabe = [...zeile(el, "Kat 3").querySelectorAll("input")][0];
    eingabe.value = "";
    eingabe.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(8);
    const w = sendungen(aufrufe, "auswahlliste_speichern")[0].werte.find((x) => x.schluessel === "wartung");
    expect(w.name).toBeNull();
  });

  it("blendet eine Kategorie aus und wieder ein", async () => {
    const { el, aufrufe } = await oeffnen();
    const sw = [...zeile(el, "Kat 3").querySelectorAll("[role=switch], input[type=checkbox]")][0];
    sw.click();
    await ruhe(8);
    const s = sendungen(aufrufe, "auswahlliste_speichern");
    expect(s[0].werte.find((w) => w.schluessel === "wartung").aktiv).toBe(false);
  });

  it("die letzte aktive Kategorie lässt sich nicht ausblenden", async () => {
    const auswahl = liste();
    auswahl.kategorien.forEach((k) => (k.aktiv = k.schluessel === "wartung"));
    const { el, aufrufe } = await oeffnen({ auswahl });
    const sw = [...zeile(el, "Kat 3").querySelectorAll("[role=switch], input[type=checkbox]")][0];
    expect(sw.disabled || sw.getAttribute("aria-disabled") === "true").toBe(true);
    sw.click();
    await ruhe(5);
    expect(sendungen(aufrufe, "auswahlliste_speichern")).toEqual([]);
  });

  it("verschiebt eine Kategorie mit den Pfeiltasten am Griff", async () => {
    const { el, aufrufe } = await oeffnen();
    pfeil(zeile(el, "Kat 3"), "ArrowUp");
    await ruhe(8);
    const reihenfolge = sendungen(aufrufe, "auswahlliste_speichern")[0].werte.map((w) => w.schluessel);
    expect(reihenfolge.slice(0, 3)).toEqual(["versicherung", "wartung", "behoerde"]);
    aufraeumen();
    const r2 = await oeffnen();
    pfeil(zeile(r2.el, "Kat 3"), "ArrowDown");
    await ruhe(8);
    expect(sendungen(r2.aufrufe, "auswahlliste_speichern")[0].werte.map((w) => w.schluessel).slice(2, 5)).toEqual(["pflege", "wartung", "leasing_miete"]);
  });

  it("das erste lässt sich nicht nach oben, das letzte nicht nach unten verschieben", async () => {
    const { el, aufrufe } = await oeffnen();
    pfeil(zeile(el, "Kat 1"), "ArrowUp");
    pfeil(zeile(el, "Kat 9"), "ArrowDown");
    await ruhe(4);
    expect(sendungen(aufrufe, "auswahlliste_speichern")).toEqual([]);
  });

  it("test_p9_die Farbtaste einer Zeile wählt die Kategorie für die Unterarten", async () => {
    const { el } = await oeffnen({ auswahl: liste({ unterarten: { pflege: ["Wäsche von Hand"] } }) });
    const wert = () => suche(el, "input").some((i) => i.value === "Wäsche von Hand");
    const wahl = () => inZeile(zeile(el, "Kat 4"), "Unterarten anzeigen");
    expect(wert()).toBe(false);
    wahl().click();
    await ruhe(4);
    expect(wahl().getAttribute("aria-pressed")).toBe("true");
    expect(wert()).toBe(true);
  });

  it("test_p9_ein langer Name bricht um und wird mit der Eingabetaste übernommen", async () => {
    const lang = "Versicherung und Schutzbrief für alle Fahrten";
    const auswahl = liste();
    auswahl.kategorien[0].name = lang;
    const { el, aufrufe } = await oeffnen({ auswahl });
    const feldLang = suche(el, "textarea").find((t) => t.value === lang);
    expect(feldLang).toBeTruthy();
    feldLang.focus();
    feldLang.value = `${lang} neu`;
    const taste = (key) => {
      const ereignis = new KeyboardEvent("keydown", { key, bubbles: true, composed: true, cancelable: true });
      feldLang.dispatchEvent(ereignis);
      return ereignis.defaultPrevented;
    };
    expect(taste("a")).toBe(false);
    expect(taste("Enter")).toBe(true);
    feldLang.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(8);
    expect(sendungen(aufrufe, "auswahlliste_speichern")[0].werte[0].name).toBe(`${lang} neu`);
  });

  it("Umbenennen ändert vorhandene Einträge: Hinweis ist sichtbar", async () => {
    const { el } = await oeffnen();
    expect(text(el)).toContain("Umbenennen ändert auch vorhandene Einträge.");
    expect(text(el)).toContain("Entfernen ändert vorhandene Einträge nicht.");
  });
});

describe("Unterarten, Kraftstoffsorten und Tags", () => {
  it("zeigt die Unterarten der gewählten Kategorie unter ihrem Namen", async () => {
    const { el } = await oeffnen();
    expect(text(el)).toContain("Unterarten von");
    zeile(el, "Kat 3").querySelector("button, [role=radio], a")?.click?.();
    await ruhe(4);
    expect(text(el)).toMatch(/Inspektion/);
  });

  it("fügt einen Tag hinzu und sendet die ganze Liste", async () => {
    const { el, aufrufe } = await oeffnen();
    setze(el, "Neuer Tag", "Winter");
    knopf(el, "Tag hinzufügen").click();
    await ruhe(8);
    const s = sendungen(aufrufe, "auswahlliste_speichern");
    expect(s).toHaveLength(1);
    expect(s[0]).toMatchObject({ liste: "tags", werte: ["Urlaub", "Arbeit", "Winter"] });
  });

  it.each([
    ["leerer Name", ""],
    ["nur Leerzeichen", "   "],
    ["doppelter Name", "Urlaub"],
    ["doppelt mit Randleerzeichen", " Urlaub "],
  ])("%s wird abgelehnt und nicht gesendet", async (_n, wert) => {
    const { el, aufrufe } = await oeffnen();
    setze(el, "Neuer Tag", wert);
    knopf(el, "Tag hinzufügen").click();
    await ruhe(5);
    expect(sendungen(aufrufe, "auswahlliste_speichern")).toEqual([]);
    expect(suche(el, '[aria-invalid="true"], [role=alert]').length).toBeGreaterThan(0);
  });

  it("ein Name über 60 Zeichen wird abgelehnt", async () => {
    const { el, aufrufe } = await oeffnen();
    setze(el, "Neuer Tag", "x".repeat(61));
    knopf(el, "Tag hinzufügen").click();
    await ruhe(5);
    expect(sendungen(aufrufe, "auswahlliste_speichern")).toEqual([]);
  });

  it("benennt einen Tag mit auswahlwert_umbenennen um und nennt die Zahl der geänderten Einträge", async () => {
    const { el, aufrufe } = await oeffnen({ antworten: { auswahlwert_umbenennen: { geaendert: 7 } } });
    const eingabe = [...zeile(el, "Arbeit").querySelectorAll("input")][0];
    eingabe.value = "Büro";
    eingabe.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(8);
    const s = sendungen(aufrufe, "auswahlwert_umbenennen");
    expect(s).toHaveLength(1);
    expect(s[0]).toEqual({ type: "car_cost_pilot/auswahlwert_umbenennen", liste: "tags", alt: "Arbeit", neu: "Büro" });
    expect(sendungen(aufrufe, "auswahlliste_speichern")).toEqual([]);
    expect(text(el)).toContain("7");
  });

  it("benennt eine Kraftstoffsorte mit der Kraftstoffart als Gruppe um", async () => {
    const { el, aufrufe } = await oeffnen();
    const eingabe = [...zeile(el, "Diesel").querySelectorAll("input")][0];
    eingabe.value = "Diesel B7";
    eingabe.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(8);
    expect(sendungen(aufrufe, "auswahlwert_umbenennen")[0]).toEqual({ type: "car_cost_pilot/auswahlwert_umbenennen", liste: "kraftstoffsorten", gruppe: "diesel", alt: "Diesel", neu: "Diesel B7" });
  });

  it("benennt eine Unterart mit der Kategorie als Gruppe um", async () => {
    const { el, aufrufe } = await oeffnen();
    const z = zeile(el, "Reifen");
    expect(z).toBeTruthy();
    const eingabe = [...z.querySelectorAll("input")][0];
    eingabe.value = "Räder";
    eingabe.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(8);
    expect(sendungen(aufrufe, "auswahlwert_umbenennen")[0]).toEqual({ type: "car_cost_pilot/auswahlwert_umbenennen", liste: "unterarten", gruppe: "wartung", alt: "Reifen", neu: "Räder" });
  });

  it("entfernt einen Tag und sendet die Liste ohne ihn", async () => {
    const { el, aufrufe } = await oeffnen();
    inZeile(zeile(el, "Urlaub"), "Entfernen").click();
    await ruhe(8);
    expect(sendungen(aufrufe, "auswahlliste_speichern")[0]).toMatchObject({ liste: "tags", werte: ["Arbeit"] });
  });

  it("entfernt die letzte Unterart; die gespeicherte leere Liste bleibt leer", async () => {
    const auswahl = liste({ unterarten: { wartung: ["Inspektion"] } });
    const { el, aufrufe } = await oeffnen({ auswahl });
    inZeile(zeile(el, "Inspektion"), "Entfernen").click();
    await ruhe(8);
    const s = sendungen(aufrufe, "auswahlliste_speichern")[0];
    expect(s.liste).toBe("unterarten");
    expect(s.werte.wartung).toEqual([]);
  });

  it("verschiebt Tags mit den Pfeiltasten; an den Grenzen wird nichts gesendet", async () => {
    const { el, aufrufe } = await oeffnen();
    pfeil(zeile(el, "Urlaub"), "ArrowUp");
    pfeil(zeile(el, "Arbeit"), "ArrowDown");
    await ruhe(4);
    expect(sendungen(aufrufe, "auswahlliste_speichern")).toEqual([]);
    pfeil(zeile(el, "Arbeit"), "ArrowUp");
    await ruhe(8);
    expect(sendungen(aufrufe, "auswahlliste_speichern")[0]).toMatchObject({ liste: "tags", werte: ["Arbeit", "Urlaub"] });
  });

  it("während des Speicherns ist der Bereich gesperrt", async () => {
    const spaet = aufschiebbar();
    const { el, aufrufe } = await oeffnen({ antworten: { auswahlliste_speichern: () => spaet.versprechen } });
    pfeil(zeile(el, "Arbeit"), "ArrowUp");
    await ruhe(4);
    const knoepfe = [...zeile(el, "Urlaub").querySelectorAll("button, input")];
    expect(knoepfe.every((b) => b.disabled || b.getAttribute("aria-disabled") === "true")).toBe(true);
    inZeile(zeile(el, "Urlaub"), "Entfernen").click();
    await ruhe(3);
    expect(sendungen(aufrufe, "auswahlliste_speichern")).toHaveLength(1);
    spaet.aufloesen({});
    await ruhe(8);
  });

  it("bei einem Fehler wird die Liste neu geladen und eine Meldung gezeigt", async () => {
    const { el, aufrufe } = await oeffnen({ antworten: { auswahlliste_speichern: wirfFehler("ungueltige_daten", "Servertext xyz") } });
    const vorher = sendungen(aufrufe, "auswahllisten").length;
    inZeile(zeile(el, "Urlaub"), "Entfernen").click();
    await ruhe(10);
    expect(sendungen(aufrufe, "auswahllisten").length).toBeGreaterThan(vorher);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(zeile(el, "Urlaub")).toBeTruthy();
  });

  it("ein Fehler beim Umbenennen lädt die Liste neu", async () => {
    const { el, aufrufe } = await oeffnen({ antworten: { auswahlwert_umbenennen: wirfFehler("ungueltige_daten", "Servertext xyz") } });
    const vorher = sendungen(aufrufe, "auswahllisten").length;
    const eingabe = [...zeile(el, "Arbeit").querySelectorAll("input")][0];
    eingabe.value = "Büro";
    eingabe.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(10);
    expect(sendungen(aufrufe, "auswahllisten").length).toBeGreaterThan(vorher);
  });
});

describe("Randfälle der Listenpflege", () => {
  it("ein Fehler wegen fehlender Berechtigung lädt die Rechte neu", async () => {
    const { el, aufrufe } = await oeffnen({ antworten: { auswahlliste_speichern: wirfFehler("unauthorized") } });
    const vorher = sendungen(aufrufe, "rechte").length;
    inZeile(zeile(el, "Urlaub"), "Entfernen").click();
    await ruhe(10);
    expect(sendungen(aufrufe, "rechte").length).toBeGreaterThan(vorher);
  });

  it("schlägt auch das erneute Laden fehl, bleibt eine Fehlermeldung stehen", async () => {
    let abrufe = 0;
    const { el } = await oeffnen({
      antworten: {
        auswahllisten: () => {
          abrufe += 1;
          if (abrufe > 1) throw Object.assign(new Error("weg"), { code: "unknown_error", message: "weg" });
          return liste();
        },
        auswahlliste_speichern: wirfFehler("ungueltige_daten", "Servertext xyz"),
      },
    });
    inZeile(zeile(el, "Urlaub"), "Entfernen").click();
    await ruhe(10);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(zeile(el, "Urlaub")).toBeTruthy();
  });

  it.each([
    ["ein vorhandener Name", "Urlaub"],
    ["ein leerer Name", ""],
  ])("Umbenennen auf %s wird abgelehnt und nicht gesendet", async (_n, wert) => {
    const { el, aufrufe } = await oeffnen();
    const eingabe = [...zeile(el, "Arbeit").querySelectorAll("input")][0];
    eingabe.value = wert;
    eingabe.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(8);
    expect(sendungen(aufrufe, "auswahlwert_umbenennen")).toEqual([]);
    expect(sendungen(aufrufe, "auswahlliste_speichern")).toEqual([]);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
  });

  it("Hinzufügen ohne Eingabe wird abgelehnt und nicht gesendet", async () => {
    const { el, aufrufe } = await oeffnen();
    knopf(el, "Tag hinzufügen").click();
    await ruhe(5);
    expect(sendungen(aufrufe, "auswahlliste_speichern")).toEqual([]);
    expect(suche(el, '[aria-invalid="true"], [role=alert]').length).toBeGreaterThan(0);
  });

  it("ein Tag lässt sich nach unten verschieben", async () => {
    const { el, aufrufe } = await oeffnen();
    pfeil(zeile(el, "Urlaub"), "ArrowDown");
    await ruhe(8);
    expect(sendungen(aufrufe, "auswahlliste_speichern")[0]).toMatchObject({ liste: "tags", werte: ["Arbeit", "Urlaub"] });
  });

  it("die Bereichsknöpfe wechseln den sichtbaren Bereich", async () => {
    const { el } = await oeffnen();
    const bereiche = suche(el, "nav button");
    expect(bereiche.length).toBeGreaterThan(1);
    for (const b of bereiche) {
      b.click();
      await ruhe(3);
      expect(b.getAttribute("aria-pressed")).toBe("true");
      expect(bereiche.filter((x) => x.getAttribute("aria-pressed") === "true")).toHaveLength(1);
    }
  });
});

describe("Aufbewahrung", () => {
  it("speichert beide Werte mit einstellungen_speichern", async () => {
    const { el, aufrufe } = await oeffnen({ bereich: "papierkorb" });
    setze(el, "Papierkorb", "60");
    setze(el, "Protokoll", "36");
    await ruhe(3);
    speichernAufbewahrung(el).click();
    await ruhe(8);
    const s = sendungen(aufrufe, "einstellungen_speichern");
    expect(s).toHaveLength(1);
    expect(s[0]).toMatchObject({ papierkorb_tage: 60, protokoll_monate: 36 });
  });

  it.each([
    ["Papierkorb", "0", false],
    ["Papierkorb", "1", true],
    ["Papierkorb", "3650", true],
    ["Papierkorb", "3651", false],
    ["Papierkorb", "abc", false],
    ["Protokoll", "0", false],
    ["Protokoll", "1", true],
    ["Protokoll", "120", true],
    ["Protokoll", "121", false],
    ["Protokoll", "", false],
  ])("%s = %s ist erlaubt: %s", async (name, wert, erlaubt) => {
    const { el, aufrufe } = await oeffnen({ bereich: "papierkorb" });
    setze(el, name, wert);
    await ruhe(3);
    speichernAufbewahrung(el).click();
    await ruhe(6);
    expect(sendungen(aufrufe, "einstellungen_speichern")).toHaveLength(erlaubt ? 1 : 0);
    if (!erlaubt) expect(suche(el, '[aria-invalid="true"]').length).toBeGreaterThan(0);
  });

  it("der Hinweis zum endgültigen Löschen erscheint nur beim Verkürzen", async () => {
    const { el } = await oeffnen({ bereich: "papierkorb" });
    expect(text(el)).not.toMatch(/nächsten täglichen Aufgabe/);
    setze(el, "Papierkorb", "60");
    await ruhe(3);
    expect(text(el)).not.toMatch(/nächsten täglichen Aufgabe/);
    setze(el, "Papierkorb", "10");
    await ruhe(3);
    expect(text(el)).toMatch(/nächsten täglichen Aufgabe.*endgültig gelöscht/s);
    setze(el, "Papierkorb", "30");
    setze(el, "Protokoll", "12");
    await ruhe(3);
    expect(text(el)).toMatch(/nächsten täglichen Aufgabe/);
  });

  it("ein Fehler beim Speichern zeigt eine Meldung und behält die Eingabe", async () => {
    const { el } = await oeffnen({ bereich: "papierkorb", antworten: { einstellungen_speichern: wirfFehler("nicht_bereit", "Servertext xyz") } });
    setze(el, "Papierkorb", "60");
    await ruhe(3);
    speichernAufbewahrung(el).click();
    await ruhe(8);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(feld(el, "Papierkorb").value).toBe("60");
  });
});

describe("Maskierung und Sprache", () => {
  it("Kategorienamen und Listenwerte erscheinen als Text", async () => {
    const auswahl = liste();
    auswahl.kategorien[2].name = SCHAD;
    auswahl.tags = [SCHAD];
    auswahl.unterarten.wartung = [SCHAD];
    auswahl.kraftstoffsorten.benzin = [SCHAD];
    const { el } = await oeffnen({ auswahl });
    expect(suche(el, "input, textarea").some((i) => i.value === SCHAD)).toBe(true);
    expect(alleElemente(el).filter((e) => ["img", "script"].includes(e.localName))).toEqual([]);
    expect(window.__ausgefuehrt).toBeUndefined();
  });

  it("die Ansicht ist auch auf Englisch vollständig", async () => {
    const { el } = await rahmen({
      route: adr("verwaltung"),
      antworten: { auswahllisten: liste(), einstellungen: { papierkorb_tage: 30, protokoll_monate: 24, sync: {} } },
      hass: { language: "en" },
    });
    expect(text(el)).toContain("Settings");
    expect(text(el)).not.toContain("Kategorien");
  });
});

describe("Darstellung: Fehler beim Speichern der Standardwerte", () => {
  it("test_p21_geaenderte_waehrung_wird_mit_dem_land_gesendet", async () => {
    const { el, aufrufe } = await oeffnen();
    suche(el, "nav button").find((b) => b.textContent.trim() === "Darstellung").click();
    await ruhe(10);
    const waehrung = suche(el, "ccp-auswahlfeld").find((f) => f.beschriftung === "Standardwährung");
    waehrung.dispatchEvent(new CustomEvent("ccp-geaendert", { detail: { wert: "CHF" } }));
    await ruhe(4);
    suche(el, "button").find((b) => b.textContent.trim() === "Speichern").click();
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "einstellungen_speichern")[0].standard_waehrung).toBe("CHF");
    expect(text(el)).toContain("Gespeichert");
  });

  it("test_p21_fehler_beim_speichern_wird_gemeldet_und_die_wahl_bleibt", async () => {
    const { el, aufrufe } = await oeffnen({ antworten: { einstellungen_speichern: () => wirfFehler("nicht_berechtigt", "x") } });
    suche(el, "nav button").find((b) => b.textContent.trim() === "Darstellung").click();
    await ruhe(10);
    suche(el, "button").find((b) => b.textContent.trim() === "Speichern").click();
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "einstellungen_speichern")).toHaveLength(1);
    expect(suche(el, "[role=alert]").map((m) => m.textContent.trim()).join(" ")).not.toBe("");
    expect(text(el)).not.toContain("Gespeichert");
  });
});
