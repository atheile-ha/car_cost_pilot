// AP7c Teil C: Formular Tankung (16), Sprung nach dem Speichern (17), Formular Kostenposten (18). Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, ruhe, setzeRoute, suche, text, wirfFehler, energieEintrag, oeffneEintrag } from "./hilfen.js";
import { AUSWAHL, benziner, feld, fehlertext, fuelle, knopf, schalter, setze, tankung, uhr, uhrZurueck, umschalten } from "./hilfen-erfassung.js";
import { adr, kostenDialog, posAnlegen, posBetraege, positionEntfernen, positionHinzufuegen, positionsBezeichnungen, rahmen, vorbereiten } from "./hilfen-ap7b.js";
import { kategorieWaehlen, kostenFuellen, kostenSpeichern } from "./hilfen-kosten.js";
import { eingabe, tippe } from "./hilfen-ap7c-b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
  window.localStorage.clear();
});

const VORGABEN = { ...AUSWAHL, vorgaben: { land: "AT", waehrung: "CHF" } };
const bereit = (antworten = {}, fahrzeuge = [benziner(1)]) =>
  rahmen({
    route: adr("tanken"),
    rechte: RECHTE.erfassen,
    fahrzeuge,
    antworten: { auswahllisten: { ...AUSWAHL, vorgaben: { land: "DE", waehrung: "EUR" } }, ...antworten },
    warteAuf: "Kilometerstand",
  });
const GUELTIG = { km: "5000", liter: "40", preis: "60" };
const speicherTaste = (el) => suche(el, "button").filter((b) => /speichern/i.test(b.textContent)).at(-1);
async function sichern(el) {
  speicherTaste(el).click();
  await ruhe(8);
}
const gesendet = (aufrufe) => aufrufeVon(aufrufe, "tankung_speichern")[0]?.werte;
async function teilbetankung(el) {
  umschalten(schalter(el, "Vollgetankt"));
  await ruhe(4);
}
const VORHER = "Füllstand vorher";
const NACHHER = "Füllstand nachher";

describe("Formular Tankung: Füllstand", () => {
  it("test_p16 AB-08 die Felder erscheinen nur ohne „Vollgetankt“, in der Reihenfolge vorher, nachher", async () => {
    const { el } = await bereit();
    expect(feld(el, VORHER)).toBeUndefined();
    expect(feld(el, NACHHER)).toBeUndefined();
    await teilbetankung(el);
    const felder = suche(el, "input");
    expect(felder.indexOf(feld(el, VORHER))).toBeGreaterThanOrEqual(0);
    expect(felder.indexOf(feld(el, NACHHER))).toBe(felder.indexOf(feld(el, VORHER)) + 1);
    expect(feld(el, "Bordcomputer")).toBeUndefined();
    expect(text(el)).toContain("Mit Füllstand nachher wird der Verbrauch seit der letzten Tankung berechnet");
  });

  it("test_p16 beide Werte werden gesendet; wieder voll: nicht gesendet und geleert", async () => {
    const teil = await bereit();
    await teilbetankung(teil.el);
    await fuelle(teil.el, GUELTIG);
    setze(teil.el, VORHER, "20");
    setze(teil.el, NACHHER, "80");
    await ruhe(3);
    await sichern(teil.el);
    expect(gesendet(teil.aufrufe)).toMatchObject({ voll: 0, fuellstand_vorher_prozent: 20, fuellstand_prozent: 80 });
    aufraeumen();
    window.localStorage.clear();
    const voll = await bereit();
    await teilbetankung(voll.el);
    await fuelle(voll.el, GUELTIG);
    setze(voll.el, VORHER, "20");
    setze(voll.el, NACHHER, "80");
    await teilbetankung(voll.el);
    await teilbetankung(voll.el);
    expect(feld(voll.el, VORHER).value).toBe("");
    await teilbetankung(voll.el);
    await sichern(voll.el);
    const w = gesendet(voll.aufrufe);
    expect(w.fuellstand_vorher_prozent ?? null).toBeNull();
    expect(w.fuellstand_prozent ?? null).toBeNull();
  });

  it("test_p16 vorher ab nachher ist ein Fehler am Feld „vorher“", async () => {
    const { el, aufrufe } = await bereit();
    await teilbetankung(el);
    await fuelle(el, GUELTIG);
    setze(el, VORHER, "80");
    setze(el, NACHHER, "80");
    await ruhe(3);
    await sichern(el);
    expect(gesendet(aufrufe)).toBeUndefined();
    expect(feld(el, VORHER).getAttribute("aria-invalid")).toBe("true");
    expect(fehlertext(feld(el, VORHER))).not.toBe("");
  });

  // Tankvolumen 50 L; der Hinweis ist am Text des Formulars ohne Ziffern erkennbar.
  async function formularText(vorher, nachher, liter) {
    const { el } = await bereit();
    await teilbetankung(el);
    await fuelle(el, { ...GUELTIG, liter });
    setze(el, VORHER, vorher);
    setze(el, NACHHER, nachher);
    await ruhe(6);
    const t = text(el).replace(/[\d.,]+/g, "").replace(/\s+/g, " ");
    aufraeumen();
    window.localStorage.clear();
    return t;
  }

  it.each([
    ["25 % mehr, noch kein Hinweis", "20", "80", "37,5", false],
    ["mehr als 25 % darüber", "20", "80", "37,6", true],
    ["25 % weniger, noch kein Hinweis", "20", "80", "22,5", false],
    ["mehr als 25 % darunter", "20", "80", "22,4", true],
    ["erwartet unter 5 L", "20", "29", "20", false],
    ["erwartet genau 5 L", "20", "30", "20", true],
  ])("test_p16 Mengenhinweis: %s", async (_n, vorher, nachher, liter, hinweis) => {
    const ohne = await formularText("20", "80", "30");
    const t = await formularText(vorher, nachher, liter);
    if (hinweis) expect(t).not.toBe(ohne);
    else expect(t).toBe(ohne);
  });

  it("test_p16 ohne Tankvolumen am Fahrzeug steht der passende Feldhinweis", async () => {
    const { el } = await bereit({}, [benziner(1, { tankvolumen_ml: null })]);
    await teilbetankung(el);
    expect(text(el)).toContain("Tankvolumen am Fahrzeug fehlt, der Füllstand wird nicht ausgewertet");
  });
});

