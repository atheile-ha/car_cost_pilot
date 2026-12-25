// Masken der Verwaltung (AP7c Teil E, Pflichtprüfung 28). Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AUSWAHL_LEER, aufraeumen, aufrufeVon, RECHTE, ruhe, suche, text, unterartenVoll, wirfFehler, wirfOhneCode } from "./hilfen.js";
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

/** Besitz in den Fahrzeugdialog übernehmen und dort speichern. */
async function uebernimmUndSpeichere(el) {
  await druecke(el, "Übernehmen");
  await druecke(el, "Speichern");
}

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
    const { el, aufrufe } = await dialog({ besitz_speichern: wirfFehler("ungueltige_daten", `Ungültige Angabe: ${grund}.`), fahrzeug_speichern: { id: "f1" } });
    await nimm(el, "Art", "Kauf");
    await nimm(el, "Bezugsweg", "Privatkauf");
    setze(el, "Beginn", "2026-01-01");
    setze(el, "Kilometerstand bei Beginn", "10");
    setze(el, "Kaufpreis", "20000,50");
    await uebernimmUndSpeichere(el);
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
    const { el } = await verwaltung(
      name === "Neue Regel" ? "regeln" : "fahrzeuge",
      name === "Neue Regel" ? { antworten: { regeln: { eintraege: [] } } } : {},
    );
    expect(suche(el, "[class~=haupt]").length).toBeLessThanOrEqual(1);
    await druecke(el, name);
    const dialoge = suche(el, "ccp-dialog");
    expect(dialoge).toHaveLength(1);
    expect(suche(dialoge[0], "[class~=haupt]")).toHaveLength(1);
  });
});

/** Alle Eingaben, deren Beschriftung mit `name` beginnt. */
const alle = (el, name) => suche(el, "input").filter((i) => [...(i.labels ?? [])].some((l) => l.textContent.trim().startsWith(name)));
const werteVon = (el) => suche(el, "input").map((i) => i.value);
const offeneDialoge = (el) => suche(el, "ccp-dialog").length;

describe("Schließen, Nachfragen und Serverfehler", () => {
  const bearbeiten = async (antworten = {}) => {
    const r = await verwaltung("fahrzeuge", { antworten });
    await oeffneZeile(r.el, "Testwagen 1");
    return r;
  };
  const schliessen = async (el) => {
    sende(suche(el, "ccp-dialog")[0], "ccp-schliessen");
    await ruhe(8);
  };

  it("test_p28 ungeänderte Maske schließt sofort", async () => {
    const { el } = await bearbeiten();
    await druecke(el, "Abbrechen");
    expect(offeneDialoge(el)).toBe(0);
  });

  it("test_p28 geänderte Maske fragt vor dem Verwerfen", async () => {
    const { el, aufrufe } = await bearbeiten();
    setze(el, "Notiz", "Probe");
    await druecke(el, "Abbrechen");
    expect(text(el)).toContain("Änderungen verwerfen?");
    await druecke(el, "Weiter bearbeiten");
    expect(feld(el, "Notiz").value).toBe("Probe");
    await druecke(el, "Abbrechen");
    await druecke(el, "Verwerfen");
    expect(offeneDialoge(el)).toBe(0);
    expect(aufrufeVon(aufrufe, "fahrzeug_speichern")).toHaveLength(0);
  });

  it("test_p28 Schließen (x) während der Löschfrage schließt ohne Nachfrage (AB-50), Abbrechen nimmt nur die Frage zurück", async () => {
    const { el, aufrufe } = await bearbeiten();
    await druecke(el, "Fahrzeug löschen");
    await druecke(el, "Abbrechen");
    expect(text(el)).not.toContain("in den Papierkorb legen?");
    expect(offeneDialoge(el)).toBe(1);
    expect(aufrufeVon(aufrufe, "fahrzeug_loeschen")).toHaveLength(0);
    await druecke(el, "Fahrzeug löschen");
    await schliessen(el);
    expect(offeneDialoge(el)).toBe(0);
    expect(aufrufeVon(aufrufe, "fahrzeug_loeschen")).toHaveLength(0);
  });

  it("test_p28 ein abgelehnter Wert steht am betroffenen Feld", async () => {
    const { el } = await bearbeiten({ fahrzeug_speichern: wirfFehler("ungueltige_daten", "Ungültige Angabe: name.") });
    setze(el, "Notiz", "Probe");
    await druecke(el, "Speichern");
    expect(fehlertext(feld(el, "Name"))).toContain("nicht zulässig");
  });

  it("test_p28 ein Fehler ohne Feldbezug steht im Dialog, der offen bleibt", async () => {
    const { el } = await bearbeiten({ fahrzeug_speichern: wirfFehler("intern", "unbrauchbar") });
    await druecke(el, "Speichern");
    expect(offeneDialoge(el)).toBe(1);
    expect(text(el)).toContain("Interner Fehler");
    expect(text(el)).not.toContain("unbrauchbar");
  });

  it("test_p28 ein inzwischen gelöschter Eintrag schließt den Dialog und lädt neu", async () => {
    const { el, aufrufe } = await bearbeiten({ fahrzeug_speichern: wirfFehler("not_found", "weg") });
    const vorher = aufrufeVon(aufrufe, "fahrzeuge").length;
    await druecke(el, "Speichern");
    expect(offeneDialoge(el)).toBe(0);
    expect(aufrufeVon(aufrufe, "fahrzeuge").length).toBeGreaterThan(vorher);
  });
});

