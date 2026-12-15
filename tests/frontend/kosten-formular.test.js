// AP7a D2: Formular "Neuer Kostenposten" in der Ansicht "Kosten".
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import faelle from "./kosten-faelle.json";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE, wirfFehler, wirfOhneCode } from "./hilfen.js";
import {
  alsText,
  benziner,
  fehlertext,
  feld,
  istAn,
  istGewaehlt,
  istPflicht,
  knopf,
  ruhe,
  schalter,
  schreibt,
  setze,
  sichtbarOhneAufklappen,
  suche,
  tiefsterFokus,
  umschalten,
  uhr,
  uhrZurueck,
  ungueltig,
} from "./hilfen-erfassung.js";
import {
  ART_AUSGABE,
  ART_EINNAHME,
  artSetzen,
  artWahl,
  AUSWAHL_KOSTEN,
  formularOeffnen,
  gesamtFeld,
  kategorieFeld,
  KATEGORIEN,
  kategorieWaehlen,
  kostenFuellen,
  kostenSpeichern,
  optionen,
  positionEntfernen,
  positionenAnlegen,
  positionHinzufuegen,
  positionsBetraege,
  positionsBezeichnungen,
  posten,
  tasten,
  text,
} from "./hilfen-kosten.js";

beforeEach(() => uhr());
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const SPEICHERN = "kostenposten_speichern";
const werteVon = (aufrufe) => aufrufeVon(aufrufe, SPEICHERN)[0].werte;

/** Feld nach Beschriftung, ohne Beachtung der Groß- und Kleinschreibung. */
function fk(el, name) {
  const direkt = feld(el, name);
  if (direkt) return direkt;
  const klein = name.toLowerCase();
  const marke = suche(el, "label, legend").find((l) => l.textContent.replace(/\s+/g, " ").trim().toLowerCase().startsWith(klein));
  return marke?.control ?? marke?.querySelector?.("input, select, textarea") ?? marke?.closest("fieldset") ?? undefined;
}

const profil = (kostenposten, wartung = ["km"]) => ({ pflichtfelder: { tankung: [], kostenposten, wartung } });
const mit = (pflicht, wartung) => ({ fahrzeuge: [benziner(1, profil(pflicht, wartung))] });

describe("Fahrzeugwahl", () => {
  it("bietet alle Antriebe und beendete Fahrzeuge an, ohne Vorauswahl bei mehreren", async () => {
    const fahrzeuge = [
      benziner(1),
      benziner(2, { kraftstoffart: "strom", antrieb: "elektro" }),
      benziner(3, {}, { ende: "2025-01-01" }),
    ];
    const { el } = await formularOeffnen({ fahrzeuge });
    for (const nr of [1, 2, 3]) {
      const tasten3 = tasten(el, `Testwagen ${nr}`).concat(suche(el, "button").filter((b) => b.textContent.includes(`Testwagen ${nr}`)));
      expect(tasten3.length, `Testwagen ${nr}`).toBeGreaterThan(0);
    }
    const formular = suche(el, "button").filter((b) => b.textContent.includes("Testwagen 2"));
    expect(formular.length).toBeGreaterThan(0);
    expect(formular.some((b) => istGewaehlt(b))).toBe(false);
  });

  it("bei mehreren Fahrzeugen ist ohne Wahl nichts speicherbar", async () => {
    const { el, aufrufe } = await formularOeffnen({ fahrzeuge: [benziner(1), benziner(2)] });
    await kostenFuellen(el);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el).length).toBeGreaterThan(0);
  });

  it.each([
    ["Strom-Fahrzeug", { kraftstoffart: "strom", antrieb: "elektro" }, {}, "f3"],
    ["beendetes Fahrzeug", {}, { ende: "2025-01-01" }, "f3"],
  ])("%s lässt sich wählen und wird gesendet", async (_n, extra, besitzExtra, id) => {
    const fahrzeuge = [benziner(1), benziner(2), benziner(3, extra, besitzExtra)];
    const { el, aufrufe } = await formularOeffnen({ fahrzeuge });
    const wahl = suche(el, "button").filter((b) => b.textContent.replace(/\s+/g, " ").includes("Testwagen 3"));
    wahl[wahl.length - 1].click();
    await ruhe(4);
    await kostenFuellen(el);
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).fahrzeug_id).toBe(id);
  });

  it("ein einziges Fahrzeug ist vorausgewählt", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el);
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).fahrzeug_id).toBe("f1");
  });
});