const auswahlfeld = (el, name) => suche(el, "ccp-auswahlfeld").find((f) => `${f.beschriftung}`.startsWith(name));

describe("Formular Tankung: aufklappbarer Bereich", () => {
  it("test_p16 AB-10 Land und Währung sind Auswahlfelder mit den Vorgaben, Tags ist mehrfach", async () => {
    const { el } = await bereit({ auswahllisten: VORGABEN });
    expect(eingabe(auswahlfeld(el, "Land")).value).toContain("(AT)");
    expect(eingabe(auswahlfeld(el, "Währung")).value).toContain("(CHF)");
    expect(auswahlfeld(el, "Tags").art).toBe("mehrfach");
    expect(suche(el, "summary").map((s) => s.textContent).join()).toContain("Land, Währung, Tags, Kommentar");
  });

  const ENTFALLEN = ["Angaben geschätzt", "Anzeige geschätzt", "km geschätzt", "Tankinhalt geschätzt", "Bordcomputer zurückgesetzt"];

  it("test_p16 A8 kein Schalter für geschätzte Angaben, es werden keine Merker gesetzt", async () => {
    const { el, aufrufe } = await bereit();
    for (const fehlt of ENTFALLEN) expect(schalter(el, fehlt), fehlt).toBeFalsy();
    await fuelle(el, GUELTIG);
    await sichern(el);
    expect(gesendet(aufrufe).merker ?? []).toEqual([]);
  });

  const HINWEIS = "Nur einen sicher richtigen Wert eintragen, im Zweifel leer lassen. Nach jedem Volltanken den Zähler im Fahrzeug zurücksetzen.";
  const offen = (knoten) => {
    for (let k = knoten; k; k = k.parentNode ?? k.host) {
      if (k.hidden || (k.localName === "details" && !k.open && knoten.localName !== "summary")) return false;
    }
    return true;
  };
  const hinweisZeigt = (el) => suche(el, "*").some((e) => e.textContent.replace(/\s+/g, " ").trim() === HINWEIS && offen(e));

  it("test_p16 A8 am Anzeigewert steht ein ⓘ, per Tastatur und Antippen erreichbar", async () => {
    const { el, aufrufe } = await bereit();
    const info = suche(el, "button, summary, [tabindex]").find(
      (e) => e.tabIndex >= 0 && /ⓘ|Hinweis|Info|Nur einen sicher/.test(`${e.textContent} ${e.getAttribute("aria-label") ?? ""}`),
    );
    expect(info, "ⓘ").toBeTruthy();
    info.focus();
    info.click();
    await ruhe(4);
    expect(hinweisZeigt(el)).toBe(true);
    expect(gesendet(aufrufe)).toBeUndefined();
  });

  async function aendern(merker) {
    const r = await rahmen({
      route: adr("tankungen"),
      rechte: RECHTE.beides,
      antworten: { tankungen: { eintraege: [tankung(1, { merker })] }, auswahllisten: VORGABEN },
      warteAuf: "Testwagen 1",
    });
    await ruhe(8);
    const taste = (name) => suche(r.el, "button").find((b) => b.getAttribute("aria-label") === name || b.textContent.trim() === name);
    energieEintrag(r.el).click();
    await ruhe(6);
    taste("Bearbeiten").click();
    await ruhe(8);
    return r;
  }

  it("test_p16 A8 beim Ändern bleiben gespeicherte Merker erhalten", async () => {
    const { el, aufrufe } = await aendern(["km_geschaetzt"]);
    expect(schalter(el, "Angaben geschätzt")).toBeFalsy();
    setze(el, "Kilometerstand", "1500");
    await ruhe(3);
    await sichern(el);
    expect(gesendet(aufrufe).merker ?? ["km_geschaetzt"]).toEqual(["km_geschaetzt"]);
  });

  const alte = [
    tankung(1, { waehrung: "CHF", land: "CH", original_betrag_cent: 5000, kurs_eur: "0.91", zeitpunkt: "2026-09-03T10:00:00+02:00" }),
    tankung(2, { waehrung: "CHF", land: "CH", original_betrag_cent: 5000, kurs_eur: "0.95", zeitpunkt: "2026-10-07T10:00:00+02:00" }),
  ];

  it("test_p16 AB-26 Fremdwährung: letzter Kurs derselben Währung mit Datum; Kurs 0 wird abgelehnt", async () => {
    const { el, aufrufe } = await bereit({ auswahllisten: VORGABEN, tankungen: { eintraege: alte } });
    await ruhe(6);
    expect(feld(el, "Kurs").value.replace(".", ",")).toBe("0,95");
    expect(text(el)).toContain("Zuletzt verwendet am 07.10.2026");
    await fuelle(el, { km: "5000", liter: "40" });
    const betrag = feld(el, "Gesamtpreis") ?? feld(el, "Originalbetrag");
    betrag.value = "60";
    betrag.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    betrag.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    setze(el, "Kurs", "0");
    await ruhe(3);
    await sichern(el);
    expect(gesendet(aufrufe)).toBeUndefined();
    setze(el, "Kurs", "1");
    await ruhe(3);
    await sichern(el);
    expect(gesendet(aufrufe)).toBeTruthy();
  });
});

