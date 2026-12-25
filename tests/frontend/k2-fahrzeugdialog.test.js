// Fahrzeugdialog: Besitz, Bezugsweg, Kraftstoffart, Aktiv-Schalter, Foto (Pflichtprüfung 11). Alle Daten sind erfunden.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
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

const CHROME = readFileSync(resolve(__dirname, "../daten/chrome-foto.b64"), "utf8").trim();

/** Entfernt APP1 bis APP15 und Kommentare vor den Bilddaten. */
function ohneMetadaten(b64) {
  const roh = Buffer.from(b64, "base64");
  const teile = [roh.subarray(0, 2)];
  let i = 2;
  while (roh[i + 1] !== 0xda) {
    const ende = i + 2 + roh.readUInt16BE(i + 2);
    const marke = roh[i + 1];
    if (!((marke >= 0xe1 && marke <= 0xef) || marke === 0xfe)) teile.push(roh.subarray(i, ende));
    i = ende;
  }
  teile.push(roh.subarray(i));
  return Buffer.concat(teile).toString("base64");
}

async function verwaltung(optionen = {}) {
  const r = await rahmen({ route: adr("verwaltung/fahrzeuge"), rechte: RECHTE.admin, ...optionen });
  await ruhe(8);
  return r;
}

async function druecke(el, name) {
  const b = knopf(el, name);
  expect(b, `Schaltfläche „${name}“`).toBeTruthy();
  b.click();
  await ruhe(10);
}

async function oeffneFahrzeug(el) {
  const zeile = suche(el, "tbody tr, button, a, [role=button], summary").find((e) => e.textContent.includes("Testwagen 1"));
  expect(zeile, "Zeile des Fahrzeugs").toBeTruthy();
  zeile.click();
  await ruhe(8);
}

async function nimm(el, name, wahl) {
  const f = feld(el, name);
  if (f?.tagName === "SELECT") {
    const option = [...f.options].find((o) => o.textContent.trim() === wahl);
    expect(option, `Eintrag „${wahl}“`).toBeTruthy();
    setzeSteuer(f, option.value);
  } else if (f && f.type !== "radio") {
    await waehle(el, name, wahl);
  } else {
    knopf(el, wahl).click();
  }
  await ruhe(6);
}

/** Angebotene Einträge eines Feldes (Liste, Vorschläge oder Knopfgruppe). */
async function eintraege(el, name) {
  const f = feld(el, name);
  if (f?.tagName === "SELECT") return [...f.options].filter((o) => o.value).map((o) => o.textContent.trim());
  if (f && f.type !== "radio") {
    f.focus();
    f.click();
    await ruhe(4);
    const vorschlaege = suche(el, "[role=option]").map((o) => o.textContent.trim());
    if (vorschlaege.length) return vorschlaege;
  }
  return suche(el, "label, [role=radio], button").map((e) => e.textContent.trim());
}

async function waehleFoto(el) {
  const eingabe = suche(el, "input[type=file]")[0];
  expect(eingabe, "Dateifeld").toBeTruthy();
  Object.defineProperty(eingabe, "files", { configurable: true, value: [new File(["x"], "bild", { type: "image/jpeg" })] });
  sende(eingabe, "change");
  await ruhe(20);
}

/** Zeichenfläche, die genau das Bild eines echten Chrome-Browsers liefert. */
function chromeFlaeche() {
  vi.stubGlobal("createImageBitmap", async () => ({ width: 16, height: 16, close() {} }));
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation(() => ({ fillRect() {}, drawImage() {}, set fillStyle(_w) {} }));
  vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((fertig, typ) => fertig(new Blob([Buffer.from(CHROME, "base64")], { type: typ })));
  vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockImplementation((typ) => `data:${typ};base64,${CHROME}`);
}