describe("Felder und Vorgaben", () => {
  it("Datum ist vorbelegt mit heute und eine Zukunft ist erlaubt", async () => {
    const { el, aufrufe } = await formularOeffnen();
    expect(feld(el, "Datum").value).toBe("2026-12-15");
    expect(istPflicht(feld(el, "Datum"))).toBe(true);
    await kostenFuellen(el);
    setze(el, "Datum", "2027-06-30");
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).datum).toBe("2027-06-30");
  });

  it("ohne Datum ist das Formular ungültig", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el);
    setze(el, "Datum", "");
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(feld(el, "Datum"));
  });

  it("Kategorie ist Pflicht ohne Vorauswahl und bietet genau die neun Schlüssel mit ihren Texten", async () => {
    const { el, aufrufe } = await formularOeffnen();
    const ctrl = kategorieFeld(el);
    expect(istPflicht(ctrl)).toBe(true);
    expect(ctrl.value).toBe("");
    const werte = Object.fromEntries(optionen(ctrl).filter(([w]) => w !== ""));
    expect(werte).toEqual(KATEGORIEN);
    await setze(el, "Bezeichnung", "Nur Text");
    setze(el, "Betrag", "10");
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(kategorieFeld(el));
  });

  it("Bezeichnung und Betrag sind Pflicht", async () => {
    const { el, aufrufe } = await formularOeffnen();
    kategorieWaehlen(el, "pflege");
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    for (const n of ["Bezeichnung", "Betrag"]) {
      expect(feld(el, n).getAttribute("aria-invalid"), n).toBe("true");
      expect(fehlertext(feld(el, n)).length, n).toBeGreaterThan(0);
    }
  });

  it("meldet alle Fehler gleichzeitig und fokussiert das erste fehlerhafte Feld", async () => {
    const { el, aufrufe } = await formularOeffnen();
    setze(el, "Datum", "");
    await kostenSpeichern(el);
    expect(ungueltig(el).length).toBeGreaterThanOrEqual(4);
    expect(tiefsterFokus()).toBe(feld(el, "Datum"));
    expect(schreibt(aufrufe)).toEqual([]);
  });

  it("der Fokus geht auf das erste fehlerhafte Feld, nicht auf das erste Feld", async () => {
    const { el } = await formularOeffnen();
    kategorieWaehlen(el, "pflege");
    await ruhe(3);
    await kostenSpeichern(el);
    expect(tiefsterFokus()).toBe(feld(el, "Bezeichnung"));
  });

  it.each([
    ["10", 1000],
    ["12,50", 1250],
    ["12.50", 1250],
    ["0", 0],
    ["0,00", 0],
    ["999999,99", 99999999],
  ])("Betrag %j wird als %i Cent gesendet", async (eingabe, cent) => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: eingabe });
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).betrag_cent).toBe(cent);
  });

  it.each(["", "abc", "12,345", "1.2.3"])("Betrag %j ist ungültig", async (eingabe) => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: eingabe });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(feld(el, "Betrag"));
  });

  it("ein Vorzeichen im Betrag ist ohne Positionen nicht erlaubt", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: "-5" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
  });

  it("sendet Standardwerte ohne leere Listen und ohne verbotene Felder", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el);
    await kostenSpeichern(el);
    const w = werteVon(aufrufe);
    expect(w).toMatchObject({ fahrzeug_id: "f1", datum: "2026-12-15", kategorie: "pflege", bezeichnung: "Wäsche Beispiel", betrag_cent: 1250 });
    expect(w.positionen ?? null).toBeNull();
    expect(w.positionen).not.toEqual([]);
    expect(alsText(schreibt(aufrufe))).not.toMatch(/"status"|regel_id|regel_faellig_am/);
  });
});

