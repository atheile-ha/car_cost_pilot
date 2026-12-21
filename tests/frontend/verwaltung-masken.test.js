// Masken der Verwaltung (AP7c Teil E, Pflichtprüfung 28). Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, ruhe, suche, text, wirfFehler } from "./hilfen.js";
import { benziner, feld, fehlertext, knopf, schalter, setze, uhr, uhrZurueck, umschalten, waehle } from "./hilfen-erfassung.js";
import { adr, rahmen, sende, setzeSteuer, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  aufraeumen();
  uhrZurueck();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const BEREICHE = ["fahrzeuge", "regeln", "papierkorb", "berechtigungen", "protokoll"];
const BILD = "data:image/jpeg;base64,AAAA";

async function verwaltung(bereich, optionen = {}) {
  const r = await rahmen({ route: adr(`verwaltung/${bereich}`), rechte: RECHTE.admin, ...optionen });
  await ruhe(8);
  return r;
}

/** Klickt die Zeile oder Schaltfläche, deren Text `inhalt` enthält. */
async function oeffneZeile(el, inhalt) {
  const treffer = suche(el, "tbody tr, button, a, [role=button], summary").filter((e) => e.textContent.includes(inhalt));
  expect(treffer.length, `Zeile „${inhalt}“`).toBeGreaterThan(0);
  treffer[0].click();
  await ruhe(8);
}

async function druecke(el, name) {
  const b = knopf(el, name);
  expect(b, `Schaltfläche „${name}“`).toBeTruthy();
  b.click();
  await ruhe(8);
}

/** Wählt in Auswahlliste, Kombinationsfeld oder Knopfgruppe. */
async function nimm(el, name, wahl) {
  const f = feld(el, name);
  if (f?.tagName === "SELECT") {
    const option = [...f.options].find((o) => o.textContent.trim() === wahl);
    expect(option, `Eintrag „${wahl}“`).toBeTruthy();
    setzeSteuer(f, option.value);
  } else if (f && f.type !== "radio") {
    waehle(el, name, wahl);
  } else {
    knopf(el, wahl).click();
  }
  await ruhe(6);
}

const haken = (el) => suche(el, "button, input[type=checkbox]");

describe("Bereichsleiste und Rechte", () => {
  it("test_p28 die Bereichsleiste nennt alle Bereiche", async () => {
    const { el } = await verwaltung("fahrzeuge");
    const t = text(el);
    for (const name of ["Fahrzeuge", "Regeln", "Papierkorb", "Berechtigungen", "Protokoll"]) expect(t).toContain(name);
    expect(knopf(el, "Neues Fahrzeug")).toBeTruthy();
  });

  it.each(BEREICHE)("test_p28 ohne Admin führt die Adresse %s auf „Kein Zugriff“", async (bereich) => {
    const { el, aufrufe } = await verwaltung(bereich, { rechte: RECHTE.beides });
    expect(text(el)).toContain("Kein Zugriff");
    for (const befehl of ["papierkorb", "berechtigungen", "protokoll"]) expect(aufrufeVon(aufrufe, befehl)).toHaveLength(0);
  });
});

describe("Fahrzeugmaske", () => {
  const neu = async (optionen) => {
    const r = await verwaltung("fahrzeuge", optionen);
    await druecke(r.el, "Neues Fahrzeug");
    return r;
  };

  it.each([
    ["Verbrenner", true, false],
    ["Hybrid ohne Stecker", true, false],
    ["Plug-in-Hybrid", true, true],
    ["Elektro", false, true],
  ])("test_p28 %s: Tankvolumen %s, Akku %s", async (antrieb, tank, akku) => {
    const { el } = await neu();
    await nimm(el, "Antrieb", antrieb);
    expect(Boolean(feld(el, "Tankvolumen"))).toBe(tank);
    expect(Boolean(feld(el, "Akkukapazität"))).toBe(akku);
    if (antrieb === "Elektro") expect(text(el)).toContain("Strom");
  });

  it("test_p28 Speichern sendet Tankvolumen in Millilitern und nur einmal", async () => {
    const { el, aufrufe } = await neu({ antworten: { fahrzeug_speichern: { id: "neu" } } });
    setze(el, "Name", "Probewagen");
    setze(el, "Hersteller", "Muster");
    setze(el, "Modell", "M1");
    await nimm(el, "Antrieb", "Verbrenner");
    await nimm(el, "Kraftstoffart", "Diesel");
    setze(el, "Tankvolumen", "52,5");
    knopf(el, "Speichern").click();
    knopf(el, "Speichern").click();
    await ruhe(8);
    const gesendet = aufrufeVon(aufrufe, "fahrzeug_speichern");
    expect(gesendet).toHaveLength(1);
    expect(gesendet[0].werte).toMatchObject({ name: "Probewagen", antrieb: "verbrenner", kraftstoffart: "diesel", tankvolumen_ml: 52500 });
    expect(gesendet[0].werte.quelle_strom ?? null).toBeNull();
  });

  it("test_p28 fehlende Pflichtfelder melden den Fehler am Feld und senden nichts", async () => {
    const { el, aufrufe } = await neu();
    await druecke(el, "Speichern");
    expect(fehlertext(feld(el, "Name"))).toBeTruthy();
    expect(aufrufeVon(aufrufe, "fahrzeug_speichern")).toHaveLength(0);
  });

  it("test_p28 Quelle Strom: nur „Von Hand“ wählbar, Anbindung mit Hinweis", async () => {
    const { el } = await neu();
    await nimm(el, "Antrieb", "Elektro");
    expect(text(el)).toContain("kommt mit der Ladungsanbindung");
    const online = suche(el, "option, input, button").find((e) =>
      `${e.textContent} ${[...(e.labels ?? [])].map((l) => l.textContent).join(" ")}`.includes("Online angebunden"),
    );
    expect(online?.disabled).toBe(true);
  });

  it("test_p28 Löschen erst nach der Nachfrage", async () => {
    const { el, aufrufe } = await verwaltung("fahrzeuge", { antworten: { fahrzeug_loeschen: {} } });
    await oeffneZeile(el, "Testwagen 1");
    await druecke(el, "Fahrzeug löschen");
    expect(text(el)).toContain("in den Papierkorb legen?");
    expect(aufrufeVon(aufrufe, "fahrzeug_loeschen")).toHaveLength(0);
    await druecke(el, "Ja, in den Papierkorb");
    expect(aufrufeVon(aufrufe, "fahrzeug_loeschen")).toHaveLength(1);
  });
});

describe("Foto", () => {
  /** Nachgebaute Zeichenfläche: die Größe der Ausgabe hängt von der Qualität ab. */
  function zeichenflaeche(bytesJeQualitaet) {
    const qualitaeten = [];
    const optionen = [];
    vi.stubGlobal("createImageBitmap", vi.fn(async (_datei, o) => {
      optionen.push(o);
      return { width: 4000, height: 3000, close() {} };
    }));
    const inhalt = (q) => new Uint8Array(bytesJeQualitaet(q));
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({ fillRect() {}, drawImage() {}, set fillStyle(_w) {} });
    vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation(function (fertig, typ, q) {
      qualitaeten.push(q);
      fertig(new Blob([inhalt(q)], { type: typ }));
    });
    vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockImplementation((typ, q) => {
      qualitaeten.push(q);
      return `data:${typ};base64,${Buffer.from(inhalt(q)).toString("base64")}`;
    });
    return { qualitaeten, optionen };
  }

  async function waehleDatei(el, typ) {
    const eingabe = suche(el, "input[type=file]")[0];
    expect(eingabe, "Dateifeld").toBeTruthy();
    Object.defineProperty(eingabe, "files", { configurable: true, value: [new File(["x"], "bild", { type: typ })] });
    sende(eingabe, "change");
    await ruhe(20);
  }

  const mitFoto = async (typ, bytes) => {
    const flaeche = zeichenflaeche(bytes);
    const r = await verwaltung("fahrzeuge", {
      antworten: { fahrzeug_speichern: { id: "f1" }, fahrzeugbild_speichern: wirfFehler("ungueltige_daten", "zu_gross") },
    });
    await oeffneZeile(r.el, "Testwagen 1");
    await waehleDatei(r.el, typ);
    return { ...r, ...flaeche };
  };

  it("test_p28 die Qualität sinkt stufenweise, die Ausrichtung wird übernommen", async () => {
    const { el, qualitaeten, optionen } = await mitFoto("image/png", (q) => (q > 0.6 ? 500 * 1024 : 10 * 1024));
    expect(knopf(el, "Foto wählen")).toBeTruthy();
    expect(Math.max(...qualitaeten)).toBeCloseTo(0.85);
    expect(Math.min(...qualitaeten)).toBeLessThanOrEqual(0.6);
    expect(optionen[0]?.imageOrientation).toBe("from-image");
  });

  it("test_p28 ein auch bei Stufe 0,5 zu großes Bild wird gemeldet", async () => {
    const { el, qualitaeten } = await mitFoto("image/jpeg", () => 900 * 1024);
    expect(Math.min(...qualitaeten)).toBeCloseTo(0.5);
    expect(text(el)).toMatch(/zu groß/i);
  });

  it("test_p28 ein abgelehnter Typ wird am Feld gemeldet", async () => {
    const { el, qualitaeten } = await mitFoto("image/gif", () => 1024);
    expect(qualitaeten).toHaveLength(0);
    expect(text(el)).toMatch(/JPEG|Format|Dateityp/);
  });

  it("test_p28 scheitert nur das Foto, bleibt der Dialog mit Grund offen", async () => {
    const { el, aufrufe } = await mitFoto("image/webp", () => 1024);
    await druecke(el, "Speichern");
    expect(aufrufeVon(aufrufe, "fahrzeug_speichern")).toHaveLength(1);
    expect(aufrufeVon(aufrufe, "fahrzeugbild_speichern")[0].klein).not.toMatch(/^data:/);
    expect(feld(el, "Hersteller")).toBeTruthy();
    expect(text(el)).toMatch(/zu groß/i);
  });
});

describe("Kachel", () => {
  it.each([
    ["mit", { f1: BILD }, 1],
    ["ohne", {}, 0],
  ])("test_p28 %s Foto", async (_n, bilder, anzahl) => {
    const { el } = await rahmen({ antworten: { fahrzeugbilder_klein: { bilder } }, warteAuf: "Testwagen 1" });
    await ruhe(8);
    expect(suche(el, "img").filter((i) => i.alt === "Testwagen 1")).toHaveLength(anzahl);
  });
});

describe("Besitz", () => {
  const dialog = async (antworten = {}) => {
    const r = await verwaltung("fahrzeuge", { fahrzeuge: [{ ...benziner(1), besitz: null }], antworten });
    await oeffneZeile(r.el, "Testwagen 1");
    const b = suche(r.el, "button").find((x) => /Besitz/.test(x.textContent) && !/löschen/.test(x.textContent));
    expect(b, "Schaltfläche zum Besitz").toBeTruthy();
    b.click();
    await ruhe(8);
    return r;
  };

  it.each([
    ["Kauf", "Kaufpreis"],
    ["Leasing/Miete", "Rate"],
    ["Dienstwagen", "Bruttolistenpreis"],
  ])("test_p28 %s zeigt das Feld %s", async (art, name) => {
    const { el } = await dialog();
    await nimm(el, "Art", art);
    expect(feld(el, name)).toBeTruthy();
  });

  it("test_p28 A8 die Fahrzeugmaske hat keine Einstellung „Bezug der Anzeige“", async () => {
    const { el } = await verwaltung("fahrzeuge", { fahrzeuge: [{ ...benziner(1), besitz: null }] });
    await oeffneZeile(el, "Testwagen 1");
    expect(text(el)).toContain("Antrieb");
    expect(text(el)).not.toContain("Bezug der Anzeige");
  });

  it("test_p28 die Staffel ist sichtbar, aber nicht wählbar", async () => {
    const { el } = await dialog();
    await nimm(el, "Art", "Leasing/Miete");
    const staffel = suche(el, "option, input, button").find((e) =>
      `${e.textContent} ${[...(e.labels ?? [])].map((l) => l.textContent).join(" ")}`.includes("Staffel"),
    );
    expect(staffel?.disabled).toBe(true);
  });

  it.each([
    ["besitz_ueberlappt", /überlapp|überschneid/i],
    ["besitz_vorhanden", /bereits|schon/i],
  ])("test_p28 %s erscheint in Worten", async (grund, muster) => {
    const { el, aufrufe } = await dialog({ besitz_speichern: wirfFehler("ungueltige_daten", `Ungültige Angabe: ${grund}.`) });
    await nimm(el, "Art", "Kauf");
    await nimm(el, "Bezugsweg", "freier Markt");
    setze(el, "Beginn", "2026-01-01");
    setze(el, "Kilometerstand", "10");
    setze(el, "Kaufpreis", "20000,50");
    await druecke(el, "Speichern");
    expect(aufrufeVon(aufrufe, "besitz_speichern")[0].werte.kaufpreis_cent).toBe(2000050);
    expect(text(el)).toMatch(muster);
    expect(text(el)).not.toContain(grund);
  });
});

const REGEL = {
  id: "r1",
  fahrzeug_id: "f1",
  kategorie: "versicherung",
  unterart: null,
  bezeichnung: "Beitrag Muster",
  betraege: [{ ab: "2026-01-01", betrag_cent: 4000 }],
  intervall_monate: 1,
  faelligkeitstag: 1,
  start: "2026-01-01",
  ende: null,
  modus: "automatisch",
  leistungszeitraum: 1,
  erzeugt_bis: "2026-06-30",
};

describe("Regeln", () => {
  const offen = async (regel = REGEL) => {
    const r = await verwaltung("regeln", { antworten: { regeln: { eintraege: [regel] }, regel_speichern: { id: "r1" } } });
    await oeffneZeile(r.el, "Beitrag Muster");
    return r;
  };
  const zeitraum = (el) => haken(el).find((e) => /zeitraum/i.test(`${e.textContent} ${[...(e.labels ?? [])].map((l) => l.textContent).join(" ")} ${e.getAttribute("aria-label") ?? ""}`));

  it.each([
    ["behoerde", true],
    ["versicherung", true],
    ["leasing_miete", true],
    ["dienstwagen", true],
    ["wartung", false],
  ])("test_p28 Zeitraum-Schalter bei %s: %s", async (kategorie, sichtbar) => {
    const { el } = await offen({ ...REGEL, kategorie });
    expect(feld(el, "Start")).toBeTruthy();
    expect(Boolean(zeitraum(el))).toBe(sichtbar);
  });

  it("test_p28 ein vorverlegter Start wird erklärt", async () => {
    const { el } = await offen();
    expect(text(el)).not.toContain("nicht nachgebucht");
    setze(el, "Start", "2025-01-01");
    await ruhe(6);
    expect(text(el)).toContain("Bereits erzeugte Termine werden nicht nachgebucht");
  });

  it("test_p28 „Gebucht bis“ wird erst nach Nachfrage zurückgesetzt", async () => {
    const { el, aufrufe } = await offen();
    await druecke(el, "Gebucht-bis zurücksetzen");
    expect(aufrufeVon(aufrufe, "regel_speichern")).toHaveLength(0);
    const ja = suche(el, "button").filter((b) => /^(Ja\b|Zurücksetzen$)/.test(b.textContent.trim()));
    expect(ja.length, "Bestätigung").toBeGreaterThan(0);
    ja.at(-1).click();
    await ruhe(8);
    if (!aufrufeVon(aufrufe, "regel_speichern").length) await druecke(el, "Speichern");
    expect(aufrufeVon(aufrufe, "regel_speichern")[0].werte.erzeugt_bis).toBeNull();
  });
});

describe("Regelmaske: Eingaben und Befehle", () => {
  const maske = async (regeln = []) => {
    const r = await verwaltung("regeln", {
      antworten: { regeln: { eintraege: regeln }, regel_speichern: { id: "r1" }, regel_loeschen: {} },
    });
    if (regeln.length) await oeffneZeile(r.el, regeln[0].bezeichnung);
    else await druecke(r.el, "Neue Regel");
    return r;
  };
  const gesendet = (aufrufe) => aufrufeVon(aufrufe, "regel_speichern");

  it("test_p28 eine leere Regel meldet die Pflichtfelder und sendet nichts", async () => {
    const { el, aufrufe } = await maske();
    await druecke(el, "Speichern");
    expect(fehlertext(feld(el, "Bezeichnung"))).toBeTruthy();
    expect(fehlertext(feld(el, "Start"))).toBeTruthy();
    expect(gesendet(aufrufe)).toHaveLength(0);
  });

  it.each([
    ["Fälligkeitstag", "32"],
    ["Fälligkeitstag", "0"],
    ["Ende", "2025-12-31"],
  ])("test_p28 %s = %s wird am Feld abgelehnt", async (name, wert) => {
    const { el, aufrufe } = await maske([REGEL]);
    setze(el, name, wert);
    await druecke(el, "Speichern");
    expect(fehlertext(feld(el, name))).toBeTruthy();
    expect(gesendet(aufrufe)).toHaveLength(0);
  });

  it("test_p28 die Betragshistorie muss aufsteigend sein; Stufen lassen sich entfernen", async () => {
    const stufen = [
      { ab: "2026-03-01", betrag_cent: 4000 },
      { ab: "2026-02-01", betrag_cent: 4100 },
    ];
    const { el, aufrufe } = await maske([{ ...REGEL, betraege: stufen }]);
    await druecke(el, "Speichern");
    expect(gesendet(aufrufe)).toHaveLength(0);
    const entfernen = suche(el, "button").filter((b) => /entfernen/i.test(b.textContent));
    expect(entfernen).toHaveLength(2);
    entfernen[1].click();
    await ruhe(8);
    await druecke(el, "Speichern");
    expect(gesendet(aufrufe)[0].werte.betraege).toEqual([stufen[0]]);
  });

  it("test_p28 Löschen der Regel erst nach der Nachfrage", async () => {
    const { el, aufrufe } = await maske([REGEL]);
    await druecke(el, "Regel löschen");
    expect(aufrufeVon(aufrufe, "regel_loeschen")).toHaveLength(0);
    await druecke(el, "Ja, löschen");
    expect(aufrufeVon(aufrufe, "regel_loeschen")[0].eintrag_id).toBe("r1");
  });
});

describe("Papierkorb", () => {
  const POSTEN = { tabelle: "kostenposten", id: "p1", geloescht_am: "2026-12-05T17:30:00+00:00", bezeichnung: "Ölwechsel Muster", fahrzeug: "Testwagen 1" };
  const korb = (extra = {}, eintraege = [POSTEN]) =>
    verwaltung("papierkorb", {
      antworten: { einstellungen: { papierkorb_tage: 47, protokoll_monate: 24, standard_land: "DE", standard_waehrung: "EUR", sync: {} }, papierkorb: { eintraege }, ...extra },
    });

  it("test_p28 zeigt Eintrag, Fahrzeug und Resttage", async () => {
    const { el } = await korb();
    const t = text(el);
    for (const teil of ["Ölwechsel Muster", "Testwagen 1", "37"]) expect(t).toContain(teil);
  });

  it("test_p28 endgültig löschen erst nach der Bestätigung", async () => {
    const { el, aufrufe } = await korb({ papierkorb_endgueltig_loeschen: {} });
    await druecke(el, "Endgültig löschen");
    expect(text(el)).toContain("Das kann nicht rückgängig gemacht werden.");
    expect(aufrufeVon(aufrufe, "papierkorb_endgueltig_loeschen")).toHaveLength(0);
    await druecke(el, "Ja, endgültig löschen");
    expect(aufrufeVon(aufrufe, "papierkorb_endgueltig_loeschen")[0]).toMatchObject({ tabelle: "kostenposten", eintrag_id: "p1", bestaetigt: true });
  });

  it("test_p28 Fahrzeug im Papierkorb: die Ablehnung wird erklärt", async () => {
    const { el } = await korb({ papierkorb_wiederherstellen: wirfFehler("ungueltige_daten", "fahrzeug_geloescht") });
    await druecke(el, "Wiederherstellen");
    expect(text(el)).toMatch(/Fahrzeug.{0,60}(zuerst|wiederher)|zuerst.{0,60}Fahrzeug/i);
  });
});

describe("Berechtigungen", () => {
  it("test_p28 Admin ohne Schalter; beide aus entfernt den Eintrag", async () => {
    const { el, aufrufe } = await verwaltung("berechtigungen", {
      antworten: {
        berechtigungen: {
          eintraege: [{ benutzer_id: "u2", erfassen: true, finanzdetails: false }],
          benutzer: [
            { id: "u1", name: "Testperson Eins", admin: true, aktiv: true },
            { id: "u2", name: "Testperson Zwei", admin: false, aktiv: true },
          ],
        },
        berechtigung_entfernen: {},
      },
    });
    expect(text(el)).toContain("Alle Rechte");
    expect(suche(el, "button").filter((b) => b.textContent.trim() === "Speichern")).toHaveLength(1);
    umschalten(schalter(el, "Erfassen"));
    await ruhe(4);
    await druecke(el, "Speichern");
    expect(aufrufeVon(aufrufe, "berechtigung_entfernen")[0].benutzer_id).toBe("u2");
    expect(aufrufeVon(aufrufe, "berechtigung_speichern")).toHaveLength(0);
  });
});

describe("Protokoll", () => {
  const zeile = (nr, extra = {}) => ({
    id: nr,
    zeitpunkt: "2026-12-01T10:00:00+00:00",
    benutzer: "u2",
    aktion: "aendern",
    tabelle: "kostenposten",
    eintrag_id: `p${nr}`,
    vorher: { bezeichnung: "alt" },
    nachher: { bezeichnung: "<img src=x onerror=alert(1)>" },
    ...extra,
  });
  const protokoll = (eintraege, gesamt = eintraege.length) =>
    verwaltung("protokoll", {
      antworten: { protokoll: { eintraege, gesamt }, berechtigungen: { eintraege: [], benutzer: [{ id: "u2", name: "Testperson Zwei", admin: false, aktiv: true }] } },
    });

  it.each([
    ["anlegen", "angelegt"],
    ["aendern", "geändert"],
    ["loeschen", "gelöscht"],
    ["wiederherstellen", "wiederhergestellt"],
    ["sync", "Abgleich"],
  ])("test_p28 Aktion %s heißt „%s“, der Benutzer steht mit Namen", async (aktion, wort) => {
    const { el } = await protokoll([zeile(1, { aktion })]);
    expect(text(el)).toContain(wort);
    expect(text(el)).toContain("Testperson Zwei");
  });

  it("test_p28 Seiten zu 50 und Filter nach Tabelle", async () => {
    const { el, aufrufe } = await protokoll([zeile(1)], 120);
    await druecke(el, "Weiter");
    expect(aufrufeVon(aufrufe, "protokoll").at(-1).seite).toBe(2);
    const filter = feld(el, "Tabelle");
    expect(filter?.tagName).toBe("SELECT");
    setzeSteuer(filter, "fahrzeug");
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "protokoll").at(-1)).toMatchObject({ tabelle: "fahrzeug" });
  });

  it("test_p28 Änderung zeigt Werte als Text", async () => {
    const { el } = await protokoll([zeile(1)]);
    await oeffneZeile(el, "geändert");
    expect(text(el)).toContain("<img src=x onerror=alert(1)>");
    expect(suche(el, "img[src=x]")).toHaveLength(0);
  });

  it("test_p28 geleerte Inhalte werden erklärt", async () => {
    const { el } = await protokoll([zeile(1, { vorher: null, nachher: null })]);
    await oeffneZeile(el, "geändert");
    expect(text(el)).toContain("Inhalt nach endgültigem Löschen entfernt");
  });
});