async function erfasseNeu(el) {
  await druecke(el, "Neues Fahrzeug");
  setze(el, "Name", "Testwagen 2");
  setze(el, "Hersteller", "Muster");
  setze(el, "Modell", "Kombi");
  await nimm(el, "Antrieb", "Verbrenner");
  await nimm(el, "Kraftstoffart", "Benzin");
  await druecke(el, "Besitz erfassen");
  await nimm(el, "Art", "Kauf");
  await nimm(el, "Bezugsweg", "Händlerkauf");
  setze(el, "Beginn", "2026-01-10");
  setze(el, "Kilometerstand bei Beginn", "100");
  setze(el, "Kaufpreis", "20000");
  await druecke(el, "Übernehmen");
}

describe("Besitz und Foto in einem Speichern", () => {
  it("test_p11_neues_fahrzeug_mit_besitz_und_foto_in_einem_speichern (AB-68)", async () => {
    chromeFlaeche();
    const { el, aufrufe } = await verwaltung({
      antworten: { fahrzeug_speichern: { id: "neu" }, besitz_speichern: { id: "b1" }, fahrzeugbild_speichern: {} },
    });
    await erfasseNeu(el);
    expect(text(el)).toContain("noch nicht gespeichert");
    expect(feld(el, "Name").value).toBe("Testwagen 2");
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(0);
    await waehleFoto(el);
    await druecke(el, "Speichern");
    const folge = ["fahrzeug_speichern", "besitz_speichern", "fahrzeugbild_speichern"].map((typ) => {
      const gesendet = aufrufeVon(aufrufe, typ);
      expect(gesendet, typ).toHaveLength(1);
      return aufrufe.indexOf(gesendet[0]);
    });
    expect([...folge].sort((a, b) => a - b)).toEqual(folge);
    expect(aufrufeVon(aufrufe, "besitz_speichern")[0].werte.bezugsweg).toBe("haendlerkauf");
  });

  it("test_p11_fehler_beim_besitz_legt_das_fahrzeug_nicht_doppelt_an (AB-68)", async () => {
    let versuche = 0;
    const { el, aufrufe } = await verwaltung({
      antworten: {
        fahrzeug_speichern: { id: "neu" },
        besitz_speichern: () => (versuche++ === 0 ? wirfFehler("ungueltige_daten", "bezugsweg_passt_nicht") : { id: "b1" }),
      },
    });
    await erfasseNeu(el);
    await druecke(el, "Speichern");
    expect(feld(el, "Name"), "Dialog bleibt offen").toBeTruthy();
    expect(text(el)).toContain("Der Bezugsweg passt nicht zur Art.");
    await druecke(el, "Speichern");
    const gesendet = aufrufeVon(aufrufe, "fahrzeug_speichern");
    expect(gesendet.filter((a) => !a.eintrag_id)).toHaveLength(1);
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(2);
  });

  it("test_p11_chrome_bild_wird_ohne_metadaten_gesendet (AB-80)", async () => {
    chromeFlaeche();
    const erwartet = ohneMetadaten(CHROME);
    expect(erwartet).not.toBe(CHROME);
    const { el, aufrufe } = await verwaltung({ antworten: { fahrzeug_speichern: { id: "f1" }, fahrzeugbild_speichern: {} } });
    await oeffneFahrzeug(el);
    await waehleFoto(el);
    await druecke(el, "Speichern");
    const [gesendet] = aufrufeVon(aufrufe, "fahrzeugbild_speichern");
    expect(gesendet.klein).toBe(erwartet);
    expect(gesendet.gross).toBe(erwartet);
  });
});