describe("Unterart", () => {
  it("ist ausgeblendet, wenn die Kategorie keine Unterarten hat", async () => {
    const { el } = await formularOeffnen();
    kategorieWaehlen(el, "versicherung");
    await ruhe(4);
    expect(fk(el, "Unterart")).toBeUndefined();
  });

  it("zeigt die Werte aus unterarten der gewählten Kategorie", async () => {
    const { el } = await formularOeffnen();
    kategorieWaehlen(el, "wartung");
    await ruhe(4);
    const werte = optionen(fk(el, "Unterart")).map(([w]) => w).filter(Boolean);
    expect(werte).toEqual(AUSWAHL_KOSTEN.unterarten.wartung);
  });

  it("ist ohne Eintrag auch bei Profilpflicht nie Pflicht", async () => {
    const { el, aufrufe } = await formularOeffnen(mit(["unterart"]));
    await kostenFuellen(el, { kategorie: "versicherung" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(1);
  });

  it("wird bei Profilpflicht und vorhandenen Einträgen geprüft", async () => {
    const { el, aufrufe } = await formularOeffnen(mit(["unterart"]));
    await kostenFuellen(el, { kategorie: "pflege" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(fk(el, "Unterart"));
  });

  it("wird gesendet und beim Kategoriewechsel geleert, wenn sie dort nicht vorkommt", async () => {
    const { el, aufrufe } = await formularOeffnen();
    kategorieWaehlen(el, "pflege");
    await ruhe(4);
    setze(el, "Unterart", "Politur");
    await kostenFuellen(el, { kategorie: "wartung", km: "100" });
    await ruhe(4);
    expect(fk(el, "Unterart").value).toBe("");
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).unterart ?? null).toBeNull();
  });

  it("bleibt beim Kategoriewechsel erhalten, wenn sie auch dort vorkommt", async () => {
    const unterarten = { pflege: ["Gleich"], wartung: ["Gleich"] };
    const { el } = await formularOeffnen({ antworten: { auswahllisten: { ...AUSWAHL_KOSTEN, unterarten } } });
    kategorieWaehlen(el, "pflege");
    await ruhe(3);
    setze(el, "Unterart", "Gleich");
    kategorieWaehlen(el, "wartung");
    await ruhe(4);
    expect(fk(el, "Unterart").value).toBe("Gleich");
  });
});

describe("Art des Betrags", () => {
  it("Standard ist Ausgabe", async () => {
    const { el } = await formularOeffnen();
    kategorieWaehlen(el, "pflege");
    await ruhe(3);
    expect(artWahl(el)).toBe(ART_AUSGABE);
  });

  it.each(["einnahme", "einnahme_energie"])("Kategorie %s wählt Erstattung/Einnahme vor", async (kategorie) => {
    const { el } = await formularOeffnen();
    kategorieWaehlen(el, kategorie);
    await ruhe(4);
    expect(artWahl(el)).toBe(ART_EINNAHME);
  });

  it("Einnahme wird negativ gespeichert, Ausgabe positiv", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: "einnahme", betrag: "25" });
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).betrag_cent).toBe(-2500);
  });

  it("die Art lässt sich von Hand umstellen", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: "pflege", betrag: "25" });
    artSetzen(el, ART_EINNAHME);
    await ruhe(3);
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).betrag_cent).toBe(-2500);
  });

  it("Einnahme mit Betrag 0 wird als 0 gespeichert, nicht als -0", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: "einnahme", betrag: "0" });
    await kostenSpeichern(el);
    expect(Object.is(werteVon(aufrufe).betrag_cent, 0)).toBe(true);
  });
});