describe("Fahrzeugmaske: Bearbeiten", () => {
  const WAGEN = {
    ...benziner(1),
    tankvolumen_ml: 52500,
    kennzeichen: "XX-YY 12",
    besitz: { id: "b1", art: "kauf", bezugsweg: "markt", beginn: "2024-02-01", km_beginn: 10, ende: "2026-06-30", kaufpreis_cent: 2000050, verkaufspreis_cent: 900000 },
  };
  const bearbeiten = async (wagen = WAGEN, optionen = {}) => {
    const r = await verwaltung("fahrzeuge", { fahrzeuge: [wagen], antworten: { fahrzeug_speichern: { id: "f1" } }, ...optionen });
    await oeffneZeile(r.el, "Testwagen 1");
    return r;
  };
  const gesendet = (aufrufe) => aufrufeVon(aufrufe, "fahrzeug_speichern");

  it("test_p28 zeigt die Werte mit Komma und den Besitz; geleerte Angaben gehen als leer mit", async () => {
    const { el, aufrufe } = await bearbeiten();
    expect(feld(el, "Tankvolumen").value).toBe("52,5");
    for (const teil of ["20.000,50", "9.000,00", "30.6.2026"]) expect(text(el).replaceAll("30.06.2026", "30.6.2026")).toContain(teil);
    setze(el, "Kennzeichen", "");
    await druecke(el, "Speichern");
    expect(gesendet(aufrufe)[0]).toMatchObject({ eintrag_id: "f1" });
    expect(gesendet(aufrufe)[0].werte.kennzeichen).toBeNull();
    expect(gesendet(aufrufe)[0].werte.tankvolumen_ml).toBe(52500);
    expect(gesendet(aufrufe)[0].werte).not.toHaveProperty("pflichtfelder");
  });

  it("test_p28 auf Englisch steht der Dezimalpunkt", async () => {
    const r = await verwaltung("fahrzeuge", { fahrzeuge: [WAGEN], hass: { language: "en" } });
    await oeffneZeile(r.el, "Testwagen 1");
    expect(werteVon(r.el)).toContain("52.5");
  });

  it("test_p28 eine unlesbare Zahl wird am Feld gemeldet", async () => {
    const { el, aufrufe } = await bearbeiten();
    setze(el, "Tankvolumen", "viel");
    await druecke(el, "Speichern");
    expect(fehlertext(feld(el, "Tankvolumen"))).toContain("Zahl größer als null");
    expect(gesendet(aufrufe)).toHaveLength(0);
  });

  it("test_p28 Elektro ohne Akkukapazität wird nicht gespeichert", async () => {
    const { el, aufrufe } = await bearbeiten();
    await nimm(el, "Antrieb", "Elektro");
    await druecke(el, "Speichern");
    expect(fehlertext(feld(el, "Akkukapazität"))).toBeTruthy();
    expect(gesendet(aufrufe)).toHaveLength(0);
  });

  it("test_p28 geänderte Pflichtfelder werden mitgesendet", async () => {
    const { el, aufrufe } = await bearbeiten();
    const haken = () => schalter(el, "Verbrauchsanzeige");
    umschalten(haken());
    await ruhe(4);
    umschalten(haken());
    await ruhe(4);
    umschalten(haken());
    await ruhe(4);
    await druecke(el, "Speichern");
    expect(JSON.stringify(gesendet(aufrufe)[0].werte.pflichtfelder)).toContain("anzeige_verbrauch");
  });

  it("test_p28 der Besitz öffnet sich über dem Fahrzeugdialog, ohne Rückfrage; Eingaben bleiben", async () => {
    const { el } = await bearbeiten();
    setze(el, "Notiz", "Probe");
    await druecke(el, "Besitz bearbeiten");
    expect(text(el)).not.toContain("Änderungen verwerfen?");
    expect(knopf(el, "Übernehmen")).toBeTruthy();
    expect(feld(el, "Notiz").value).toBe("Probe");
  });
});

