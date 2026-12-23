// AP7c Abnahme-Runde: Regressionstests AB-31 bis AB-52. Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { alleElemente, aufraeumen, aufrufeVon, RECHTE, ruhe, setzeRoute, suche, text, wirfFehler } from "./hilfen.js";
import { benziner, feld, fehlertext, fuelle, knopf, istGewaehlt, schalter, setze, uhr, uhrZurueck } from "./hilfen-erfassung.js";
import { adr, rahmen, sende, vorbereiten } from "./hilfen-ap7b.js";
import { AUSWAHL_KOSTEN, kostenAntwort, offen } from "./hilfen-kosten.js";
import { antwortenDetail, detail, ELEKTRISCH, HYBRID, kachel, kennzahlen, restwert, vergleich } from "./hilfen-fahrzeuge.js";
import "../../custom_components/car_cost_pilot/frontend/bausteine/auswahlfeld.js";
import { eingabe, feld as auswahlfeld, LAENDER, liste, optionen, tippe } from "./hilfen-ap7c-b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const alle = (liste_) => ({ eintraege: liste_ });
/** Fahrzeugantwort wie der Server, aber mit allen Fahrzeugen samt Besitzdaten. */
const alleFahrzeuge = (fahrzeuge) => ({ fahrzeuge: () => alle(fahrzeuge) });
const knoepfe = (el) => suche(el, "button");
const nameVon = (b) => b.textContent.replace(/\s+/g, " ").trim();
const mitName = (el, name) => knoepfe(el).find((b) => nameVon(b) === name);
const schliessen = (el) => {
  const dialog = suche(el, "ccp-dialog").at(-1);
  const x = suche(dialog, "button").find((b) => b.getAttribute("aria-label") === "Schließen");
  expect(x, "Schließen-Knopf").toBeTruthy();
  x.click();
};
const stile = (el) => {
  const teile = [];
  for (const e of alleElemente(el)) {
    if (e.tagName === "STYLE") teile.push(e.textContent);
    for (const s of e.adoptedStyleSheets ?? []) for (const r of s.cssRules) teile.push(r.cssText);
  }
  return teile.join("\n");
};

describe("AB-31 Auswahllisten als Overlay", () => {
  it("test_ab31 Hineinklicken zeigt alle Einträge, Tippen filtert", async () => {
    const el = await auswahlfeld({ art: "auswahl", eintraege: LAENDER.slice(0, 3), wert: "" });
    const e = eingabe(el);
    e.focus();
    e.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, composed: true }));
    e.click();
    await ruhe(4);
    expect(e.getAttribute("aria-expanded")).toBe("true");
    expect(optionen(el)).toHaveLength(3);
    await tippe(el, "Öst");
    expect(optionen(el).length).toBe(1);
  });

  it("test_ab31 die Liste liegt über dem Inhalt und verschiebt nichts", async () => {
    const el = await auswahlfeld({ art: "auswahl", eintraege: LAENDER.slice(0, 3), wert: "" });
    eingabe(el).focus();
    eingabe(el).click();
    await ruhe(4);
    const l = liste(el);
    expect(l).toBeTruthy();
    const regeln = stile(el).split("}").filter((r) => {
      const wahl = r.split("{")[0].trim();
      if (!wahl) return false;
      try {
        return l.matches(wahl);
      } catch {
        return false;
      }
    });
    const eigen = `${l.getAttribute("style") ?? ""} ${regeln.join(" ")}`;
    expect(eigen).toMatch(/position:\s*(absolute|fixed)/);
  });

  it("test_ab31 Kategorie im Kostenformular öffnet die Liste beim Hineinklicken", async () => {
    const { el } = await rahmen({
      route: adr("kosten"),
      rechte: RECHTE.beides,
      antworten: { kostenposten: kostenAntwort([]), auswahllisten: AUSWAHL_KOSTEN },
      warteAuf: "Neuer Kostenposten",
    });
    knopf(el, "Neuer Kostenposten").click();
    await ruhe(6);
    const f = suche(el, "ccp-auswahlfeld").find((x) => `${x.beschriftung}`.includes("Kategorie") && eingabe(x));
    expect(f, "Auswahlfeld Kategorie").toBeTruthy();
    eingabe(f).focus();
    eingabe(f).click();
    await ruhe(4);
    expect(eingabe(f).getAttribute("aria-expanded")).toBe("true");
    expect(optionen(f).length).toBeGreaterThan(1);
  });
});