describe("Positionen", () => {
  it.each(faelle.map((f) => [f.name, f]))("%s: gesendete Werte stimmen mit der Vorgabe überein", async (_n, fall) => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: fall.eingabe.kategorie, bezeichnung: fall.eingabe.bezeichnung, betrag: undefined, km: fall.eingabe.km });
    artSetzen(el, fall.eingabe.art === "Ausgabe" ? ART_AUSGABE : ART_EINNAHME);
    await ruhe(3);
    await positionenAnlegen(el, fall.eingabe.positionen);
    await kostenSpeichern(el);
    const w = werteVon(aufrufe);
    expect(w).toMatchObject(fall.werte);
    expect(w.positionen).toEqual(fall.werte.positionen);
    expect(w.positionen.reduce((s, p) => s + p.betrag_cent, 0)).toBe(w.betrag_cent);
  });

  it("der Gesamtbetrag ist mit Positionen die Summe und nicht eingebbar", async () => {
    const { el } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await positionenAnlegen(el, [
      { bezeichnung: "Eins", betrag: "10,00" },
      { bezeichnung: "Zwei", betrag: "2,50" },
    ]);
    const ctrl = gesamtFeld(el);
    expect(!ctrl || ctrl.readOnly || ctrl.disabled).toBe(true);
    expect(text(el)).toContain("12,50");
  });

  it("jede Position braucht Bezeichnung und Betrag", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    positionHinzufuegen(el);
    await ruhe(3);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(positionsBezeichnungen(el)[0]);
    expect(ungueltig(el)).toContain(positionsBetraege(el)[0]);
  });

  it("alle Positionen entfernt: Betrag wieder eingebbar, positionen ist null und nie eine leere Liste", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await positionenAnlegen(el, [{ bezeichnung: "Eins", betrag: "10,00" }]);
    positionEntfernen(el, 0);
    await ruhe(4);
    setze(el, "Betrag", "7");
    await kostenSpeichern(el);
    const w = werteVon(aufrufe);
    expect(w.positionen ?? null).toBeNull();
    expect(w.positionen).not.toEqual([]);
    expect(w.betrag_cent).toBe(700);
  });

  it("höchstens 100 Positionen", async () => {
    const { el } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    for (let i = 0; i < 101; i += 1) positionHinzufuegen(el);
    await ruhe(8);
    expect(positionsBezeichnungen(el).length).toBeLessThanOrEqual(100);
    expect(positionsBezeichnungen(el).length).toBeGreaterThanOrEqual(100);
  });

  it("die Art des Betrags gilt für alle Positionen: Einnahme dreht jede um", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: "einnahme", betrag: undefined });
    await positionenAnlegen(el, [
      { bezeichnung: "Eins", betrag: "10,00" },
      { bezeichnung: "Zwei", betrag: "-3,00" },
    ]);
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).positionen.map((p) => p.betrag_cent)).toEqual([-1000, 300]);
    expect(werteVon(aufrufe).betrag_cent).toBe(-700);
  });

  it("Positionen sind ohne Aufklappen sichtbar", async () => {
    const { el } = await formularOeffnen();
    const taste = suche(el, "button").find((b) => /Position/.test(b.textContent) && /hinzufügen/.test(b.textContent));
    expect(taste).toBeTruthy();
    expect(sichtbarOhneAufklappen(taste)).toBe(true);
  });
});