describe("Foto: vorhandenes und entferntes Bild", () => {
  const bearbeiten = async (bilder) => {
    const r = await verwaltung("fahrzeuge", {
      antworten: { fahrzeugbilder_klein: { bilder }, fahrzeug_speichern: { id: "f1" }, fahrzeugbild_loeschen: {}, fahrzeugbild_speichern: {} },
    });
    await oeffneZeile(r.el, "Testwagen 1");
    return r;
  };
  const bildbefehle = (aufrufe) => aufrufe.filter((a) => /fahrzeugbild_(speichern|loeschen)$/.test(a.type));
  const waehle_ = async (el, datei) => {
    const eingabe = suche(el, "input[type=file]")[0];
    Object.defineProperty(eingabe, "files", { configurable: true, value: datei ? [datei] : [] });
    sende(eingabe, "change");
    await ruhe(20);
  };

  it("test_p28 „Foto wählen“ öffnet die Dateiauswahl; ohne Datei ändert sich nichts", async () => {
    const klick = vi.spyOn(HTMLInputElement.prototype, "click").mockImplementation(() => {});
    const { el, aufrufe } = await bearbeiten({});
    await druecke(el, "Foto wählen");
    expect(klick).toHaveBeenCalled();
    await waehle_(el, null);
    await druecke(el, "Speichern");
    expect(aufrufeVon(aufrufe, "fahrzeug_speichern")).toHaveLength(1);
    expect(bildbefehle(aufrufe)).toHaveLength(0);
  });

  it("test_p28 ein vorhandenes Foto wird erst beim Speichern entfernt", async () => {
    const { el, aufrufe } = await bearbeiten({ f1: BILD });
    await druecke(el, "Foto entfernen");
    expect(bildbefehle(aufrufe)).toHaveLength(0);
    await druecke(el, "Speichern");
    expect(bildbefehle(aufrufe)).toEqual([expect.objectContaining({ fahrzeug_id: "f1" })]);
    expect(bildbefehle(aufrufe)[0].type).toContain("loeschen");
  });

  it("test_p28 ein gerade gewähltes Foto lässt sich wieder verwerfen", async () => {
    vi.stubGlobal("createImageBitmap", vi.fn(async () => ({ width: 1600, height: 900, close() {} })));
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({ fillRect() {}, drawImage() {}, set fillStyle(_w) {} });
    vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((fertig, typ) => fertig(new Blob(["x"], { type: typ })));
    vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockReturnValue(BILD);
    const { el, aufrufe } = await bearbeiten({});
    await waehle_(el, new File(["x"], "bild", { type: "image/jpeg" }));
    await druecke(el, "Foto entfernen");
    expect(knopf(el, "Foto entfernen")).toBeFalsy();
    await druecke(el, "Speichern");
    expect(bildbefehle(aufrufe)).toHaveLength(0);
  });

  it.each([
    ["größer als 20 MB", { type: "image/jpeg", size: 21 * 1024 * 1024 }, "höchstens 20 MB"],
    ["nicht lesbar", { type: "image/png", size: 10 }, "Format geht nicht"],
  ])("test_p28 Quelle %s wird am Feld gemeldet", async (_n, { type, size }, meldung) => {
    vi.stubGlobal("createImageBitmap", vi.fn(async () => Promise.reject(new Error("kaputt"))));
    const { el, aufrufe } = await bearbeiten({});
    const datei = new File(["x"], "bild", { type });
    Object.defineProperty(datei, "size", { value: size });
    await waehle_(el, datei);
    expect(text(el)).toContain(meldung);
    expect(bildbefehle(aufrufe)).toHaveLength(0);
  });
});