describe("AB-32 / AB-45 Umschalter und Diagramm", () => {
  const paare = [
    ["Je km", "Gesamt"],
    ["Mit Wertverlust", "Ohne Wertverlust"],
  ];

  it.each(paare)("test_ab32 nur einer der Knöpfe %s / %s ist aktiv", async (a, b) => {
    const { el } = await detail();
    const ka = mitName(el, a);
    const kb = mitName(el, b);
    expect(ka, a).toBeTruthy();
    expect(kb, b).toBeTruthy();
    expect(Number(istGewaehlt(ka)) + Number(istGewaehlt(kb))).toBe(1);
    (istGewaehlt(ka) ? kb : ka).click();
    await ruhe(6);
    expect(Number(istGewaehlt(mitName(el, a))) + Number(istGewaehlt(mitName(el, b)))).toBe(1);
  });

  it("test_ab32 Standard ist ein beschriftetes Balkendiagramm, die Tabelle kommt mit „Als Tabelle“", async () => {
    const { el } = await detail();
    let abschnitt = suche(el, "button").find((k) => nameVon(k) === "Als Tabelle");
    expect(abschnitt, "Schaltfläche „Als Tabelle“").toBeTruthy();
    const hoch = (k) => k.parentElement ?? k.getRootNode().host ?? null;
    while (abschnitt && !text(abschnitt).includes("Versicherung")) abschnitt = hoch(abschnitt);
    expect(abschnitt, "Abschnitt mit dem Diagramm").toBeTruthy();
    expect(alleElemente(abschnitt).some((e) => e.style?.width), "Balken").toBe(true);
    expect(suche(abschnitt, "table")).toHaveLength(0);
    const t = text(abschnitt);
    expect(t).toContain("Versicherung");
    expect(t).toMatch(/€|ct/);
    knopf(abschnitt, "Als Tabelle").click();
    await ruhe(6);
    expect(suche(suche(el, "ccp-dialog").at(-1), "table").length).toBeGreaterThan(0);
  });

  it("test_ab45 die Umschalter heißen „Mit Wertverlust“ und „Ohne Wertverlust“, nicht „Ohne“", async () => {
    const { el } = await detail();
    expect(mitName(el, "Mit Wertverlust")).toBeTruthy();
    expect(mitName(el, "Ohne Wertverlust")).toBeTruthy();
    expect(mitName(el, "Ohne")).toBeUndefined();
  });
});

describe("AB-33 / AB-46 Dialog Wertverlust", () => {
  const eintraege = Array.from({ length: 9 }, (_, i) => restwert(i + 1, `2026-0${i + 1}-01`, 2300000 - i * 50000));

  it("test_ab33 kein „true“ im Dialog Details und im Dialog Wert eintragen", async () => {
    const { el } = await detail({ antworten: { restwerte: alle(eintraege) } });
    knopf(el, "Details").click();
    await ruhe(8);
    expect(text(suche(el, "ccp-dialog").at(-1))).not.toMatch(/\btrue\b/);
    knopf(el, "Wert eintragen").click();
    await ruhe(8);
    expect(text(suche(el, "ccp-dialog").at(-1))).not.toMatch(/\btrue\b/);
  });

  it("test_ab46 der Dialog zeigt höchstens 6 Zeilen und scrollt darunter", async () => {
    const { el } = await detail({ antworten: { restwerte: alle(eintraege) } });
    knopf(el, "Details").click();
    await ruhe(8);
    const dialog = suche(el, "ccp-dialog").at(-1);
    const zeilen = suche(dialog, "tr").filter((z) => z.querySelector("td"));
    expect(zeilen.length).toBe(9);
    const s = stile(el) + zeilen.map((z) => z.closest("[style]")?.getAttribute("style") ?? "").join(" ");
    expect(s).toMatch(/max-height/);
    expect(s).toMatch(/overflow(-y)?:\s*(auto|scroll)/);
  });

  it("test_ab46 beim Eintragen eines Wertes gibt es kein Feld Kilometerstand", async () => {
    const { el } = await detail();
    knopf(el, "Wert eintragen").click();
    await ruhe(8);
    expect(feld(el, "Wert")).toBeTruthy();
    expect(feld(el, "Datum")).toBeTruthy();
    expect(feld(el, "Kilometerstand")).toBeFalsy();
  });
});

