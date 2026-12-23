// AB-53: Ladevorgang erfassen. Alle Daten sind erfunden. Die Ansicht wird über ihre Adresse
// erreicht, Felder über ihre Beschriftung, Schaltflächen über ihren Text.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE, ruhe, suche, text, wirfFehler, wirfOhneCode } from "./hilfen.js";
import { benziner, feld, knopf, schalter, setze, uhr, uhrZurueck, ungueltig } from "./hilfen-erfassung.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";
import { ELEKTRISCH, HYBRID } from "./hilfen-fahrzeuge.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const HYBRID_OHNE_STECKER = { antrieb: "hev", kraftstoffart: "benzin", akku_netto_wh: null };
const FELDER = ["Menge", "Gesamtpreis", "Ladeart", "Datum", "Kilometerstand", "Kommentar"];

async function erfassen(fahrzeug, antworten = {}) {
  const r = await rahmen({
    route: adr("tanken"),
    rechte: RECHTE.erfassen,
    fahrzeuge: [fahrzeug],
    antworten,
    warteAuf: "Testwagen 1",
  });
  await ruhe(10);
  return r;
}

async function ladevorgangWaehlen(el) {
  knopf(el, "Ladevorgang").click();
  await ruhe(10);
}

async function fuellen(el) {
  setze(el, "Menge", "30,125");
  setze(el, "Gesamtpreis", "12,34");
  setze(el, "Kilometerstand", "12500");
  setze(el, "Kommentar", "Wallbox");
  await ruhe(4);
}

const speichernKnopf = (el) => knopf(el, "Ladevorgang speichern") ?? knopf(el, "Speichern");

describe("AB-53 Ladeformular", () => {
  it("test_ab53 Elektro zeigt das Ladeformular statt des Hinweistextes", async () => {
    const { el } = await erfassen(benziner(1, ELEKTRISCH));
    for (const name of FELDER) expect(feld(el, name), name).toBeDefined();
    expect(speichernKnopf(el)).toBeDefined();
  });

  it("test_ab53 Plug-in-Hybrid zeigt das Ladeformular nach Wahl von Ladevorgang", async () => {
    const { el } = await erfassen(benziner(1, HYBRID));
    await ladevorgangWaehlen(el);
    for (const name of FELDER) expect(feld(el, name), name).toBeDefined();
    expect(schalter(el, "Vollgeladen")).toBeDefined();
  });

  it("test_ab53 Plug-in-Hybrid zeigt bei Tankung kein Ladeformular", async () => {
    const { el } = await erfassen(benziner(1, HYBRID));
    expect(feld(el, "Ladeart")).toBeUndefined();
    expect(schalter(el, "Vollgetankt")).toBeDefined();
  });

  it("test_ab53 Hybrid ohne Stecker bekommt weder Auswahl noch Ladeformular", async () => {
    const { el } = await erfassen(benziner(1, HYBRID_OHNE_STECKER));
    expect(text(el)).not.toContain("Ladevorgang");
    expect(feld(el, "Ladeart")).toBeUndefined();
    expect(feld(el, "Menge")).toBeDefined();
  });

  it("test_ab53 Verbrenner bekommt kein Ladeformular", async () => {
    const { el } = await erfassen(benziner(1));
    expect(feld(el, "Ladeart")).toBeUndefined();
  });
});