describe("Bezugsweg", () => {
  const WEGE = ["Firmenangehörigengeschäft", "Händlerkauf", "Privatkauf", "freier Anbieter"];

  it.each([
    ["Kauf", ["Firmenangehörigengeschäft", "Händlerkauf", "Privatkauf"]],
    ["Leasing/Miete", ["Firmenangehörigengeschäft", "freier Anbieter"]],
    ["Dienstwagen", ["Firmenangehörigengeschäft", "freier Anbieter"]],
  ])("test_p11_bezugsweg_bei_%s (AB-69)", async (art, wege) => {
    const { el } = await verwaltung({ fahrzeuge: [{ ...benziner(1), besitz: null }] });
    await oeffneFahrzeug(el);
    await druecke(el, "Besitz erfassen");
    await nimm(el, "Art", art);
    const liste = await eintraege(el, "Bezugsweg");
    expect(WEGE.filter((w) => liste.includes(w))).toEqual(wege);
  });

  it("test_p11_alter_kauf_mit_freiem_anbieter_bleibt_gueltig (AB-69)", async () => {
    const { el, aufrufe } = await verwaltung({
      fahrzeuge: [benziner(1, {}, { art: "kauf", bezugsweg: "freier_markt" })],
      antworten: { besitz_speichern: { id: "b1" }, fahrzeug_speichern: { id: "f1" } },
    });
    await oeffneFahrzeug(el);
    await druecke(el, "Besitz bearbeiten");
    expect(text(el)).toContain("nicht festgelegt");
    expect(text(el)).toContain("Bitte Händlerkauf oder Privatkauf wählen.");
    await druecke(el, "Übernehmen");
    await druecke(el, "Speichern");
    for (const a of aufrufeVon(aufrufe, "besitz_speichern")) expect(a.werte.bezugsweg).toBe("freier_markt");
    expect(feld(el, "Hersteller"), "Dialog geschlossen").toBeFalsy();
  });
});

describe("Wechsel der Kraftstoffart", () => {
  const bearbeiten = async (antworten = {}) => {
    const r = await verwaltung({ antworten });
    await oeffneFahrzeug(r.el);
    return r;
  };
  it("test_p11_unpassende_standardsorte_wird_geleert (AB-70)", async () => {
    const { el } = await bearbeiten();
    await nimm(el, "Kraftstoffart", "Diesel");
    expect(feld(el, "Standardsorte").value).toBe("");
    expect(text(el)).toContain("Die Standardsorte passte nicht zur Kraftstoffart");
    const liste = await eintraege(el, "Standardsorte");
    expect(liste).not.toContain("Super E10");
    expect(liste.join(" ")).toMatch(/Diesel/);
  });

  it.each([
    ["CNG", "kg", true],
    ["LPG", "l", false],
  ])("test_p11_tankvolumen_bei_%s_behaelt_die_zahl (AB-70)", async (art, einheit, neueEinheit) => {
    const { el } = await bearbeiten();
    await nimm(el, "Kraftstoffart", art);
    expect(feld(el, "Tankvolumen").value).toBe("50");
    if (neueEinheit) expect(text(el)).toContain("Bitte prüfen");
    expect(text(el)).toMatch(new RegExp(`(^|\\s)${einheit}(\\s|$)`, "i"));
  });

  it("test_p11_grund_des_servers_steht_am_feld (AB-70)", async () => {
    const { el } = await bearbeiten({ fahrzeug_speichern: wirfFehler("ungueltige_daten", "sorte_passt_nicht") });
    await druecke(el, "Speichern");
    expect(fehlertext(feld(el, "Standardsorte"))).toContain("Die Sorte passt nicht zur Kraftstoffart.");
  });
});