describe("AB-34 / AB-35 Offene Posten", () => {
  const zustand = (n) => {
    let offene = Array.from({ length: n }, (_, i) => offen(i + 1));
    return {
      kostenposten: (nachricht) => ({ eintraege: nachricht.status === "offen" ? offene : [] }),
      posten_bestaetigen: (nachricht) => {
        offene = offene.filter((p) => p.id !== nachricht.eintrag_id);
        return {};
      },
    };
  };
  const offenKnopf = (el) => suche(el, "button, a").find((b) => !b.closest("nav") && b.textContent.includes("Offene Posten ("));

  it("test_ab35 Zähler und Punkt verschwinden sofort nach dem Bestätigen", async () => {
    const { el } = await rahmen({ route: adr("offen"), rechte: RECHTE.beides, antworten: zustand(1), warteAuf: "Prüfen und buchen" });
    knopf(el, "Prüfen und buchen").click();
    await ruhe(8);
    knopf(el, "Buchen").click();
    await ruhe(12);
    expect(text(el)).not.toContain("Offene Posten vorhanden");
    expect(offenKnopf(el)?.textContent ?? "").not.toMatch(/\(1\)/);
  });

  it("test_ab35 bei zwei offenen Posten zeigt die Schaltfläche danach (1)", async () => {
    const { el } = await rahmen({ route: adr("kosten"), rechte: RECHTE.beides, antworten: zustand(2), warteAuf: "Offene Posten" });
    await ruhe(8);
    expect(offenKnopf(el)?.textContent).toContain("(2)");
    setzeRoute(el, "offen");
    await ruhe(8);
    knopf(el, "Prüfen und buchen").click();
    await ruhe(8);
    knopf(el, "Buchen").click();
    await ruhe(12);
    setzeRoute(el, "kosten");
    await ruhe(12);
    expect(offenKnopf(el)?.textContent).toContain("(1)");
  });

  it("test_ab34 Eingabefelder in „Prüfen und buchen“ sind dieselben Elemente wie im Formular", async () => {
    const { el } = await rahmen({ route: adr("offen"), rechte: RECHTE.beides, antworten: zustand(1), warteAuf: "Prüfen und buchen" });
    knopf(el, "Prüfen und buchen").click();
    await ruhe(8);
    const dialog = suche(el, "ccp-dialog").at(-1);
    const steuer = suche(dialog, "input, select, textarea").filter((c) => c.type !== "hidden");
    expect(steuer.length).toBeGreaterThan(0);
    for (const c of steuer) {
      expect(c.closest("label") || c.labels?.length || c.getAttribute("aria-label"), "beschriftet").toBeTruthy();
      expect(c.type).not.toBe("");
    }
    const ref = await rahmen({ route: adr("kosten"), rechte: RECHTE.beides, antworten: { kostenposten: kostenAntwort([]), auswahllisten: AUSWAHL_KOSTEN }, warteAuf: "Neuer Kostenposten" });
    knopf(ref.el, "Neuer Kostenposten").click();
    await ruhe(6);
    const refArten = new Set(suche(suche(ref.el, "ccp-dialog").at(-1), "input, select, textarea").map((c) => c.tagName));
    for (const c of steuer) expect(refArten.has(c.tagName), `Elementart ${c.tagName}`).toBe(true);
  });
});

describe("AB-36 Foto-Fehler", () => {
  async function maske() {
    const r = await rahmen({
      route: adr("verwaltung/fahrzeuge"),
      rechte: RECHTE.admin,
      antworten: {
        fahrzeug_speichern: { id: "neu" },
        fahrzeugbild_speichern: wirfFehler("ungueltige_daten", "metadaten"),
      },
    });
    await ruhe(8);
    const zeile = suche(r.el, "tbody tr, button, a, [role=button]").find((e) => e.textContent.includes("Testwagen 1"));
    zeile.click();
    await ruhe(8);
    return r;
  }
  async function waehleFoto(el) {
    const eingabeDatei = suche(el, "input[type=file]")[0];
    expect(eingabeDatei, "Dateiauswahl").toBeTruthy();
    const datei = new File([new Uint8Array([1, 2, 3])], "foto.jpg", { type: "image/jpeg" });
    Object.defineProperty(eingabeDatei, "files", { value: [datei], configurable: true });
    sende(eingabeDatei, "change");
    await ruhe(10);
  }
  const MELDUNG = "Das Foto enthält noch Metadaten.";

  it("test_ab36 der Fehler verschwindet beim Schließen des Dialogs", async () => {
    vi.stubGlobal("createImageBitmap", vi.fn(async () => ({ width: 400, height: 300, close() {} })));
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({ fillRect() {}, drawImage() {}, set fillStyle(_w) {} });
    vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((fertig, typ) => fertig(new Blob([new Uint8Array(1024)], { type: typ })));
    vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockImplementation((typ) => `data:${typ};base64,AAAA`);
    const { el } = await maske();
    await waehleFoto(el);
    knopf(el, "Speichern").click();
    await ruhe(12);
    if (!text(el).includes(MELDUNG)) return expect(text(el)).toContain(MELDUNG);
    schliessen(el);
    await ruhe(8);
    const zeile = suche(el, "tbody tr, button, a, [role=button]").find((e) => e.textContent.includes("Testwagen 1"));
    zeile.click();
    await ruhe(8);
    expect(text(el)).not.toContain(MELDUNG);
  });
});