describe("AB-53 Speichern", () => {
  it("test_ab53 Speichern ruft ladung_speichern mit kWh in Wh und Gesamtpreis in Cent", async () => {
    const { el, aufrufe } = await erfassen(benziner(1, ELEKTRISCH), { ladung_speichern: { id: "l1" } });
    await fuellen(el);
    speichernKnopf(el).click();
    await ruhe(8);
    const aufruf = aufrufeVon(aufrufe, "ladung_speichern");
    expect(aufruf).toHaveLength(1);
    const werte = aufruf[0].werte;
    expect(werte.fahrzeug_id).toBe("f1");
    expect(werte.wh_gemessen).toBe(30125);
    expect(werte.betrag_cent).toBe(1234);
    expect(werte.km).toBe(12500);
    expect(werte.kommentar).toBe("Wallbox");
    expect(werte.start).toMatch(/^\d{4}-\d{2}-\d{2}T/);
  });

  it("test_ab53 ein Plug-in-Hybrid sendet denselben Befehl, keine Tankung", async () => {
    const { el, aufrufe } = await erfassen(benziner(1, HYBRID), { ladung_speichern: { id: "l1" } });
    await ladevorgangWaehlen(el);
    await fuellen(el);
    speichernKnopf(el).click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "ladung_speichern")).toHaveLength(1);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(0);
  });

  it("test_ab53 nach dem Speichern erscheint eine Bestätigung und das Formular ist leer", async () => {
    const { el } = await erfassen(benziner(1, ELEKTRISCH), { ladung_speichern: { id: "l1" } });
    await fuellen(el);
    speichernKnopf(el).click();
    await ruhe(8);
    expect(suche(el, '[role="status"]').length).toBeGreaterThan(0);
    expect(feld(el, "Menge").value).toBe("");
    expect(feld(el, "Gesamtpreis").value).toBe("");
  });
});

describe("AB-53 Fehlergründe", () => {
  it.each([
    ["ungueltige_daten", "Ungültige Angabe: start."],
    ["ungueltige_daten", "Ungültige Angabe: wh_gemessen."],
    ["unauthorized", "Keine Berechtigung."],
    ["unknown_error", "Unbekannter Fehler."],
  ])("test_ab53 Fehlergrund %s wird gezeigt, die Eingaben bleiben", async (code, meldung) => {
    const { el } = await erfassen(benziner(1, ELEKTRISCH), { ladung_speichern: wirfFehler(code, meldung) });
    await fuellen(el);
    speichernKnopf(el).click();
    await ruhe(8);
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
    expect(feld(el, "Menge").value).toBe("30,125");
    expect(feld(el, "Gesamtpreis").value).toBe("12,34");
  });

  it("test_ab53 kostenloses Laden: Gesamtpreis 0 wird gesendet", async () => {
    const { el, aufrufe } = await erfassen(benziner(1, ELEKTRISCH), { ladung_speichern: { id: "l1" } });
    await fuellen(el);
    setze(el, "Gesamtpreis", "0");
    await ruhe(3);
    speichernKnopf(el).click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "ladung_speichern")[0].werte.betrag_cent).toBe(0);
  });

  it("test_ab53 ohne Eingaben wird kein Befehl gesendet", async () => {
    const { el, aufrufe } = await erfassen(benziner(1, ELEKTRISCH));
    speichernKnopf(el).click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "ladung_speichern")).toHaveLength(0);
  });
});

describe("AB-53 Eingabeprüfung", () => {
  async function pruefe(aenderung) {
    const r = await erfassen(benziner(1, ELEKTRISCH), { ladung_speichern: { id: "l1" } });
    await fuellen(r.el);
    for (const [name, wert] of Object.entries(aenderung)) setze(r.el, name, wert);
    await ruhe(3);
    speichernKnopf(r.el).click();
    await ruhe(8);
    return r;
  }

  it.each([
    [{ Menge: "0" }, "Energiemenge"],
    [{ Menge: "1000" }, "Energiemenge"],
    [{ Menge: "abc" }, "Energiemenge"],
    [{ Menge: "" }, "Pflicht"],
    [{ Gesamtpreis: "" }, "Pflicht"],
    [{ Kilometerstand: "-5" }, "ganze Zahl"],
    [{ Kilometerstand: "" }, "Pflicht"],
    [{ Datum: "2027-01-02" }, "in der Zukunft"],
    [{ Datum: "" }, "Pflicht"],
    [{ Uhrzeit: "" }, "Pflicht"],
    [{ Kommentar: "x".repeat(2001) }, "2000 Zeichen"],
  ])("test_ab53 ungültige Eingabe %j wird abgewiesen", async (aenderung, teil) => {
    const { el, aufrufe } = await pruefe(aenderung);
    expect(aufrufeVon(aufrufe, "ladung_speichern")).toHaveLength(0);
    const meldungen = suche(el, '[aria-invalid="true"]');
    expect(meldungen.length).toBeGreaterThan(0);
    if (teil !== "Pflicht") expect(text(el)).toContain(teil);
  });

  it("test_ab53 Datum, Uhrzeit und Kommentar gehen in den Befehl ein", async () => {
    const { aufrufe } = await pruefe({ Datum: "2026-12-14", Uhrzeit: "08:15", Kommentar: "  " });
    const werte = aufrufeVon(aufrufe, "ladung_speichern")[0].werte;
    expect(werte.start).toBe("2026-12-14T08:15:00+01:00");
    expect(werte.kommentar).toBeUndefined();
  });

  it("test_ab53 Kommentar mit Text wird gesendet", async () => {
    const { aufrufe } = await pruefe({ Kommentar: "Hotel" });
    expect(aufrufeVon(aufrufe, "ladung_speichern")[0].werte.kommentar).toBe("Hotel");
  });

  it("test_ab53 ein Fehler verschwindet, sobald das Feld geändert wird", async () => {
    const { el } = await pruefe({ Menge: "0" });
    expect(ungueltig(el).length).toBeGreaterThan(0);
    setze(el, "Menge", "5");
    await ruhe(4);
    expect(ungueltig(el)).toHaveLength(0);
  });
});