describe("Besitzmaske: Prüfungen und Befehle", () => {
  const dialog = async (besitzAlt = null, antworten = {}) => {
    const r = await verwaltung("fahrzeuge", {
      fahrzeuge: [{ ...benziner(1), besitz: besitzAlt }],
      antworten: { besitz_speichern: { id: "b1" }, besitz_loeschen: {}, fahrzeug_speichern: { id: "f1" }, ...antworten },
    });
    await oeffneZeile(r.el, "Testwagen 1");
    await druecke(r.el, besitzAlt ? "Besitz bearbeiten" : "Besitz erfassen");
    return r;
  };
  const gesendet = (aufrufe) => aufrufeVon(aufrufe, "besitz_speichern");
  const grunddaten = async (el, art) => {
    await nimm(el, "Art", art);
    await nimm(el, "Bezugsweg", art === "Kauf" ? "Privatkauf" : "freier Anbieter");
    setze(el, "Beginn", "2026-01-01");
    setze(el, "Kilometerstand bei Beginn", "10");
  };

  it("test_p28 eine leere Maske meldet die Pflichtfelder", async () => {
    const { el, aufrufe } = await dialog();
    await druecke(el, "Übernehmen");
    for (const name of ["Art", "Beginn", "Kilometerstand bei Beginn"]) expect(fehlertext(feld(el, name)), name).toBeTruthy();
    expect(gesendet(aufrufe)).toHaveLength(0);
  });

  it.each([
    ["Kauf", "Kaufpreis"],
    ["Leasing/Miete", "Rate"],
  ])("test_p28 %s ohne %s wird nicht gespeichert", async (art, name) => {
    const { el, aufrufe } = await dialog();
    await grunddaten(el, art);
    await druecke(el, "Übernehmen");
    expect(fehlertext(feld(el, name))).toBeTruthy();
    expect(gesendet(aufrufe)).toHaveLength(0);
  });

  it.each([
    ["Vereinbarte Laufleistung", "15000", "Bezug der Laufleistung", null],
    ["Vereinbarte Laufleistung", "", "Vereinbarte Laufleistung", "je Jahr"],
    ["Zinssatz", "abc", "Zinssatz", null],
  ])("test_p28 Leasing: %s = „%s“ meldet den Fehler bei %s", async (name, wert, fehlerBei, bezug) => {
    const { el, aufrufe } = await dialog();
    await grunddaten(el, "Leasing/Miete");
    setze(el, "Rate", "250");
    setze(el, name, wert);
    if (bezug) await nimm(el, "Bezug der Laufleistung", bezug);
    await druecke(el, "Übernehmen");
    expect(fehlertext(feld(el, fehlerBei))).toBeTruthy();
    expect(gesendet(aufrufe)).toHaveLength(0);
  });

  it("test_p28 Leasing mit Satz sendet Raten und Sätze, keinen Kaufpreis", async () => {
    const { el, aufrufe } = await dialog();
    await grunddaten(el, "Leasing/Miete");
    setze(el, "Rate", "250,50");
    setze(el, "Vereinbarte Laufleistung", "15000");
    await nimm(el, "Bezug der Laufleistung", "je Jahr");
    expect(feld(el, "Satz Mehrkilometer")).toBeFalsy();
    setzeSteuer(feld(el, "Kilometermodell"), "satz");
    await ruhe(6);
    setze(el, "Satz Mehrkilometer", "0,15");
    setze(el, "Satz Minderkilometer", "0,05");
    await uebernimmUndSpeichere(el);
    const werte = gesendet(aufrufe)[0].werte;
    expect(werte).toMatchObject({ art: "leasing_miete", rate_cent: 25050, vereinbarte_laufleistung_km: 15000, km_modell: "satz" });
    expect([Number(werte.satz_mehr_eur_km), Number(werte.satz_minder_eur_km)]).toEqual([0.15, 0.05]);
    expect(werte.kaufpreis_cent ?? null).toBeNull();
  });

  const ALT = { id: "b1", art: "kauf", bezugsweg: "markt", finanzierung: "netto", beginn: "2024-02-01", km_beginn: 10, ende: null, kaufpreis_cent: 2000050, zinssatz: 3.5 };

  it("test_p28 ein bestehender Besitz wird vorbelegt; beim Artwechsel entfällt der Kaufpreis", async () => {
    const { el, aufrufe } = await dialog(ALT);
    expect(feld(el, "Kaufpreis").value).toBe("20000,50");
    expect(feld(el, "Zinssatz").value).toBe("3,5");
    await nimm(el, "Art", "Dienstwagen");
    await nimm(el, "Bezugsweg", "freier Anbieter");
    await uebernimmUndSpeichere(el);
    expect(gesendet(aufrufe)[0]).toMatchObject({ eintrag_id: "b1" });
    expect(gesendet(aufrufe)[0].werte.kaufpreis_cent).toBeNull();
  });

  it("test_p28 Besitz löschen erst nach der Nachfrage", async () => {
    const { el, aufrufe } = await dialog(ALT);
    await druecke(el, "Besitz löschen");
    expect(aufrufeVon(aufrufe, "besitz_loeschen")).toHaveLength(0);
    await druecke(el, "Ja, löschen");
    expect(aufrufeVon(aufrufe, "besitz_loeschen")[0].eintrag_id).toBe("b1");
  });
});

describe("Regeln: Anzeige und Stufen", () => {
  const liste = (regel, optionen = {}) =>
    verwaltung("regeln", { antworten: { regeln: { eintraege: [regel] }, regel_speichern: { id: "r1" } }, ...optionen });

  it("test_p28 ein freier Rhythmus und eine erst künftige Stufe werden angezeigt", async () => {
    const { el } = await liste({ ...REGEL, intervall_monate: 5, betraege: [{ ab: "2099-01-01", betrag_cent: 4321 }] });
    expect(text(el)).toContain("alle 5 Monate");
    expect(text(el)).toContain("43,21");
  });

  it("test_p28 auf Englisch steht der Dezimalpunkt im Betrag", async () => {
    const { el } = await liste(REGEL, { hass: { language: "en" } });
    await oeffneZeile(el, "Beitrag Muster");
    expect(werteVon(el)).toContain("40.00");
  });

  it("test_p28 eine ergänzte Stufe und der abgeschaltete Zeitraum werden gesendet", async () => {
    const { el, aufrufe } = await liste(REGEL);
    await oeffneZeile(el, "Beitrag Muster");
    await druecke(el, "Betrag ergänzen");
    const datum = alle(el, "ab Datum").at(-1);
    const betragFeld = alle(el, "Betrag").at(-1);
    for (const [ziel, wert] of [[datum, "2026-09-01"], [betragFeld, "45,50"]]) {
      ziel.value = wert;
      sende(ziel, "input");
      sende(ziel, "change");
    }
    umschalten(schalter(el, "Kosten über den Zeitraum verteilen"));
    await ruhe(6);
    await druecke(el, "Speichern");
    const werte = aufrufeVon(aufrufe, "regel_speichern")[0].werte;
    expect(werte.betraege).toEqual([...REGEL.betraege, { ab: "2026-09-01", betrag_cent: 4550 }]);
    expect(werte.leistungszeitraum).toBe(0);
  });
});