describe("AB-37 Fahrzeug ohne Daten", () => {
  const LEER = "Für dieses Fahrzeug wurden noch keine Daten erfasst";
  const leer = kennzahlen("f1", {
    km: { km_beginn: 0, km_aktuell: 0, gefahren: 0, fahrleistung_tag: null, fahrleistung_monat: null, fahrleistung_jahr: null, prognose_ende: null },
  });
  it("test_ab37 jeder Bereich nennt, dass noch keine Daten erfasst wurden", async () => {
    const { el } = await detail({
      antworten: {
        verlauf: alle([]),
        kalenderjahre: alle([]),
        restwerte: alle([]),
        tankungen: alle([]),
        kennzahlen: { ...leer, kosten: { ...leer.kosten, je_km: { gesamt: null, gesamt_ohne_wertverlust: null }, gesamt_cent: 0, gesamt_ohne_wertverlust_cent: 0, kategorien: {} } },
      },
    });
    await ruhe(8);
    expect(text(el)).toContain(LEER);
    expect(text(el)).not.toContain("konnte nicht geladen werden");
  });

  it("test_ab37 echte Ladefehler zeigen weiter die Fehlermeldung", async () => {
    const { el } = await detail({ antworten: { verlauf: wirfFehler("nicht_bereit", "x"), kalenderjahre: wirfFehler("nicht_bereit", "x") } });
    await ruhe(8);
    expect(text(el)).toContain("Dieser Bereich konnte nicht geladen werden.");
  });
});

describe("AB-38 Darstellung Hell", () => {
  it("test_ab38 Hell setzt die helle Darstellung für die ganze Seite", async () => {
    window.localStorage.clear();
    const { el } = await rahmen({ route: adr("verwaltung/darstellung"), rechte: RECHTE.admin });
    await ruhe(6);
    const hell = mitName(el, "Hell");
    expect(hell).toBeTruthy();
    hell.click();
    await ruhe(8);
    const host = suche(el, "car-cost-pilot-panel")[0] ?? el;
    const wirt = [el, host, document.documentElement, document.body];
    const gesetzt = wirt.some(
      (e) => ["hell", "light"].includes((e.getAttribute?.("data-theme") ?? e.getAttribute?.("data-darstellung") ?? "").toLowerCase()) || e.classList?.contains("hell") || e.classList?.contains("light"),
    );
    expect(gesetzt || /color-scheme:\s*light/.test(stile(el))).toBe(true);
  });
});