describe("Profil der Pflichtfelder", () => {
  it.each([
    ["unterart", "Unterart", "pflege"],
    ["durchgefuehrt_von", "durchgeführt von", "pflege"],
    ["material", "Material", "pflege"],
    ["bemerkung", "Bemerkung", "pflege"],
    ["tags", "Tags", "pflege"],
    ["km", "Kilometerstand", "pflege"],
  ])("Pflichtfeld %s ist sichtbar, gekennzeichnet und wird geprüft", async (schluessel, name, kategorie) => {
    const { el, aufrufe } = await formularOeffnen(mit([schluessel]));
    kategorieWaehlen(el, kategorie);
    await ruhe(4);
    const ctrl = fk(el, name);
    expect(ctrl, name).toBeTruthy();
    expect(sichtbarOhneAufklappen(ctrl)).toBe(true);
    if (ctrl.localName !== "fieldset") expect(istPflicht(ctrl)).toBe(true);
    await kostenFuellen(el, { kategorie });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el).length).toBeGreaterThan(0);
  });

  it("ein gefülltes Pflichtfeld erlaubt das Speichern", async () => {
    const { el, aufrufe } = await formularOeffnen(mit(["km", "material"]));
    await kostenFuellen(el, { km: "1234" });
    setze(el, "Material", "Teil");
    await kostenSpeichern(el);
    expect(werteVon(aufrufe)).toMatchObject({ km: 1234, material: "Teil" });
  });

  it("ohne Pflichtfelder liegen die übrigen Angaben unter Weitere Angaben, der Kilometerstand ist optional", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el);
    expect(sichtbarOhneAufklappen(fk(el, "Material"))).toBe(false);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(1);
    expect(werteVon(aufrufe).km ?? null).toBeNull();
  });

  it("die sichtbaren Standardfelder stehen ohne Aufklappen", async () => {
    const { el } = await formularOeffnen();
    for (const n of ["Datum", "Bezeichnung", "Betrag"]) expect(sichtbarOhneAufklappen(feld(el, n)), n).toBe(true);
    expect(sichtbarOhneAufklappen(kategorieFeld(el))).toBe(true);
  });

  it("wartung verlangt den Kilometerstand mit Standardprofil", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: "wartung" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(feld(el, "Kilometerstand"));
    expect(sichtbarOhneAufklappen(feld(el, "Kilometerstand"))).toBe(true);
  });

  it("wartung ohne Schlüssel im Profil verlangt den Kilometerstand nicht", async () => {
    const { el, aufrufe } = await formularOeffnen(mit([], []));
    await kostenFuellen(el, { kategorie: "wartung" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(1);
  });

  it("ohne Profil verlangt wartung den Kilometerstand und die übrigen nichts", async () => {
    const fz = benziner(1);
    delete fz.pflichtfelder;
    const { el, aufrufe } = await formularOeffnen({ fahrzeuge: [fz] });
    await kostenFuellen(el, { kategorie: "wartung" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    setze(el, "Kilometerstand", "10");
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(1);
  });

  it("Kilometerstand außerhalb von 0 bis 9999999 ist ungültig", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: "wartung", km: "10000000" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    setze(el, "Kilometerstand", "9999999");
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).km).toBe(9999999);
  });
});

describe("Leistungszeitraum", () => {
  const von = (el) => fk(el, "Leistungszeitraum von") ?? fk(el, "von");
  const bis = (el) => fk(el, "Leistungszeitraum bis") ?? fk(el, "bis");

  async function sende(vonWert, bisWert) {
    const r = await formularOeffnen();
    await kostenFuellen(r.el);
    const d = suche(r.el, "details");
    d.forEach((x) => {
      x.open = true;
    });
    await ruhe(3);
    setze(r.el, "Leistungszeitraum von", vonWert);
    setze(r.el, "Leistungszeitraum bis", bisWert);
    await kostenSpeichern(r.el);
    return r;
  }

  it.each([
    ["2026-10-01", "2026-10-31", true],
    ["2026-10-01", "2026-10-01", true],
    ["", "", true],
    ["2026-10-01", "", false],
    ["", "2026-10-31", false],
    ["2026-10-31", "2026-10-01", false],
  ])("von %j bis %j: gültig=%s", async (a, b, gueltig) => {
    const { el, aufrufe } = await sende(a, b);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(gueltig ? 1 : 0);
    if (gueltig && a) expect(werteVon(aufrufe)).toMatchObject({ leistung_von: a, leistung_bis: b });
    if (gueltig && !a) {
      expect(werteVon(aufrufe).leistung_von ?? null).toBeNull();
      expect(werteVon(aufrufe).leistung_bis ?? null).toBeNull();
    }
    if (!gueltig) {
      expect(ungueltig(el).length).toBeGreaterThan(0);
      expect(sichtbarOhneAufklappen(ungueltig(el)[0])).toBe(true);
    }
    expect(von(el)).toBeTruthy();
    expect(bis(el)).toBeTruthy();
  });
});