describe("Aktiv-Schalter", () => {
  const starte = async (fahrzeug, imDialog) => {
    const r = await verwaltung({ fahrzeuge: [fahrzeug], antworten: { besitz_speichern: { id: "b1" }, fahrzeug_speichern: { id: "f1" } } });
    if (imDialog) await oeffneFahrzeug(r.el);
    const wurzel = imDialog ? suche(r.el, "ccp-dialog")[0] : r.el;
    const s = schalter(wurzel, "Fahrzeug ist aktiv");
    expect(s, "Schalter").toBeTruthy();
    return { ...r, s };
  };
  const ORTE = [
    ["in_der_Liste", false],
    ["im_Dialogkopf", true],
  ];

  it.each(ORTE)("test_p11_inaktiv_setzen_%s (AB-79)", async (_n, imDialog) => {
    const { el, aufrufe, s } = await starte(benziner(1, {}, { art: "kauf" }), imDialog);
    expect(s.checked).toBe(true);
    umschalten(s);
    await ruhe(8);
    expect(feld(el, "Ende").value).toBe("2026-12-15");
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(0);
    setze(el, "Verkaufspreis", "12000,50");
    await druecke(el, "Inaktiv setzen");
    const [gesendet] = aufrufeVon(aufrufe, "besitz_speichern");
    expect(gesendet.werte).toMatchObject({ ende: "2026-12-15", ende_geplant: 0, verkaufspreis_cent: 1200050 });
  });

  it.each(ORTE)("test_p11_aktiv_setzen_%s_entfernt_ende_und_verkaufspreis (AB-79)", async (_n, imDialog) => {
    const fahrzeug = benziner(1, {}, { art: "kauf", ende: "2026-06-01", ende_geplant: 0, verkaufspreis_cent: 500000 });
    const { el, aufrufe, s } = await starte(fahrzeug, imDialog);
    expect(s.checked).toBe(false);
    umschalten(s);
    await ruhe(8);
    expect(text(el)).toContain("Der Verkaufspreis wird entfernt.");
    await druecke(el, "Aktiv setzen");
    const [gesendet] = aufrufeVon(aufrufe, "besitz_speichern");
    expect(gesendet.werte.ende ?? null).toBeNull();
    expect(gesendet.werte.verkaufspreis_cent ?? null).toBeNull();
  });

  it("test_p11_aktiv_setzen_ohne_verkaufspreis_nennt_keinen (AB-79)", async () => {
    const { el, aufrufe, s } = await starte(benziner(1, {}, { art: "kauf", ende: "2026-06-01", ende_geplant: 0, verkaufspreis_cent: null }), false);
    umschalten(s);
    await ruhe(8);
    expect(text(el)).not.toContain("Der Verkaufspreis wird entfernt.");
    await druecke(el, "Aktiv setzen");
    const [gesendet] = aufrufeVon(aufrufe, "besitz_speichern");
    expect(gesendet.werte.ende ?? null).toBeNull();
    expect(gesendet.werte.verkaufspreis_cent ?? null).toBeNull();
  });

  it("test_p11_inaktiv_setzen_bei_leasing_ohne_verkaufspreis (AB-79)", async () => {
    const { el, aufrufe, s } = await starte(benziner(1, {}, { art: "leasing" }), false);
    umschalten(s);
    await ruhe(8);
    expect(feld(el, "Ende").value).toBe("2026-12-15");
    expect(feld(el, "Verkaufspreis")).toBeFalsy();
    await druecke(el, "Inaktiv setzen");
    const [gesendet] = aufrufeVon(aufrufe, "besitz_speichern");
    expect(gesendet.werte).toMatchObject({ ende: "2026-12-15" });
    expect(gesendet.werte.verkaufspreis_cent ?? null).toBeNull();
  });

  it.each(ORTE)("test_p11_ohne_besitz_gesperrt_%s (AB-79)", async (_n, imDialog) => {
    const { el, s } = await starte({ ...benziner(1), besitz: null }, imDialog);
    expect(s.disabled).toBe(true);
    expect(text(el)).toContain("Erst Besitz erfassen");
  });
});

describe("Meldungen nach dem Schließen", () => {
  it.each([
    ["Fahrzeug", "fahrzeug_speichern", "sorte_passt_nicht", "Die Sorte passt nicht zur Kraftstoffart."],
    ["Besitz", "besitz_speichern", "bezugsweg_passt_nicht", "Der Bezugsweg passt nicht zur Art."],
  ])("test_p11_keine_fehlermeldung_nach_dem_schliessen_%s (AB-81)", async (_n, befehl, grund, meldung) => {
    const { el, aufrufe } = await verwaltung({
      fahrzeuge: [benziner(1, {}, { art: "kauf", bezugsweg: "haendlerkauf" })],
      antworten: { fahrzeug_speichern: { id: "f1" }, [befehl]: wirfFehler("ungueltige_daten", grund) },
    });
    await oeffneFahrzeug(el);
    if (befehl === "besitz_speichern") {
      await druecke(el, "Besitz bearbeiten");
      setze(el, "Kaufpreis", "21000");
      await druecke(el, "Übernehmen");
    }
    await druecke(el, "Speichern");
    expect(aufrufeVon(aufrufe, befehl), befehl).toHaveLength(1);
    expect(text(el)).toContain(meldung);
    await druecke(el, "Abbrechen");
    if (knopf(el, "Verwerfen")) await druecke(el, "Verwerfen");
    expect(feld(el, "Hersteller"), "Dialog geschlossen").toBeFalsy();
    expect(text(el)).not.toContain(meldung);
  });
});