describe("AB-39 aktiv oder inaktiv nach geplantem Ende", () => {
  const stromer = () => benziner(1, { name: "Stromer" }, { ende: "2028-09-30", ende_geplant: 1 });
  const altwagen = () => benziner(2, { name: "Altwagen" }, { ende: "2025-06-30", ende_geplant: 0 });
  const liste_ = () => [stromer(), altwagen()];
  const namen = (el) => suche(el, "button[aria-pressed], option").map((b) => b.textContent).join(" ");

  it("test_ab39 Übersicht: Stromer aktiv, Altwagen erst mit „Inaktive Fahrzeuge anzeigen“", async () => {
    const { el } = await kachel({ fahrzeuge: liste_(), antworten: alleFahrzeuge(liste_()), vergleichAntwort: vergleich([kennzahlen("f1"), kennzahlen("f2")]) });
    await ruhe(8);
    expect(text(el)).toContain("Stromer");
    expect(text(el)).not.toContain("Altwagen");
    schalter(el, "Inaktive Fahrzeuge anzeigen").click();
    await ruhe(10);
    const t = text(el).replace("Inaktive Fahrzeuge anzeigen", "");
    expect(t).toContain("Altwagen");
    expect(t.indexOf("Inaktive Fahrzeuge")).toBeLessThan(t.indexOf("Altwagen"));
    expect(t.indexOf("Inaktive Fahrzeuge")).toBeGreaterThan(t.indexOf("Stromer"));
  });

  it.each(["tankungen", "kosten", "tanken"])("test_ab39 %s: Stromer wählbar, Altwagen nicht", async (route) => {
    const { el } = await rahmen({ route: adr(route), rechte: RECHTE.beides, fahrzeuge: liste_(), antworten: alleFahrzeuge(liste_()) });
    await ruhe(8);
    expect(namen(el)).toContain("Stromer");
    expect(namen(el)).not.toContain("Altwagen");
  });

  it("test_ab39 Einstellungen: nur der Altwagen ist als inaktiv gekennzeichnet", async () => {
    const { el } = await rahmen({ route: adr("verwaltung/fahrzeuge"), rechte: RECHTE.admin, fahrzeuge: liste_(), antworten: alleFahrzeuge(liste_()) });
    await ruhe(8);
    const zeile = (n) => suche(el, "tbody tr, li, article").find((e) => e.textContent.includes(n));
    expect(zeile("Stromer")).toBeTruthy();
    expect(zeile("Altwagen")).toBeTruthy();
    expect(zeile("Stromer").textContent.toLowerCase()).not.toContain("inaktiv");
    expect(zeile("Altwagen").textContent.toLowerCase()).toContain("inaktiv");
  });
});

describe("AB-40 / AB-41 Erfassen nach Antriebsart", () => {
  const tanken = async (f) => {
    const r = await rahmen({ route: adr("tanken"), rechte: RECHTE.erfassen, fahrzeuge: [f], warteAuf: "Testwagen 1" });
    await ruhe(10);
    return r;
  };

  it("test_ab40 Plug-in-Hybrid bietet Tankung und Ladevorgang", async () => {
    const { el } = await tanken(benziner(1, HYBRID));
    expect(text(el)).toContain("Tankung");
    expect(text(el)).toContain("Ladevorgang");
  });

  it("test_ab40 Plug-in-Hybrid: Ladevorgang wählen zeigt kWh-Hinweis, Tankung wählen das Formular", async () => {
    const { el } = await tanken(benziner(1, HYBRID));
    const art = (n) => suche(el, "button").find((b) => b.textContent.trim() === n);
    art("Ladevorgang").click();
    await ruhe(10);
    expect(art("Ladevorgang").getAttribute("aria-pressed")).toBe("true");
    expect(text(el)).toContain("kWh");
    art("Tankung").click();
    await ruhe(10);
    expect(art("Tankung").getAttribute("aria-pressed")).toBe("true");
    expect(art("Ladevorgang").getAttribute("aria-pressed")).toBe("false");
  });

  it("test_ab40 Hybrid ohne Stecker bietet keinen Ladevorgang", async () => {
    const { el } = await tanken(benziner(1, { antrieb: "hev", kraftstoffart: "benzin", akku_netto_wh: null }));
    expect(text(el)).toContain("Tankung");
    expect(text(el)).not.toContain("Ladevorgang");
  });

  it("test_ab41 Elektro: kWh statt L", async () => {
    const { el } = await tanken(benziner(1, ELEKTRISCH));
    expect(text(el)).toContain("kWh");
    expect(text(el)).not.toMatch(/\bL\b/);
  });

  it.each(["cng"])("test_ab41 %s: kg statt L", async (art) => {
    const { el } = await tanken(benziner(1, { antrieb: "verbrenner", kraftstoffart: art }));
    expect(text(el)).toMatch(/\bkg\b/);
    expect(text(el)).not.toMatch(/\bL\b/);
  });

  it("test_ab41 flüssige Kraftstoffe: L", async () => {
    const { el } = await tanken(benziner(1));
    expect(text(el)).toMatch(/\bL\b/);
  });
});