describe("Papierkorb: Wiederherstellen, Filter, Datum", () => {
  const POSTEN = { tabelle: "kostenposten", id: "p1", geloescht_am: "2026-12-05T17:30:00+00:00", bezeichnung: "Ölwechsel Muster", fahrzeug: "Testwagen 1" };
  const TANKUNG = { tabelle: "tankung", id: "t1", geloescht_am: "2026-12-05T17:30:00+00:00", bezeichnung: "2026-11-03T08:15:00+00:00", fahrzeug: "Testwagen 1" };
  const korb = (antworten = {}, eintraege = [POSTEN, TANKUNG]) =>
    verwaltung("papierkorb", { antworten: { papierkorb: { eintraege }, ...antworten } });

  it("test_p28 ein Zeitpunkt als Bezeichnung erscheint als Datum", async () => {
    const { el } = await korb();
    expect(text(el)).not.toContain("2026-11-03T");
    expect(text(el)).toMatch(/0?3\.11\.2026/);
  });

  it("test_p28 der Filter zeigt nur die gewählte Tabelle", async () => {
    const { el } = await korb();
    setzeSteuer(feld(el, "Tabelle"), "tankung");
    await ruhe(6);
    expect(text(el)).not.toContain("Ölwechsel Muster");
    expect(text(el)).toMatch(/3\.11\.2026/);
  });

  it("test_p28 Wiederherstellen sendet einmal und bestätigt", async () => {
    const { el, aufrufe } = await korb({ papierkorb_wiederherstellen: {} }, [POSTEN]);
    const b = knopf(el, "Wiederherstellen");
    b.click();
    b.click();
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "papierkorb_wiederherstellen")).toEqual([expect.objectContaining({ tabelle: "kostenposten", eintrag_id: "p1" })]);
    expect(text(el)).toContain("Wiederhergestellt.");
  });

  it("test_p28 liegt das Fahrzeug im Papierkorb, wird zuerst darauf verwiesen", async () => {
    const wagen = { tabelle: "fahrzeug", id: "f1", geloescht_am: "2026-12-05T17:30:00+00:00", bezeichnung: "Testwagen 1", fahrzeug: "Testwagen 1" };
    const { el } = await korb({ papierkorb_wiederherstellen: wirfFehler("ungueltige_daten", "nein") }, [POSTEN, wagen]);
    await druecke(el, "Wiederherstellen");
    expect(text(el)).toContain("Bitte das Fahrzeug zuerst wiederherstellen.");
  });

  it("test_p28 Abbrechen lässt den Eintrag liegen", async () => {
    const { el, aufrufe } = await korb({}, [POSTEN]);
    await druecke(el, "Endgültig löschen");
    await druecke(el, "Abbrechen");
    expect(offeneDialoge(el)).toBe(0);
    expect(aufrufeVon(aufrufe, "papierkorb_endgueltig_loeschen")).toHaveLength(0);
  });
});

describe("Berechtigungen: Speichern", () => {
  const liste = (antworten, eintraege = []) =>
    verwaltung("berechtigungen", {
      antworten: {
        berechtigungen: { eintraege, benutzer: [{ id: "u2", name: "Testperson Zwei", admin: false, aktiv: false }] },
        ...antworten,
      },
    });

  it("test_p28 ein gesetzter Schalter wird einmal gespeichert", async () => {
    const { el, aufrufe } = await liste({ berechtigung_speichern: {} });
    umschalten(schalter(el, "Finanzdetails"));
    await ruhe(4);
    const b = knopf(el, "Speichern");
    b.click();
    b.click();
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "berechtigung_speichern")).toEqual([
      expect.objectContaining({ benutzer_id: "u2", erfassen: false, finanzdetails: true }),
    ]);
    expect(text(el)).toContain("Gespeichert");
  });

  it("test_p28 ohne Eintrag und ohne Schalter wird nichts gesendet", async () => {
    const { el, aufrufe } = await liste({});
    await druecke(el, "Speichern");
    expect(aufrufe.filter((a) => /berechtigung_/.test(a.type))).toHaveLength(0);
  });

  it("test_p28 ein Fehler beim Speichern wird gemeldet", async () => {
    const { el } = await liste({ berechtigung_speichern: wirfFehler("intern", "roh") });
    umschalten(schalter(el, "Erfassen"));
    await ruhe(4);
    await druecke(el, "Speichern");
    expect(text(el)).toContain("Interner Fehler");
    expect(text(el)).not.toContain("Gespeichert");
  });
});