// AP7c-K2 C3: Nachfragen liegen als kleiner Dialog obenauf und lassen sich ohne Folgen schließen.
describe("Nachfragen schließen", () => {
  const oberster = (el) => suche(el, "ccp-dialog").at(-1);
  const schliesse = async (dialog) => {
    dialog.dispatchEvent(new CustomEvent("ccp-schliessen", { bubbles: true, composed: true }));
    await ruhe(10);
  };

  it("test_p11_schliessen_der_nachfrage_behaelt_die_eingaben", async () => {
    const { el, aufrufe } = await verwaltung();
    await oeffneFahrzeug(el);
    setze(el, "Name", "Testwagen 9");
    await druecke(el, "Abbrechen");
    expect(text(el)).toContain("Änderungen verwerfen?");
    await schliesse(oberster(el));
    expect(text(el)).not.toContain("Änderungen verwerfen?");
    expect(feld(el, "Name").value).toBe("Testwagen 9");
    expect(aufrufeVon(aufrufe, "fahrzeug_speichern")).toHaveLength(0);
  });

  const schalte = async (antworten) => {
    const r = await verwaltung({ fahrzeuge: [benziner(1, {}, { art: "kauf" })], antworten });
    umschalten(schalter(r.el, "Fahrzeug ist aktiv"));
    await ruhe(8);
    return r;
  };

  it("test_p11_schliessen_des_aktiv_dialogs_speichert_nichts", async () => {
    const { el, aufrufe } = await schalte({ besitz_speichern: { id: "b1" } });
    expect(knopf(el, "Inaktiv setzen")).toBeTruthy();
    await schliesse(oberster(el));
    expect(knopf(el, "Inaktiv setzen")).toBeFalsy();
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(0);
    expect(schalter(el, "Fahrzeug ist aktiv").checked).toBe(true);
  });

  it.each(["unauthorized", "unbekannt"])("test_p11_aktiv_dialog_bleibt_bei_fehler_%s_offen", async (code) => {
    const { el, aufrufe } = await schalte({ besitz_speichern: wirfFehler(code) });
    await druecke(el, "Inaktiv setzen");
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(1);
    expect(knopf(el, "Inaktiv setzen"), "Dialog bleibt offen").toBeTruthy();
    expect(text(el)).not.toContain("undefined");
    expect(suche(el, "[role=alert]").map((a) => a.textContent.trim()).join("")).not.toBe("");
  });
});

