// AB-53: Ladevorgang erfassen. Alle Daten sind erfunden. Die Ansicht wird über ihre Adresse
// erreicht, Felder über ihre Beschriftung, Schaltflächen über ihren Text.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, ruhe, suche, text, wirfFehler } from "./hilfen.js";
import { benziner, feld, knopf, setze, uhr, uhrZurueck } from "./hilfen-erfassung.js";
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
const FELDER = ["kWh", "Betrag", "Datum", "Kilometerstand", "Kommentar"];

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
  setze(el, "kWh", "30,125");
  setze(el, "Betrag", "12,34");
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
    expect(feld(el, "Menge")).toBeUndefined();
  });

  it("test_ab53 Plug-in-Hybrid zeigt bei Tankung kein Ladeformular", async () => {
    const { el } = await erfassen(benziner(1, HYBRID));
    expect(feld(el, "kWh")).toBeUndefined();
    expect(feld(el, "Menge")).toBeDefined();
  });

  it("test_ab53 Hybrid ohne Stecker bekommt weder Auswahl noch Ladeformular", async () => {
    const { el } = await erfassen(benziner(1, HYBRID_OHNE_STECKER));
    expect(text(el)).not.toContain("Ladevorgang");
    expect(feld(el, "kWh")).toBeUndefined();
    expect(feld(el, "Menge")).toBeDefined();
  });

  it("test_ab53 Verbrenner bekommt kein Ladeformular", async () => {
    const { el } = await erfassen(benziner(1));
    expect(feld(el, "kWh")).toBeUndefined();
  });
});

describe("AB-53 Speichern", () => {
  it("test_ab53 Speichern ruft ladung_speichern mit kWh in Wh und Betrag in Cent", async () => {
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
    expect(feld(el, "kWh").value).toBe("");
    expect(feld(el, "Betrag").value).toBe("");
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
    expect(feld(el, "kWh").value).toBe("30,125");
    expect(feld(el, "Betrag").value).toBe("12,34");
  });

  it("test_ab53 ohne Eingaben wird kein Befehl gesendet", async () => {
    const { el, aufrufe } = await erfassen(benziner(1, ELEKTRISCH));
    speichernKnopf(el).click();
    await ruhe(8);
    expect(aufrufeVon(aufrufe, "ladung_speichern")).toHaveLength(0);
  });
});