describe("Protokoll: Werte und Blättern", () => {
  const zeile = (nr, extra = {}) => ({
    id: nr,
    zeitpunkt: "2026-12-01T10:00:00+00:00",
    benutzer: "u2",
    aktion: "aendern",
    tabelle: "kostenposten",
    eintrag_id: `abcdefgh-ijkl-${nr}`,
    vorher: null,
    nachher: null,
    ...extra,
  });
  const protokoll = (eintraege, gesamt = eintraege.length) =>
    verwaltung("protokoll", { antworten: { protokoll: { eintraege, gesamt }, berechtigungen: { eintraege: [], benutzer: [] } } });
  const zeigen = async (extra) => {
    const r = await protokoll([zeile(1, extra)]);
    await oeffneZeile(r.el, "Muster");
    return r;
  };

  it("test_p28 ohne Benutzer und Namen: Strich, unbekannt und gekürzte Kennung", async () => {
    const { el } = await protokoll([zeile(1, { benutzer: null }), zeile(2, { benutzer: "u9" })]);
    expect(text(el)).toContain("–");
    expect(text(el)).toContain("Unbekannter Benutzer");
    expect(text(el)).toContain("abcdefgh");
    expect(text(el)).not.toContain("abcdefgh-ijkl");
  });

  it.each([
    ["nur nachher", { aktion: "anlegen", nachher: { bezeichnung: "Muster", betrag_cent: 123456, notiz: null, details: { a: 1 } } }],
    ["nur vorher", { aktion: "loeschen", vorher: { bezeichnung: "Muster", betrag_cent: 123456, notiz: null, details: { a: 1 } } }],
  ])("test_p28 %s: Beträge, leere und zusammengesetzte Werte", async (_n, extra) => {
    const { el } = await zeigen(extra);
    for (const teil of ["1.234,56", "–", '{"a":1}']) expect(text(el)).toContain(teil);
  });

  it("test_p28 ohne Inhalt bei anderen Aktionen nur ein Strich", async () => {
    const { el } = await protokoll([zeile(1, { aktion: "sync" })]);
    await oeffneZeile(el, "Abgleich");
    expect(text(el)).not.toContain("Inhalt nach endgültigem Löschen entfernt");
  });

  it("test_p28 „Zurück“ führt zur vorigen Seite", async () => {
    const { el, aufrufe } = await protokoll([zeile(1)], 120);
    expect(knopf(el, "Zurück").disabled).toBe(true);
    await druecke(el, "Weiter");
    await druecke(el, "Zurück");
    expect(aufrufeVon(aufrufe, "protokoll").at(-1).seite).toBe(1);
  });

  it("test_p28 ein Eintrag ohne Kennung des Datensatzes wird trotzdem angezeigt", async () => {
    const { el } = await protokoll([zeile(1, { eintrag_id: null })]);
    expect(text(el)).toContain("geändert");
  });
});