describe("Name des Erfassers", () => {
  const POSTEN = { id: "p1", fahrzeug_id: "f1", datum: "2026-12-01", kategorie: "wartung", bezeichnung: "Ölwechsel Muster", betrag_cent: 1000, status: "gebucht" };
  const liste = async (rechte, erstellt_von) => {
    const r = await rahmen({
      route: adr("kosten"),
      rechte,
      antworten: {
        kostenposten: { eintraege: [{ ...POSTEN, erstellt_von }] },
        berechtigungen: { eintraege: [], benutzer: [{ id: "u2", name: "Testperson Zwei", admin: false, aktiv: true }] },
      },
      warteAuf: "Ölwechsel Muster",
    });
    await oeffneZeile(r.el, "Ölwechsel Muster");
    return r;
  };

  it.each([
    ["u2", "Testperson Zwei"],
    ["u9", "Unbekannter Benutzer"],
  ])("test_p28 Admin, Kennung %s", async (kennung, name) => {
    const { el } = await liste(RECHTE.admin, kennung);
    expect(text(el)).toContain(name);
  });

  it("test_p28 ohne Admin nie ein Name und keine Abfrage", async () => {
    const { el, aufrufe } = await liste(RECHTE.beides, "u2");
    expect(text(el)).not.toContain("Testperson Zwei");
    expect(text(el)).not.toContain("Erfasst von");
    expect(aufrufeVon(aufrufe, "berechtigungen")).toHaveLength(0);
  });
});

describe("Eine Hauptschaltfläche", () => {
  it.each(["Neues Fahrzeug", "Neue Regel"])("test_p22 Dialog zu „%s“ hat genau eine", async (name) => {
    const { el } = await verwaltung(name === "Neue Regel" ? "regeln" : "fahrzeuge");
    expect(suche(el, "[class~=haupt]").length).toBeLessThanOrEqual(1);
    await druecke(el, name);
    const dialoge = suche(el, "ccp-dialog");
    expect(dialoge).toHaveLength(1);
    expect(suche(dialoge[0], "[class~=haupt]")).toHaveLength(1);
  });
});