describe("AB-42 Punkt nur an „Offene Posten“", () => {
  it("test_ab42 der Reiter „Kosten“ trägt keinen Punkt", async () => {
    const { el } = await rahmen({
      route: adr("kosten"),
      rechte: RECHTE.beides,
      antworten: { kostenposten: (n) => ({ eintraege: n.status === "offen" ? [offen(1), offen(2)] : [] }) },
      warteAuf: "Offene Posten",
    });
    const nav = suche(el, "nav a").map((a) => a.textContent + (a.getAttribute("aria-label") ?? ""));
    for (const t of nav) expect(t).not.toContain("Offene Posten vorhanden");
    const kn = suche(el, "button, a").find((b) => !b.closest("nav") && b.textContent.includes("Offene Posten ("));
    expect(kn.textContent).toContain("Offene Posten vorhanden");
  });
});

describe("AB-43 Antriebsart auf der Kachel", () => {
  it.each([
    ["Benzin", {}, "Benzin"],
    ["Diesel", { kraftstoffart: "diesel" }, "Diesel"],
    ["Elektro", ELEKTRISCH, "Elektro"],
    ["Plug-in-Hybrid", HYBRID, "Plug-in-Hybrid"],
    ["Benzin PHEV", HYBRID, "Benzin PHEV"],
    ["Diesel PHEV", { ...HYBRID, kraftstoffart: "diesel" }, "Diesel PHEV"],
  ])("test_ab43 %s", async (_n, extra, erwartet) => {
    const { el } = await kachel({ fahrzeuge: [benziner(1, extra)] });
    expect(text(el)).toContain(erwartet);
    expect(text(el)).not.toContain("Verbrenner");
  });
});