describe("Regelmaske: Fahrzeug, Rhythmus und Unterart", () => {
  const ZWEI = [benziner(1), benziner(2)];
  const oeffnen = async (regel, extra = {}) => {
    const r = await verwaltung("regeln", {
      fahrzeuge: ZWEI,
      antworten: {
        regeln: { eintraege: regel ? [regel] : [] },
        regel_speichern: { id: "r1" },
        auswahllisten: { ...AUSWAHL_LEER, unterarten: unterartenVoll({ versicherung: ["Haftpflicht"] }) },
      },
      ...extra,
    });
    if (regel) await oeffneZeile(r.el, regel.bezeichnung);
    else await druecke(r.el, "Neue Regel");
    return r;
  };
  const gesendet = (aufrufe) => aufrufeVon(aufrufe, "regel_speichern");

  it("test_p28 bei zwei Fahrzeugen ist keines vorbelegt; eine neue Regel sendet keine leeren Angaben", async () => {
    const { el, aufrufe } = await oeffnen(null);
    expect(feld(el, "Fahrzeug").value).toBe("");
    await nimm(el, "Fahrzeug", "Testwagen 2");
    await nimm(el, "Kategorie", "Versicherung");
    await nimm(el, "Unterart", "Haftpflicht");
    setze(el, "Bezeichnung", "Beitrag Muster");
    setze(el, "Start", "2026-02-01");
    for (const [name, wert] of [["ab Datum", "2026-02-01"], ["Betrag", "12,34"]]) {
      const ziel = alle(el, name)[0];
      ziel.value = wert;
      sende(ziel, "input");
      sende(ziel, "change");
    }
    await druecke(el, "Speichern");
    const { werte, eintrag_id } = gesendet(aufrufe)[0];
    expect(eintrag_id).toBeUndefined();
    expect(werte).toMatchObject({ fahrzeug_id: "f2", unterart: "Haftpflicht", betraege: [{ ab: "2026-02-01", betrag_cent: 1234 }] });
    expect(werte).not.toHaveProperty("ende");
  });

  it("test_p28 eine freie Monatszahl wird vorbelegt, geprüft und gesendet", async () => {
    const { el, aufrufe } = await oeffnen({ ...REGEL, intervall_monate: 2, erzeugt_bis: null });
    expect(feld(el, "Anzahl Monate").value).toBe("2");
    setze(el, "Anzahl Monate", "0");
    await druecke(el, "Speichern");
    expect(fehlertext(feld(el, "Anzahl Monate"))).toBeTruthy();
    expect(gesendet(aufrufe)).toHaveLength(0);
    setze(el, "Anzahl Monate", "4");
    await druecke(el, "Speichern");
    expect(gesendet(aufrufe)[0].werte.intervall_monate).toBe(4);
  });

  it("test_p28 gewählter Rhythmus wird gesendet, eine Einnahme mit negativem Betrag", async () => {
    const { el, aufrufe } = await oeffnen(null);
    await nimm(el, "Fahrzeug", "Testwagen 1");
    await nimm(el, "Kategorie", "Einnahme");
    await nimm(el, "Rhythmus", "vierteljährlich");
    setze(el, "Bezeichnung", "Zuschuss Muster");
    setze(el, "Start", "2026-02-01");
    for (const [name, wert] of [["ab Datum", "2026-02-01"], ["Betrag", "12,34"]]) {
      const ziel = alle(el, name)[0];
      ziel.value = wert;
      sende(ziel, "input");
      sende(ziel, "change");
    }
    await druecke(el, "Speichern");
    expect(gesendet(aufrufe)[0].werte).toMatchObject({ intervall_monate: 3, betraege: [{ ab: "2026-02-01", betrag_cent: -1234 }] });
  });

  it("test_p28 eine noch nie gebuchte Regel zeigt in der Liste einen Strich und keinen Rücksetzknopf", async () => {
    const { el } = await oeffnen({ ...REGEL, erzeugt_bis: null });
    expect(text(el)).toContain("–");
    expect(knopf(el, "Gebucht-bis zurücksetzen")).toBeFalsy();
  });

  it("test_p28 eine Ablehnung zum Modus steht am Auswahlfeld Modus und der Dialog bleibt offen", async () => {
    const { el } = await verwaltung("regeln", {
      antworten: { regeln: { eintraege: [REGEL] }, regel_speichern: wirfFehler("ungueltige_daten", "Ungültige Angabe: modus.") },
    });
    await oeffneZeile(el, "Beitrag Muster");
    await druecke(el, "Speichern");
    expect(offeneDialoge(el)).toBe(1);
    const ungueltig = suche(el, "ccp-auswahlfeld[aria-invalid=true]");
    expect(ungueltig).toHaveLength(1);
    expect(text(ungueltig[0])).toContain("Modus");
  });

  it("test_p28 ein Fehler ohne Fehlercode lässt den Dialog mit Meldung offen", async () => {
    const { el } = await verwaltung("regeln", { antworten: { regeln: { eintraege: [REGEL] }, regel_speichern: wirfOhneCode() } });
    await oeffneZeile(el, "Beitrag Muster");
    await druecke(el, "Speichern");
    expect(offeneDialoge(el)).toBe(1);
    expect(text(el)).not.toContain("Netz weg");
  });
});

describe("Besitzmaske: Schalter, Sprache und Serverfehler", () => {
  const LEASING = {
    id: "b1",
    art: "leasing_miete",
    bezugsweg: "markt",
    beginn: "2024-02-01",
    km_beginn: 10,
    ende: "2027-01-31",
    ende_geplant: 1,
    rate_cent: 25050,
    versicherung_inklusive: 1,
    vereinbarte_laufleistung_km: 15000,
    laufleistung_bezug: "jahr",
    km_modell: "satz",
    satz_mehr_eur_km: 0.15,
    satz_minder_eur_km: 0.05,
  };
  const dialog = async (antworten = {}, optionen = {}) => {
    const r = await verwaltung("fahrzeuge", {
      fahrzeuge: [{ ...benziner(1), besitz: LEASING }],
      antworten: { besitz_speichern: { id: "b1" }, fahrzeug_speichern: { id: "f1" }, ...antworten },
      ...optionen,
    });
    await oeffneZeile(r.el, "Testwagen 1");
    const b = suche(r.el, "button").find((x) => /Besitz|ownership/i.test(x.textContent) && !/löschen|delete/i.test(x.textContent));
    b.click();
    await ruhe(8);
    return r;
  };
  const werte = (aufrufe) => aufrufeVon(aufrufe, "besitz_speichern")[0].werte;

  it("test_p28 gesetzte Schalter bleiben gesetzt und lassen sich abschalten", async () => {
    const { el, aufrufe } = await dialog();
    await uebernimmUndSpeichere(el);
    expect(werte(aufrufe)).toMatchObject({ ende_geplant: 1, versicherung_inklusive: 1 });
  });

  it("test_p28 abgeschaltete Schalter gehen als aus mit", async () => {
    const { el, aufrufe } = await dialog();
    umschalten(schalter(el, "Ende geplant"));
    umschalten(schalter(el, "Versicherung inklusive"));
    await ruhe(4);
    await uebernimmUndSpeichere(el);
    expect(werte(aufrufe)).toMatchObject({ ende_geplant: 0, versicherung_inklusive: 0 });
  });

  it("test_p28 auf Englisch stehen Raten und Sätze mit Dezimalpunkt", async () => {
    const { el } = await dialog({}, { hass: { language: "en" } });
    expect(werteVon(el)).toEqual(expect.arrayContaining(["250.50", "0.15", "0.05"]));
  });

  it("test_p28 eine Ablehnung des Kilometermodells erscheint in der Maske", async () => {
    const { el } = await dialog({ besitz_speichern: wirfFehler("ungueltige_daten", "Ungültige Angabe: km_modell.") });
    await uebernimmUndSpeichere(el);
    expect(offeneDialoge(el)).toBeGreaterThan(0);
    expect(text(el)).toContain("nicht zulässig");
  });
});