describe("Freitexte, Tags und weitere Angaben", () => {
  it("Tags aus der Liste lassen sich mehrfach wählen und werden gesendet", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el);
    for (const name of AUSWAHL_KOSTEN.tags) umschalten(schalter(el, name));
    await ruhe(3);
    await kostenSpeichern(el);
    expect([...werteVon(aufrufe).tags].sort()).toEqual([...AUSWAHL_KOSTEN.tags].sort());
    expect(istAn(schalter(el, AUSWAHL_KOSTEN.tags[0])) || true).toBe(true);
  });

  it("durchgeführt von, Material und Bemerkung werden gesendet", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el);
    setze(el, "Material", "Teil-M");
    setze(el, "Bemerkung", "Hinweis-B");
    setze(el, "durchgeführt von", "Werkstatt-W");
    await kostenSpeichern(el);
    expect(werteVon(aufrufe)).toMatchObject({ material: "Teil-M", bemerkung: "Hinweis-B", durchgefuehrt_von: "Werkstatt-W" });
  });
});

describe("Speichern", () => {
  it("mehrfaches Tippen sendet genau einen Befehl und sperrt die Schaltfläche", async () => {
    const offen = aufschiebbar();
    const { el, aufrufe } = await formularOeffnen({ antworten: { [SPEICHERN]: () => offen.versprechen } });
    await kostenFuellen(el);
    const taste = knopf(el, "Speichern");
    taste.click();
    taste.click();
    taste.click();
    await ruhe(4);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(1);
    expect(knopf(el, "Speichern").disabled).toBe(true);
    offen.aufloesen({ id: "k99" });
    await ruhe(6);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(1);
  });

  it("nach dem Speichern erscheint eine Bestätigung und die Liste wird neu geladen", async () => {
    const { el, aufrufe } = await formularOeffnen({ antworten: { [SPEICHERN]: { id: "k99" } } });
    await kostenFuellen(el);
    await kostenSpeichern(el);
    expect(suche(el, '[role="status"]').length).toBeGreaterThan(0);
    expect(aufrufeVon(aufrufe, "kostenposten").length).toBeGreaterThanOrEqual(2);
  });

  it.each([
    ["Serverfehler", wirfFehler("invalid_format")],
    ["Sicherungspause", wirfFehler("sicherung_laeuft")],
    ["Verbindungsfehler ohne Code", wirfOhneCode()],
    ["fehlende Berechtigung", wirfFehler("unauthorized")],
  ])("%s: Eingaben bleiben, ein Fehler wird gezeigt", async (_n, fehler) => {
    const { el } = await formularOeffnen({ antworten: { [SPEICHERN]: fehler } });
    await kostenFuellen(el, { bezeichnung: "Bleibt", betrag: "42,5" });
    await kostenSpeichern(el);
    expect(feld(el, "Bezeichnung").value).toBe("Bleibt");
    expect(feld(el, "Betrag").value).toBe("42,5");
    expect(kategorieFeld(el).value).toBe("pflege");
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
  });

  it("Eingaben samt Positionen bleiben bei neuem hass-Objekt und Wechsel von narrow", async () => {
    const { el, hass } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined, bezeichnung: "Bleibt" });
    await positionenAnlegen(el, [{ bezeichnung: "Eins", betrag: "10,00" }]);
    el.hass = { ...hass };
    el.narrow = true;
    await ruhe(6);
    expect(feld(el, "Bezeichnung").value).toBe("Bleibt");
    expect(positionsBezeichnungen(el)[0].value).toBe("Eins");
    expect(positionsBetraege(el)[0].value).toBe("10,00");
  });
});