describe("Sprung nach dem Speichern", () => {
  it("test_p17 AB-13 nach dem Speichern folgt „Energie“ mit Fahrzeug und „Gespeichert“; ein Befehl bei Doppeltippen", async () => {
    const { el, aufrufe } = await bereit();
    await fuelle(el, GUELTIG);
    speicherTaste(el).click();
    speicherTaste(el).click();
    await ruhe(10);
    expect(aufrufeVon(aufrufe, "tankung_speichern")).toHaveLength(1);
    expect(window.location.pathname).toBe(adr("tankungen/f1"));
    setzeRoute(el, window.location.pathname);
    await ruhe(8);
    expect(text(el)).toContain("Gespeichert");
  });

  it("test_p17 bei einem Fehler bleibt das Formular mit den Eingaben", async () => {
    window.history.pushState(null, "", adr("tanken"));
    const { el } = await bereit({ tankung_speichern: wirfFehler("unbekannt", "x") });
    await fuelle(el, GUELTIG);
    await sichern(el);
    expect(window.location.pathname).toBe(adr("tanken"));
    expect(feld(el, "Kilometerstand").value).toBe("5000");
  });
});

describe("Formular Kostenposten", () => {
  const ZEITRAUM = "Betrag gilt für einen Zeitraum";

  it("test_p18 AB-15 keine Tags", async () => {
    const { el } = await kostenDialog();
    expect(feld(el, "Tags")).toBeUndefined();
    expect(auswahlfeld(el, "Tags")).toBeUndefined();
    expect(suche(el, "summary").map((s) => s.textContent).join()).toContain("Positionen, Zeitraum, Werkstatt, Kommentar");
  });

  it.each([
    ["behoerde", true],
    ["versicherung", true],
    ["leasing_miete", true],
    ["dienstwagen", true],
    ["pflege", false],
    ["wartung", false],
    ["sonstiges", false],
  ])("test_p18 AB-16 Zeitraum-Schalter bei %s: %s", async (kategorie, da) => {
    const { el } = await kostenDialog();
    kategorieWaehlen(el, kategorie);
    await ruhe(4);
    expect(!!schalter(el, ZEITRAUM)).toBe(da);
    expect(feld(el, "von")).toBeUndefined();
  });

  it("test_p18 Kategoriewechsel leert den Zeitraum", async () => {
    const { el, aufrufe } = await kostenDialog();
    kategorieWaehlen(el, "versicherung");
    await ruhe(4);
    umschalten(schalter(el, ZEITRAUM));
    await ruhe(4);
    setze(el, "von", "2026-01-01");
    setze(el, "bis", "2026-12-31");
    kategorieWaehlen(el, "pflege");
    await ruhe(4);
    expect(feld(el, "von")).toBeUndefined();
    kostenFuellen(el, { bezeichnung: "Probe", betrag: "10" });
    await ruhe(3);
    kostenSpeichern(el);
    await ruhe(8);
    const w = aufrufeVon(aufrufe, "kostenposten_speichern")[0].werte;
    expect(w.leistung_von ?? null).toBeNull();
    expect(w.leistung_bis ?? null).toBeNull();
  });

  const vorschlaege = { kostenposten_vorschlaege: (n) => ({ werte: n.feld === "material" ? ["Motoröl"] : ["Werkstatt Muster"] }) };

  it("test_p18 AB-17 AB-18 ein Vorschlagsbefehl je Feld, keiner je Tastendruck, Material neu bei Fahrzeugwechsel", async () => {
    const { el, aufrufe } = await kostenDialog({ fahrzeuge: [benziner(1), benziner(2)], antworten: vorschlaege });
    const befehle = (f) => aufrufeVon(aufrufe, "kostenposten_vorschlaege").filter((a) => a.feld === f);
    positionHinzufuegen(el);
    await ruhe(4);
    const material = auswahlfeld(el, "Material");
    const werkstatt = auswahlfeld(el, "Durchgeführt von");
    expect(material?.art).toBe("frei");
    expect(werkstatt?.art).toBe("frei");
    await tippe(material, "Mo");
    await tippe(material, "Mot");
    await tippe(werkstatt, "We");
    await ruhe(4);
    expect(befehle("material")).toHaveLength(1);
    expect(befehle("durchgefuehrt_von")).toHaveLength(1);
    expect(befehle("material")[0].fahrzeug_id).toBe("f1");
    expect(befehle("durchgefuehrt_von")[0].fahrzeug_id).toBeUndefined();
    const dialog = suche(el, "ccp-dialog").at(-1);
    knopf(dialog, "Testwagen 2").click();
    await ruhe(8);
    expect(befehle("material").map((a) => a.fahrzeug_id)).toEqual(["f1", "f2"]);
  });

  it("test_p18 AB-19 AB-20 jede Position hat einen beschrifteten Kasten mit Bezeichnung und eigenem Betrag", async () => {
    const { el, aufrufe } = await kostenDialog();
    await posAnlegen(el, [
      { bezeichnung: "Öl", betrag: "40" },
      { bezeichnung: "Filter", betrag: "15" },
      { bezeichnung: "Rabatt", betrag: "-5" },
    ]);
    const gruppen = () => suche(el, '[role="group"]').filter((g) => /Position \d/.test(g.getAttribute("aria-label") ?? g.textContent));
    expect(gruppen()).toHaveLength(3);
    expect(posBetraege(el).map((b) => b.value)).toEqual(["40", "15", "-5"]);
    positionEntfernen(el, 1);
    await ruhe(4);
    expect(gruppen()).toHaveLength(2);
    expect(text(el)).toContain("Position 2");
    expect(text(el)).not.toContain("Position 3");
    // Bei Positionen gibt es kein oberes Betragsfeld (AB-19/AB-20).
    await kostenFuellen(el, { bezeichnung: "Service", betrag: null });
    await kostenSpeichern(el);
    const w = aufrufeVon(aufrufe, "kostenposten_speichern")[0].werte;
    expect(w.betrag_cent).toBe(3500);
    expect(w.positionen.map((p) => [p.bezeichnung, p.betrag_cent])).toEqual([["Öl", 4000], ["Rabatt", -500]]);
    for (const p of w.positionen) expect(Object.keys(p)).not.toContain("datum");
  });

  it("test_p18 nach dem Hinzufügen steht der Fokus in der neuen Bezeichnung", async () => {
    const { el } = await kostenDialog();
    positionHinzufuegen(el);
    await ruhe(4);
    let aktiv = document.activeElement;
    while (aktiv?.shadowRoot?.activeElement) aktiv = aktiv.shadowRoot.activeElement;
    expect(aktiv).toBe(positionsBezeichnungen(el).at(-1));
  });
});