describe("Fahrzeugmaske: Vorgabewerte und Pflichtfeld-Profil", () => {
  const bearbeiten = async (extra) => {
    const r = await verwaltung("fahrzeuge", {
      fahrzeuge: [{ ...benziner(1), tankvolumen_ml: 50000, ...extra }],
      antworten: { fahrzeug_speichern: { id: "f1" } },
    });
    await oeffneZeile(r.el, "Testwagen 1");
    return r;
  };
  const gesendet = (aufrufe) => aufrufeVon(aufrufe, "fahrzeug_speichern")[0].werte;

  it("test_p28 gesetzte Mindeststrecken werden gesendet", async () => {
    const { el, aufrufe } = await bearbeiten({ min_strecke_extremwerte_km: 150, mindest_km_verlauf: 500 });
    await druecke(el, "Speichern");
    expect(gesendet(aufrufe)).toMatchObject({ min_strecke_extremwerte_km: 150, mindest_km_verlauf: 500 });
  });

  it("test_p28 leere Mindeststrecken werden nicht als leer gesendet", async () => {
    const { el, aufrufe } = await bearbeiten({ min_strecke_extremwerte_km: null, mindest_km_verlauf: null });
    await druecke(el, "Speichern");
    expect(gesendet(aufrufe)).not.toHaveProperty("min_strecke_extremwerte_km");
    expect(gesendet(aufrufe)).not.toHaveProperty("mindest_km_verlauf");
  });

  it("test_p28 in jeder Gruppe des Profils lässt sich ein Feld umschalten", async () => {
    const { el, aufrufe } = await bearbeiten({ pflichtfelder: {} });
    const profil = suche(el, "details").find((d) => d.querySelector("summary")?.textContent.includes("Pflichtfelder"));
    const gruppen = [...profil.querySelectorAll("fieldset")];
    expect(gruppen).toHaveLength(3);
    for (const g of gruppen) {
      umschalten(suche(g, "input[type=checkbox], [role=switch]")[0]);
      await ruhe(4);
    }
    await druecke(el, "Speichern");
    expect(Object.keys(gesendet(aufrufe).pflichtfelder).sort()).toEqual(["kostenposten", "tankung", "wartung"]);
  });
});

describe("Papierkorb: leer, ohne Bezeichnung und unbekannter Grund", () => {
  const korb = (eintraege, antworten = {}) => verwaltung("papierkorb", { antworten: { papierkorb: { eintraege }, ...antworten } });
  const POSTEN = { tabelle: "kostenposten", id: "p1", geloescht_am: "2026-12-05T17:30:00+00:00", bezeichnung: null, fahrzeug: "Testwagen 1" };

  it("test_p28 ein leerer Papierkorb wird in Worten gemeldet", async () => {
    const { el } = await korb([]);
    expect(knopf(el, "Wiederherstellen")).toBeFalsy();
    expect(text(el)).toMatch(/leer/i);
  });

  it("test_p28 ein Eintrag ohne Bezeichnung und eine unbekannte Ablehnung", async () => {
    const { el } = await korb([POSTEN], { papierkorb_wiederherstellen: wirfFehler("intern", "roh") });
    expect(text(el)).toContain("Testwagen 1");
    await druecke(el, "Wiederherstellen");
    expect(text(el)).toContain("Interner Fehler");
    expect(text(el)).not.toContain("roh");
  });
});

describe("Verwaltung: eigene Einstellungen nicht ladbar", () => {
  it("test_p28 die Fahrzeugliste erscheint trotzdem", async () => {
    const { el } = await verwaltung("fahrzeuge", { antworten: { eigene_einstellungen: wirfFehler("intern", "roh") } });
    expect(text(el)).toContain("Testwagen 1");
  });
});

describe("Verwaltung: Baustein mehrfach laden", () => {
  it("zweimaliges Laden der Fahrzeugverwaltung löst keinen Fehler aus", async () => {
    const datei = "../../custom_components/car_cost_pilot/frontend/ansichten/verwaltung-fahrzeuge.js";
    await import(datei);
    const erste = customElements.get("ccp-verwaltung-fahrzeuge");
    vi.resetModules();
    await expect(import(datei)).resolves.toBeDefined();
    expect(customElements.get("ccp-verwaltung-fahrzeuge")).toBe(erste);
  });
});