describe("AB-44 Popup statt Reiterwechsel", () => {
  it.each(["Kosten", "Energie"])("test_ab44 „%s“ öffnet ein Popup und wechselt nicht die Adresse", async (name) => {
    const { el } = await detail();
    const a = suche(el, "a, button").filter((b) => !b.closest("nav")).find((b) => nameVon(b) === name);
    expect(a, name).toBeTruthy();
    a.click();
    await ruhe(10);
    expect(window.location.pathname).not.toMatch(/\/(kosten|tankungen)\//);
    expect(suche(el, "dialog[open]").length).toBeGreaterThan(0);
  });
});

describe("AB-47 / AB-48 Kilometerstand und Verbrauch", () => {
  const nachbarn = { tankungen: alle([{ ...tankungsZeile(1, 1000) }, { ...tankungsZeile(2, 2000) }]) };
  function tankungsZeile(nr, km) {
    return { id: `t${nr}`, fahrzeug_id: "f1", zeitpunkt: `2026-10-0${nr}T10:00:00+01:00`, km, menge_ml: 40000, betrag_cent: 7000, voll: 1 };
  }
  const maske = () => rahmen({ route: adr("tanken"), rechte: RECHTE.erfassen, antworten: nachbarn, warteAuf: "Kilometerstand" });

  it("test_ab47 die Meldung nennt den Kilometerstand der letzten Tankung", async () => {
    const { el } = await maske();
    fuelle(el, { km: "1500", liter: "40", preis: "70" });
    await ruhe(8);
    knopf(el, "Speichern")?.click();
    await ruhe(8);
    const meldung = text(el);
    expect(meldung).toContain("Kilometerstand liegt unter dem der vorherigen Tankung");
    expect(meldung).toMatch(/2\.?000/);
  });

  it("test_ab48 unter dem Bordcomputer steht der errechnete reale Verbrauch", async () => {
    const { el } = await maske();
    fuelle(el, { km: "2500", liter: "40", preis: "70" });
    setze(el, "Bordcomputer", "7,5");
    await ruhe(8);
    expect(text(el)).toMatch(/8,0/);
  });

  it("test_ab48 ohne Grundlage erscheint kein Hinweis", async () => {
    const { el } = await rahmen({ route: adr("tanken"), rechte: RECHTE.erfassen, warteAuf: "Kilometerstand" });
    fuelle(el, { km: "2500", liter: "40", preis: "70" });
    setze(el, "Bordcomputer", "7,5");
    await ruhe(8);
    expect(text(el)).not.toMatch(/realer? Verbrauch/i);
  });
});

describe("AB-49 inaktive Fahrzeuge in der Erfassung", () => {
  const f = () => [benziner(1), benziner(2), benziner(3, {}, { ende: "2025-06-30", ende_geplant: 0 })];
  it.each(["tanken", "kosten"])("test_ab49 %s bietet das inaktive Fahrzeug nicht an", async (route) => {
    const { el } = await rahmen({ route: adr(route), rechte: RECHTE.beides, fahrzeuge: f(), antworten: alleFahrzeuge(f()) });
    await ruhe(8);
    if (route === "kosten") {
      knopf(el, "Neuer Kostenposten").click();
      await ruhe(6);
    }
    const t = suche(el, "button[aria-pressed], option").map((b) => b.textContent).join(" ");
    expect(t).toContain("Testwagen 1");
    expect(t).not.toContain("Testwagen 3");
  });
});

describe("AB-50 Schließen mit dem x", () => {
  const neuesFahrzeug = async () => {
    const r = await rahmen({ route: adr("verwaltung/fahrzeuge"), rechte: RECHTE.admin });
    await ruhe(8);
    knopf(r.el, "Neues Fahrzeug").click();
    await ruhe(8);
    setze(r.el, "Name", "Probewagen");
    await ruhe(4);
    return r;
  };

  it("test_ab50 das x schließt trotz Änderungen ohne Nachfrage", async () => {
    const r = await neuesFahrzeug();
    schliessen(r.el);
    await ruhe(8);
    expect(text(r.el)).not.toContain("Änderungen verwerfen?");
    expect(suche(r.el, "ccp-dialog").length).toBe(0);
  });

  it("test_ab50 Abbrechen fragt bei Änderungen weiter, Weiter bearbeiten behält, Verwerfen schließt", async () => {
    const r = await neuesFahrzeug();
    mitName(r.el, "Abbrechen").click();
    await ruhe(6);
    expect(text(r.el)).toContain("Änderungen verwerfen?");
    mitName(r.el, "Weiter bearbeiten").click();
    await ruhe(6);
    expect(suche(r.el, "ccp-dialog").length).toBe(1);
    expect(feld(r.el, "Name").value).toBe("Probewagen");
    mitName(r.el, "Abbrechen").click();
    await ruhe(6);
    mitName(r.el, "Verwerfen").click();
    await ruhe(6);
    expect(suche(r.el, "ccp-dialog").length).toBe(0);
  });
});

describe("AB-51 Fahrzeuge aktiv oder inaktiv schalten", () => {
  const BESITZ = { id: "b1", art: "kauf", bezugsweg: "markt", beginn: "2024-02-01", km_beginn: 10, kaufpreis_cent: 2000000 };

  it("test_ab51 aktiv oder inaktiv ergibt sich aus dem Ende des Besitzes: Besitz bearbeiten mit Ende in der Vergangenheit", async () => {
    const { el, aufrufe } = await rahmen({
      route: adr("verwaltung/fahrzeuge"),
      rechte: RECHTE.admin,
      fahrzeuge: [{ ...benziner(1), besitz: BESITZ }],
      antworten: { besitz_speichern: { id: "b1" }, fahrzeug_speichern: { id: "f1" } },
    });
    await ruhe(8);
    suche(el, "tbody tr, button, a, [role=button]").find((e) => e.textContent.includes("Testwagen 1")).click();
    await ruhe(8);
    mitName(el, "Besitz bearbeiten").click();
    await ruhe(8);
    setze(el, "Ende", "2026-06-30");
    await ruhe(4);
    knopf(el, "Übernehmen").click();
    await ruhe(8);
    knopf(el, "Speichern").click();
    await ruhe(10);
    const s = aufrufeVon(aufrufe, "besitz_speichern");
    expect(s).toHaveLength(1);
    expect(s[0].werte).toMatchObject({ ende: "2026-06-30" });
  });
});

describe("AB-52 Reiterfolge der Einstellungen", () => {
  it("test_ab52 „Über“ steht vor „Protokoll“, Aufbewahrung gehört zu „Papierkorb“", async () => {
    const { el } = await rahmen({ route: adr("verwaltung"), rechte: RECHTE.admin });
    await ruhe(8);
    const reiter = suche(el, "a, button, [role=tab]").map(nameVon);
    const pos = (n) => reiter.indexOf(n);
    expect(pos("Über")).toBeGreaterThanOrEqual(0);
    expect(pos("Protokoll")).toBeGreaterThanOrEqual(0);
    expect(pos("Über")).toBeLessThan(pos("Protokoll"));
    expect(reiter).not.toContain("Aufbewahrung");
    const r = await rahmen({ route: adr("verwaltung/papierkorb"), rechte: RECHTE.admin });
    await ruhe(8);
    expect(text(r.el)).toContain("Aufbewahrung");
  });
});

void [aufrufeVon, fehlertext, sende, antwortenDetail];