describe("Besitzdialog: Abbrechen und Löschen", () => {
  const starte = async (antworten = {}) => {
    const r = await verwaltung({
      fahrzeuge: [benziner(1, {}, { art: "kauf", bezugsweg: "haendlerkauf" })],
      antworten: { fahrzeug_speichern: { id: "f1" }, besitz_loeschen: {}, ...antworten },
    });
    await oeffneFahrzeug(r.el);
    await druecke(r.el, "Besitz bearbeiten");
    return r;
  };
  const oberster = (el) => suche(el, "ccp-dialog").at(-1);
  const zu = async (el) => {
    oberster(el).dispatchEvent(new CustomEvent("ccp-schliessen", { bubbles: true, composed: true }));
    await ruhe(10);
  };

  it.each(["Schaltfläche", "Kreuz"])("test_p11_ohne_Aenderung_schliesst_%s_ohne_Nachfrage", async (weg) => {
    const { el } = await starte();
    if (weg === "Kreuz") await zu(el);
    else await druecke(oberster(el), "Abbrechen");
    expect(text(el)).not.toContain("Änderungen verwerfen?");
    expect(feld(el, "Kaufpreis")).toBeFalsy();
    expect(feld(el, "Hersteller")).toBeTruthy();
  });

  it("test_p11_mit_Aenderung_fragt_der_Besitzdialog_nach", async () => {
    const { el, aufrufe } = await starte();
    setze(el, "Kaufpreis", "21000");
    await druecke(oberster(el), "Abbrechen");
    expect(text(el)).toContain("Änderungen verwerfen?");
    await druecke(el, "Weiter bearbeiten");
    expect(feld(el, "Kaufpreis").value).toBe("21000");
    await druecke(oberster(el), "Abbrechen");
    await druecke(el, "Verwerfen");
    expect(feld(el, "Kaufpreis")).toBeFalsy();
    expect(feld(el, "Hersteller")).toBeTruthy();
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(0);
  });

  it("test_p11_Besitz_loeschen_fragt_nach_und_laesst_den_Fahrzeugdialog_offen", async () => {
    const { el, aufrufe } = await starte();
    await druecke(el, "Besitz löschen");
    expect(aufrufeVon(aufrufe, "besitz_loeschen")).toHaveLength(0);
    await druecke(el, "Ja, löschen");
    expect(aufrufeVon(aufrufe, "besitz_loeschen")).toHaveLength(1);
    expect(feld(el, "Hersteller")).toBeTruthy();
    expect(knopf(el, "Besitz erfassen")).toBeTruthy();
  });

  it.each(["unauthorized", "not_found", "ungueltige_daten"])("test_p11_Fehler_%s_beim_Besitz_legt_nichts_doppelt_an", async (code) => {
    const { el, aufrufe } = await starte({ besitz_speichern: wirfFehler(code, "unbekannter_grund") });
    setze(el, "Kaufpreis", "21000");
    await druecke(el, "Übernehmen");
    await druecke(el, "Speichern");
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(1);
    expect(aufrufeVon(aufrufe, "fahrzeug_speichern")).toHaveLength(1);
    expect(text(el)).not.toContain("undefined");
    if (code === "ungueltige_daten") expect(text(el)).toContain("Besitz: ");
  });
});

describe("Aktiv-Dialog: Eingaben", () => {
  const starte = async () => {
    const r = await verwaltung({ fahrzeuge: [benziner(1, {}, { art: "kauf" })], antworten: { besitz_speichern: { id: "b1" } } });
    umschalten(schalter(r.el, "Fahrzeug ist aktiv"));
    await ruhe(8);
    return r;
  };

  it.each([
    ["ohne_Datum", "Ende", ""],
    ["ungueltiger_Verkaufspreis", "Verkaufspreis", "abc"],
  ])("test_p11_%s_wird_nichts_gesendet", async (_n, name, wert) => {
    const { el, aufrufe } = await starte();
    setze(el, name, wert);
    await ruhe(3);
    await druecke(el, "Inaktiv setzen");
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(0);
    expect(feld(el, name).getAttribute("aria-invalid")).toBe("true");
  });

  it("test_p11_doppelt_tippen_sendet_einmal_und_Abbrechen_sendet_nichts", async () => {
    const { el, aufrufe } = await starte();
    const b = knopf(el, "Inaktiv setzen");
    b.click();
    b.click();
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(1);
  });

  it("test_p11_Abbrechen_im_Aktiv_Dialog_sendet_nichts", async () => {
    const { el, aufrufe } = await starte();
    await druecke(el, "Abbrechen");
    expect(knopf(el, "Inaktiv setzen")).toBeFalsy();
    expect(aufrufeVon(aufrufe, "besitz_speichern")).toHaveLength(0);
  });
});

describe("Kraftstoffart ohne Standardsorte", () => {
  it("test_p11_Wechsel_ohne_Standardsorte_meldet_keine_entfernte_Sorte", async () => {
    const { el, aufrufe } = await verwaltung({
      fahrzeuge: [benziner(1, { kraftstoffsorte_standard: null })],
      antworten: { fahrzeug_speichern: { id: "f1" } },
    });
    await oeffneFahrzeug(el);
    await nimm(el, "Kraftstoffart", "Diesel");
    await druecke(el, "Speichern");
    const [gesendet] = aufrufeVon(aufrufe, "fahrzeug_speichern");
    expect(gesendet.werte.kraftstoffart).toBe("diesel");
    expect(gesendet.werte.kraftstoffsorte_standard ?? null).toBeNull();
  });
});