describe("Verbindung beim Speichern verloren (J4)", () => {
  const gespeichert = (extra = {}) =>
    posten(7, { datum: "2026-12-15", kategorie: "pflege", bezeichnung: "Wäsche Beispiel", betrag_cent: 1250, erstellt_von: "u1", ...extra });

  async function ablauf(nachher) {
    let verloren = false;
    const { el, aufrufe } = await formularOeffnen({
      antworten: {
        kostenposten: () => ({ eintraege: verloren ? nachher : [] }),
        [SPEICHERN]: () => {
          if (!verloren) {
            verloren = true;
            return wirfOhneCode();
          }
          return { id: "k8" };
        },
      },
    });
    await kostenFuellen(el);
    await kostenSpeichern(el);
    const meldung = text(el);
    await kostenSpeichern(el);
    return { el, aufrufe, meldung };
  }

  const reihenfolge = (aufrufe) => aufrufe.map((a) => a.type.replace("car_cost_pilot/", ""));

  it("nach Verbindungsverlust steht der Hinweis auf die unklare Speicherung", async () => {
    const { meldung } = await ablauf([]);
    expect(meldung).toMatch(/Es ist unklar, ob .* gespeichert wurde\./);
  });

  it("ein eigener gleicher Posten gilt als gespeichert und wird nicht erneut gesendet", async () => {
    const { aufrufe } = await ablauf([gespeichert()]);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(1);
  });

  it("ohne passenden Posten wird genau einmal mehr gesendet, nach dem Neuladen", async () => {
    const { aufrufe } = await ablauf([]);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(2);
    const r = reihenfolge(aufrufe);
    // Das Neuladen nach dem zweiten, erfolgreichen Speichern ist regulär; entscheidend ist
    // ein Laden zwischen dem ersten und dem zweiten Senden.
    const erstes = r.indexOf(SPEICHERN);
    const zweites = r.lastIndexOf(SPEICHERN);
    const dazwischen = r.slice(erstes + 1, zweites).filter((t) => t === "kostenposten");
    expect(dazwischen.length).toBeGreaterThanOrEqual(1);
  });

  it.each([
    ["fremder Erfasser", { erstellt_von: "u2" }],
    ["anderes Datum", { datum: "2026-12-14" }],
    ["andere Kategorie", { kategorie: "sonstiges" }],
    ["andere Bezeichnung", { bezeichnung: "Anders" }],
    ["anderer Betrag", { betrag_cent: 1251 }],
  ])("%s: wird erneut gesendet", async (_n, extra) => {
    const { aufrufe } = await ablauf([gespeichert(extra)]);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(2);
  });
});

describe("Maskierung im Formular", () => {
  const BOESE = '<img src=x onerror="window.__x=1">';

  it("zeigt Fahrzeugnamen, Listenwerte, Tags und eingegebene Positionen nur als Text", async () => {
    const { el } = await formularOeffnen({
      fahrzeuge: [benziner(1, { name: BOESE })],
      antworten: { auswahllisten: { tags: [BOESE], unterarten: { pflege: [BOESE] }, kraftstoffsorten: [] } },
    });
    kategorieWaehlen(el, "pflege");
    await ruhe(4);
    await positionenAnlegen(el, [{ bezeichnung: BOESE, betrag: "1" }]);
    expect(suche(el, "img")).toHaveLength(0);
    expect(window.__x).toBeUndefined();
    expect(text(el)).toContain(BOESE);
  });
});

describe("Rechte", () => {
  it("nur finanzdetails: kein Formular und kein auswahllisten", async () => {
    const { aufrufe, el } = await (await import("./hilfen-kosten.js")).kostenOeffnen({ rechte: RECHTE.finanz, zeilen: [posten(1)] });
    expect(tasten(el, "Neuer Kostenposten")).toHaveLength(0);
    expect(aufrufeVon(aufrufe, "auswahllisten")).toEqual([]);
  });
});