describe("AB-53 Sonderfälle", () => {
  it("test_ab53 eine nicht existierende Ortszeit (Zeitumstellung) wird abgewiesen", async () => {
    const { el, aufrufe } = await erfassen(benziner(1, ELEKTRISCH), { ladung_speichern: { id: "l1" } });
    await fuellen(el);
    setze(el, "Datum", "2026-03-29");
    setze(el, "Uhrzeit", "02:30");
    await ruhe(3);
    speichernKnopf(el).click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "ladung_speichern")).toHaveLength(0);
    expect(text(el)).toContain("gültige Uhrzeit");
  });

  it("test_ab53 ein Verbindungsfehler ohne Grund zeigt den internen Fehler und behält die Eingaben", async () => {
    const { el } = await erfassen(benziner(1, ELEKTRISCH), { ladung_speichern: wirfOhneCode() });
    await fuellen(el);
    speichernKnopf(el).click();
    await ruhe(8);
    expect(suche(el, '[role="alert"]').length).toBeGreaterThan(0);
    expect(feld(el, "Menge").value).toBe("30,125");
  });

  it("test_ab53 ein zweiter Klick während des Speicherns sendet nicht doppelt", async () => {
    const offen = aufschiebbar();
    const { el, aufrufe } = await erfassen(benziner(1, ELEKTRISCH), { ladung_speichern: () => offen.versprechen });
    await fuellen(el);
    speichernKnopf(el).click();
    await ruhe(4);
    speichernKnopf(el).click();
    await ruhe(4);
    offen.aufloesen({ id: "l1" });
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "ladung_speichern")).toHaveLength(1);
  });
});

describe("AB-53 Absenden per Eingabetaste", () => {
  it("test_ab53 ein Absenden des Formulars lädt die Seite nicht neu", async () => {
    const { el, aufrufe } = await erfassen(benziner(1, ELEKTRISCH));
    const ereignis = new Event("submit", { bubbles: true, cancelable: true });
    feld(el, "Menge").form.dispatchEvent(ereignis);
    expect(ereignis.defaultPrevented).toBe(true);
    expect(aufrufeVon(aufrufe, "ladung_speichern")).toHaveLength(0);
  });
});

// AP7c-K2 B4: Ladeart ist eine Auswahl zwischen AC und DC.
describe("Ladeart", () => {
  it.each(["AC", "DC"])("test_p16_gewaehlte_ladeart_%s_wird_gespeichert", async (art) => {
    const { el, aufrufe } = await erfassen(benziner(1, ELEKTRISCH), { ladung_speichern: { id: "l1" } });
    await fuellen(el);
    setze(el, "Ladeart", art.toLowerCase());
    await ruhe(4);
    speichernKnopf(el).click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "ladung_speichern")[0].werte.ladeart).toBe(art.toLowerCase());
  });
});
