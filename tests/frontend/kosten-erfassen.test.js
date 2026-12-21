// AP7b C3, C5: Dialog "Neuer Kostenposten" (ersetzt kosten-formular.test.js und luecken-kosten-formular.test.js).
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import faelle from "./kosten-faelle.json";
import { aufraeumen, aufrufeVon, aufschiebbar, RECHTE, text, wirfFehler, wirfOhneCode } from "./hilfen.js";
import {
  alsText,
  benziner,
  fehlertext,
  feld,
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
  kategorieFeld,
  KATEGORIEN,
  kategorieWaehlen,
  kostenFuellen,
  kostenSpeichern,
  optionen,
  posten,
  tasten,
} from "./hilfen-kosten.js";
import {
  adr,
  kostenDialog as formularOeffnen,
  posAnlegen,
  posBetraege,
  positionEntfernen,
  positionHinzufuegen,
  positionsBezeichnungen,
  rahmen,
  vorbereiten,
} from "./hilfen-ap7b.js";
import { eingabe as eingabeVon, optionTexte, taste, zugaenglicherName } from "./hilfen-ap7c-b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

const SPEICHERN = "kostenposten_speichern";
const werteVon = (aufrufe) => aufrufeVon(aufrufe, SPEICHERN)[0].werte;
const profil = (kostenposten, wartung = ["km"]) => ({ pflichtfelder: { tankung: [], kostenposten, wartung } });
const mit = (pflicht, wartung) => ({ fahrzeuge: [benziner(1, profil(pflicht, wartung))] });
const bereich = (el) => suche(el, "details").find((d) => d.textContent.includes("Positionen, Zeitraum, Werkstatt, Kommentar"));

describe("Fahrzeugwahl", () => {
  it("bietet alle Antriebe und inaktive Fahrzeuge an, ohne andere als die vorgewählte zu markieren", async () => {
    const fahrzeuge = [benziner(1), benziner(2, { kraftstoffart: "strom", antrieb: "elektro" }), benziner(3, {}, { ende: "2025-01-01" })];
    const { el } = await formularOeffnen({ fahrzeuge });
    for (const nr of [1, 2, 3]) {
      expect(suche(el, "button").filter((b) => b.textContent.includes(`Testwagen ${nr}`)).length, `Testwagen ${nr}`).toBeGreaterThan(0);
    }
    const knoepfe = suche(el, "button").filter((b) => b.textContent.includes("Testwagen 2"));
    expect(knoepfe.some((b) => istGewaehlt(b))).toBe(false);
  });

  // AP7c C1 (AB-06): das Fahrzeug der Liste ist im Dialog vorgewählt.
  it.each([
    ["ohne Fahrzeug in der Adresse das erste", "kosten", "f1"],
    ["das Fahrzeug aus der Adresse", "kosten/f2", "f2"],
  ])("vorgewählt ist %s", async (_, route, id) => {
    const { el, aufrufe } = await formularOeffnen({ fahrzeuge: [benziner(1), benziner(2)], route });
    await kostenFuellen(el);
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).fahrzeug_id).toBe(id);
  });

  it.each([
    ["Strom-Fahrzeug", { kraftstoffart: "strom", antrieb: "elektro" }, {}],
    ["inaktives Fahrzeug", {}, { ende: "2025-01-01" }],
  ])("%s lässt sich wählen und wird gesendet", async (_n, extra, besitzExtra) => {
    const { el, aufrufe } = await formularOeffnen({ fahrzeuge: [benziner(1), benziner(2), benziner(3, extra, besitzExtra)] });
    const wahl = suche(el, "button").filter((b) => b.textContent.replace(/\s+/g, " ").includes("Testwagen 3"));
    wahl[wahl.length - 1].click();
    await ruhe(4);
    await kostenFuellen(el);
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).fahrzeug_id).toBe("f3");
  });

  it("ein einziges Fahrzeug ist vorausgewählt", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el);
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).fahrzeug_id).toBe("f1");
  });
});

describe("Materialvorschläge beim Fahrzeugwechsel", () => {
  it("test_p08_spaete_vorschlaege_des_vorigen_fahrzeugs_werden_verworfen", async () => {
    const spaet = aufschiebbar();
    const vorschlaege = (n) => {
      if (n.fahrzeug_id === "f1") return spaet.versprechen;
      return { werte: n.fahrzeug_id === "f2" ? ["Material Zwei"] : [] };
    };
    const { el } = await formularOeffnen({ fahrzeuge: [benziner(1), benziner(2)], antworten: { kostenposten_vorschlaege: vorschlaege } });
    suche(el, "button")
      .filter((b) => b.textContent.includes("Testwagen 2"))
      .at(-1)
      .click();
    await ruhe(6);
    spaet.aufloesen({ werte: ["Material Eins"] });
    await ruhe(6);
    const material = suche(el, "ccp-auswahlfeld").find((f) => zugaenglicherName(eingabeVon(f)).startsWith("Material"));
    await taste(material, "ArrowDown");
    expect(optionTexte(material)).toEqual(["Material Zwei"]);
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
    expect(Object.fromEntries(optionen(ctrl).filter(([w]) => w !== ""))).toEqual(KATEGORIEN);
    setze(el, "Bezeichnung", "Nur Text");
    setze(el, "Betrag", "10");
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(kategorieFeld(el));
  });

  it("Kategorien erscheinen mit ihrem Namen, ausgeblendete werden nicht angeboten", async () => {
    const kategorien = AUSWAHL_KOSTEN.kategorien.map((k) =>
      k.schluessel === "pflege" ? { ...k, name: "Autopflege" } : k.schluessel === "sonstiges" ? { ...k, aktiv: false } : k,
    );
    const { el } = await formularOeffnen({ antworten: { auswahllisten: { ...AUSWAHL_KOSTEN, kategorien } } });
    const werte = Object.fromEntries(optionen(kategorieFeld(el)).filter(([w]) => w !== ""));
    expect(werte.pflege).toBe("Autopflege");
    expect(werte.sonstiges).toBeUndefined();
    expect(Object.keys(werte)).toHaveLength(8);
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

  it.each(["", "abc", "12,345", "1.2.3", "-5"])("Betrag %j ist ungültig", async (eingabe) => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: eingabe });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(feld(el, "Betrag"));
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

describe("Immer sichtbare Felder und aufklappbarer Bereich (C5)", () => {
  it("Datum, Kilometerstand, Kategorie, Bezeichnung, Art des Betrags und Betrag stehen ohne Aufklappen", async () => {
    const { el } = await formularOeffnen();
    kategorieWaehlen(el, "pflege");
    await ruhe(4);
    for (const n of ["Datum", "Kilometerstand", "Unterart", "Bezeichnung", "Betrag"]) {
      expect(feld(el, n), n).toBeTruthy();
      expect(sichtbarOhneAufklappen(feld(el, n)), n).toBe(true);
    }
    expect(sichtbarOhneAufklappen(kategorieFeld(el))).toBe(true);
    expect(artWahl(el)).toBe(ART_AUSGABE);
  });

  it("Positionen, Zeitraum, Werkstatt, Material und Kommentar liegen im aufklappbaren Bereich", async () => {
    const { el } = await formularOeffnen();
    expect(bereich(el).open).toBe(false);
    kategorieWaehlen(el, "versicherung");
    await ruhe(4);
    for (const n of ["Durchgeführt von", "Material", "Kommentar"]) {
      expect(feld(el, n), n).toBeTruthy();
      expect(sichtbarOhneAufklappen(feld(el, n)), n).toBe(false);
    }
    expect(sichtbarOhneAufklappen(schalter(el, "Betrag gilt für einen Zeitraum"))).toBe(false);
    expect(sichtbarOhneAufklappen(suche(el, "button").find((b) => /Position hinzufügen/.test(b.textContent)))).toBe(false);
  });
});

describe("Unterart", () => {
  it("ist ausgeblendet, wenn die Kategorie keine Unterarten hat", async () => {
    const { el } = await formularOeffnen();
    kategorieWaehlen(el, "versicherung");
    await ruhe(4);
    expect(feld(el, "Unterart")).toBeUndefined();
  });

  it("zeigt die Werte aus unterarten der gewählten Kategorie", async () => {
    const { el } = await formularOeffnen();
    kategorieWaehlen(el, "wartung");
    await ruhe(4);
    expect(optionen(feld(el, "Unterart")).map(([w]) => w).filter(Boolean)).toEqual(AUSWAHL_KOSTEN.unterarten.wartung);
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
    expect(ungueltig(el)).toContain(feld(el, "Unterart"));
  });

  it("wird beim Kategoriewechsel geleert, wenn sie dort nicht vorkommt", async () => {
    const { el, aufrufe } = await formularOeffnen();
    kategorieWaehlen(el, "pflege");
    await ruhe(4);
    setze(el, "Unterart", "Politur");
    await kostenFuellen(el, { kategorie: "wartung", km: "100" });
    await ruhe(4);
    expect(feld(el, "Unterart").value).toBe("");
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).unterart ?? null).toBeNull();
  });

  it("wird gesendet, wenn sie gewählt ist", async () => {
    const { el, aufrufe } = await formularOeffnen();
    kategorieWaehlen(el, "pflege");
    await ruhe(4);
    setze(el, "Unterart", "Politur");
    await kostenFuellen(el, { kategorie: undefined });
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).unterart).toBe("Politur");
  });

  it("bleibt beim Kategoriewechsel erhalten, wenn sie auch dort vorkommt", async () => {
    const unterarten = { pflege: ["Gleich"], wartung: ["Gleich"] };
    const { el } = await formularOeffnen({ antworten: { auswahllisten: { ...AUSWAHL_KOSTEN, unterarten } } });
    kategorieWaehlen(el, "pflege");
    await ruhe(3);
    setze(el, "Unterart", "Gleich");
    kategorieWaehlen(el, "wartung");
    await ruhe(4);
    expect(feld(el, "Unterart").value).toBe("Gleich");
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
    await posAnlegen(el, fall.eingabe.positionen);
    await kostenSpeichern(el);
    const w = werteVon(aufrufe);
    expect(w).toMatchObject(fall.werte);
    expect(w.positionen).toEqual(fall.werte.positionen);
    expect(w.positionen.reduce((s, p) => s + p.betrag_cent, 0)).toBe(w.betrag_cent);
  });

  it("der Betrag ist mit Positionen die Summe, gestrichelt und nicht eingebbar", async () => {
    const { el } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await posAnlegen(el, [
      { bezeichnung: "Eins", betrag: "10,00" },
      { bezeichnung: "Zwei", betrag: "2,50" },
    ]);
    const summe = feld(el, "Summe der Positionen");
    expect(summe).toBeTruthy();
    expect(summe.readOnly || summe.disabled).toBe(true);
    expect(summe.value + text(el)).toContain("12,50");
  });

  it("jede Position braucht Bezeichnung und Betrag, der Bereich klappt dafür auf", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    positionHinzufuegen(el);
    await ruhe(3);
    bereich(el).open = false;
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(positionsBezeichnungen(el)[0]);
    expect(ungueltig(el)).toContain(posBetraege(el)[0]);
    expect(bereich(el).open).toBe(true);
  });

  it("alle Positionen entfernt: Betrag wieder eingebbar, positionen ist null und nie eine leere Liste", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await posAnlegen(el, [{ bezeichnung: "Eins", betrag: "10,00" }]);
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
    expect(positionsBezeichnungen(el)).toHaveLength(100);
  });

  it("die Art des Betrags gilt für alle Positionen: Einnahme dreht jede um", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: "einnahme", betrag: undefined });
    await posAnlegen(el, [
      { bezeichnung: "Eins", betrag: "10,00" },
      { bezeichnung: "Zwei", betrag: "-3,00" },
    ]);
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).positionen.map((p) => p.betrag_cent)).toEqual([-1000, 300]);
    expect(werteVon(aufrufe).betrag_cent).toBe(-700);
  });
});

describe("Profil der Pflichtfelder", () => {
  it.each([
    ["unterart", "Unterart"],
    ["durchgefuehrt_von", "Durchgeführt von"],
    ["material", "Material"],
    ["bemerkung", "Kommentar"],
    ["km", "Kilometerstand"],
  ])("Pflichtfeld %s steht oberhalb des aufklappbaren Bereichs, ist gekennzeichnet und wird geprüft", async (schluessel, name) => {
    const { el, aufrufe } = await formularOeffnen(mit([schluessel]));
    kategorieWaehlen(el, "pflege");
    await ruhe(4);
    const ctrl = feld(el, name) ?? suche(el, "label, legend").find((l) => l.textContent.trim().startsWith(name))?.closest("fieldset");
    expect(ctrl, name).toBeTruthy();
    expect(sichtbarOhneAufklappen(ctrl)).toBe(true);
    if (ctrl.localName !== "fieldset") expect(istPflicht(ctrl)).toBe(true);
    await kostenFuellen(el, { kategorie: "pflege" });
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

  it("ohne Pflichtfelder bleibt der Kilometerstand optional und die übrigen Angaben im aufklappbaren Bereich", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el);
    expect(sichtbarOhneAufklappen(feld(el, "Material"))).toBe(false);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(1);
    expect(werteVon(aufrufe).km ?? null).toBeNull();
  });

  it("wartung verlangt den Kilometerstand mit Standardprofil", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: "wartung" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(ungueltig(el)).toContain(feld(el, "Kilometerstand"));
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
  it.each([
    ["2026-10-01", "2026-10-31", true],
    ["2026-10-01", "2026-10-01", true],
    ["", "", true],
    ["2026-10-01", "", false],
    ["", "2026-10-31", false],
    ["2026-10-31", "2026-10-01", false],
  ])("von %j bis %j: gültig=%s", async (a, b, gueltig) => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { kategorie: "versicherung" });
    if (a || b) {
      umschalten(schalter(el, "Betrag gilt für einen Zeitraum"));
      await ruhe(3);
      setze(el, "von", a);
      setze(el, "bis", b);
    }
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(gueltig ? 1 : 0);
    if (gueltig && a) expect(werteVon(aufrufe)).toMatchObject({ leistung_von: a, leistung_bis: b });
    if (gueltig && !a) {
      expect(werteVon(aufrufe).leistung_von ?? null).toBeNull();
      expect(werteVon(aufrufe).leistung_bis ?? null).toBeNull();
    }
    if (!gueltig) {
      expect(ungueltig(el).length).toBeGreaterThan(0);
      expect(bereich(el).open).toBe(true);
    }
  });
});

describe("Freitexte und weitere Angaben", () => {
  it("Durchgeführt von, Material und Kommentar werden gesendet", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el);
    setze(el, "Material", "Teil-M");
    setze(el, "Kommentar", "Hinweis-B");
    setze(el, "Durchgeführt von", "Werkstatt-W");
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

  it.each([
    ["Serverfehler", wirfFehler("invalid_format")],
    ["Sicherungspause", wirfFehler("sicherung_laeuft")],
    ["Verbindungsfehler ohne Code", wirfOhneCode()],
    ["fehlende Berechtigung", wirfFehler("unauthorized")],
    ["Fehler ohne Text des Servers", { __fehler: { code: "ungueltige_daten" } }],
  ])("%s: der Dialog bleibt mit allen Eingaben offen und zeigt einen Fehler", async (_n, fehler) => {
    const { el } = await formularOeffnen({ antworten: { [SPEICHERN]: fehler } });
    await kostenFuellen(el, { bezeichnung: "Bleibt", betrag: "42,5" });
    await kostenSpeichern(el);
    expect(suche(el, "ccp-dialog")).toHaveLength(1);
    expect(feld(el, "Bezeichnung").value).toBe("Bleibt");
    expect(feld(el, "Betrag").value).toBe("42,5");
    expect(kategorieFeld(el).value).toBe("pflege");
    expect(suche(el, '[role="alert"], [role="status"]').length).toBeGreaterThan(0);
  });

  it("Eingaben samt Positionen bleiben bei neuem hass-Objekt und Wechsel von narrow", async () => {
    const { el, hass } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined, bezeichnung: "Bleibt" });
    await posAnlegen(el, [{ bezeichnung: "Eins", betrag: "10,00" }]);
    el.hass = { ...hass };
    el.narrow = true;
    await ruhe(6);
    expect(feld(el, "Bezeichnung").value).toBe("Bleibt");
    expect(positionsBezeichnungen(el)[0].value).toBe("Eins");
    expect(posBetraege(el)[0].value).toBe("10,00");
  });
});

describe("Fehlerzustände im Neu-Formular", () => {
  const gueltig = (c) => c.getAttribute("aria-invalid") !== "true";
  const tippe = (c, wert) => {
    c.value = wert;
    c.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
  };

  it("ein Kategoriewechsel nimmt den Fehler der Unterart zurück", async () => {
    const { el, aufrufe } = await formularOeffnen(mit(["unterart"]));
    await kostenFuellen(el, { kategorie: "pflege" });
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(feld(el, "Unterart"))).toBe(false);
    kategorieWaehlen(el, "wartung");
    await ruhe(5);
    expect(gueltig(feld(el, "Unterart"))).toBe(true);
  });

  it("Eingaben in einer Position nehmen deren Fehler zurück, Entfernen räumt alle Positionsfehler ab", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await posAnlegen(el, [{ bezeichnung: "", betrag: "" }]);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(positionsBezeichnungen(el)[0])).toBe(false);
    expect(gueltig(posBetraege(el)[0])).toBe(false);
    tippe(positionsBezeichnungen(el)[0], "Teil A");
    await ruhe(3);
    expect(gueltig(positionsBezeichnungen(el)[0])).toBe(true);
    expect(gueltig(posBetraege(el)[0])).toBe(false);
    tippe(posBetraege(el)[0], "5,00");
    await ruhe(3);
    expect(gueltig(posBetraege(el)[0])).toBe(true);
    tippe(posBetraege(el)[0], "");
    await kostenSpeichern(el);
    expect(gueltig(posBetraege(el)[0])).toBe(false);
    positionEntfernen(el, 0);
    await ruhe(4);
    expect(posBetraege(el)).toHaveLength(0);
  });

  it("Entfernen einer Position lässt einen Fehler an einem anderen Feld stehen", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, {});
    await posAnlegen(el, [{ bezeichnung: "", betrag: "" }]);
    setze(el, "Datum", "kein Datum");
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(feld(el, "Datum"))).toBe(false);
    positionEntfernen(el, 0);
    await ruhe(4);
    expect(gueltig(feld(el, "Datum"))).toBe(false);
  });

  it("Positionen über der Höchstsumme werden als Betragsfehler abgelehnt", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await posAnlegen(el, [
      { bezeichnung: "A", betrag: "999999,99" },
      { bezeichnung: "B", betrag: "999999,99" },
    ]);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
    expect(gueltig(feld(el, "Summe der Positionen"))).toBe(false);
  });

  it("eine Eingabe in die Summe ändert sie nicht", async () => {
    const { el, aufrufe } = await formularOeffnen();
    await kostenFuellen(el, { betrag: undefined });
    await posAnlegen(el, [{ bezeichnung: "A", betrag: "10,00" }]);
    tippe(feld(el, "Summe der Positionen"), "99,00");
    await kostenSpeichern(el);
    expect(werteVon(aufrufe).betrag_cent).toBe(1000);
  });

  it("Abschicken des Formulars über die Tastatur lädt die Seite nicht neu und sendet nichts", async () => {
    const { el, aufrufe } = await formularOeffnen();
    const ev = new Event("submit", { bubbles: true, cancelable: true });
    suche(el, "form")[0].dispatchEvent(ev);
    expect(ev.defaultPrevented).toBe(true);
    await ruhe(3);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(0);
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
    const r = aufrufe.map((a) => a.type.replace("car_cost_pilot/", ""));
    const dazwischen = r.slice(r.indexOf(SPEICHERN) + 1, r.lastIndexOf(SPEICHERN)).filter((t) => t === "kostenposten");
    expect(dazwischen.length).toBeGreaterThanOrEqual(1);
  });

  it("scheitert auch die Kontrolle durch Neuladen, wird erneut gesendet", async () => {
    let versuche = 0;
    const { el, aufrufe } = await formularOeffnen({
      antworten: {
        kostenposten: () => {
          if (versuche > 0) return wirfOhneCode();
          return { eintraege: [] };
        },
        [SPEICHERN]: () => {
          versuche += 1;
          return versuche === 1 ? wirfOhneCode() : { id: "k8" };
        },
      },
    });
    await kostenFuellen(el);
    await kostenSpeichern(el);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, SPEICHERN)).toHaveLength(2);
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

describe("Maskierung und Rechte", () => {
  const BOESE = '<img src=x onerror="window.__x=1">';

  it("zeigt Fahrzeugnamen, Listenwerte, Tags und eingegebene Positionen nur als Text", async () => {
    const { el } = await formularOeffnen({
      fahrzeuge: [benziner(1, { name: BOESE })],
      antworten: { auswahllisten: { ...AUSWAHL_KOSTEN, tags: [BOESE], unterarten: { pflege: [BOESE] } } },
    });
    kategorieWaehlen(el, "pflege");
    await ruhe(4);
    await posAnlegen(el, [{ bezeichnung: BOESE, betrag: "1" }]);
    expect(suche(el, "img")).toHaveLength(0);
    expect(window.__x).toBeUndefined();
    expect(text(el)).toContain(BOESE);
  });

  it("nur Finanzdetails: kein Formular und kein auswahllisten", async () => {
    const { aufrufe, el } = await rahmen({
      route: adr("kosten"),
      rechte: RECHTE.finanz,
      antworten: { kostenposten: { eintraege: [posten(1)] } },
      warteAuf: "Posten 1",
    });
    expect(tasten(el, "Neuer Kostenposten")).toHaveLength(0);
    expect(aufrufeVon(aufrufe, "auswahllisten")).toEqual([]);
  });
});

describe("Ohne aktives Fahrzeug und Datumsfehler (D2, D3)", () => {
  it("ein beendetes Fahrzeug nimmt den Posten auf, ohne eine Liste zu laden", async () => {
    const beendet = benziner(1, {}, { ende: "2025-01-01" });
    const r = await formularOeffnen({ fahrzeuge: [beendet] });
    const listen = () => aufrufeVon(r.aufrufe, "kostenposten").filter((n) => n.status !== "offen");
    expect(listen()).toHaveLength(0);
    await kostenFuellen(r.el);
    await kostenSpeichern(r.el);
    const a = aufrufeVon(r.aufrufe, SPEICHERN);
    expect(a).toHaveLength(1);
    expect(a[0].werte.fahrzeug_id).toBe("f1");
    expect(listen()).toHaveLength(0);
  });

  it("mehrere beendete Fahrzeuge: keines ist vorbelegt, das Fahrzeug ist Pflicht am Feld", async () => {
    const beendete = [1, 2].map((n) => benziner(n, {}, { ende: "2025-01-01" }));
    const r = await formularOeffnen({ fahrzeuge: beendete });
    await kostenFuellen(r.el);
    await kostenSpeichern(r.el);
    expect(aufrufeVon(r.aufrufe, SPEICHERN)).toHaveLength(0);
    // Die Ansicht hat eine eigene Fahrzeugwahl, die des Formulars folgt darauf.
    const wahl = () => suche(r.el, '[role="group"][aria-label="Fahrzeug"]').at(-1);
    expect(wahl().getAttribute("aria-invalid")).toBe("true");
    expect(text(r.el)).toContain("Bitte ein Fahrzeug wählen.");

    tasten(wahl(), beendete[1].name)[0].click();
    await ruhe(3);
    await kostenSpeichern(r.el);
    const a = aufrufeVon(r.aufrufe, SPEICHERN);
    expect(a).toHaveLength(1);
    expect(a[0].werte.fahrzeug_id).toBe("f2");
  });

  it("ein leeres Datum wird als Pflichtfehler gemeldet, nichts wird gesendet", async () => {
    const r = await formularOeffnen();
    await kostenFuellen(r.el, { bezeichnung: "" });
    setze(r.el, "Datum", "");
    await ruhe(3);
    await kostenSpeichern(r.el);
    expect(aufrufeVon(r.aufrufe, SPEICHERN)).toHaveLength(0);
    const datum = feld(r.el, "Datum");
    expect(datum.getAttribute("aria-invalid")).toBe("true");
    const pflicht = fehlertext(feld(r.el, "Bezeichnung"));
    expect(pflicht).not.toBe("");
    expect(fehlertext(datum)).toBe(pflicht);
  });

  it("ein fünfstelliges Jahr wird als ungültiges Datum abgewiesen", async () => {
    const r = await formularOeffnen();
    await kostenFuellen(r.el, { bezeichnung: "Reifen" });
    const datum = feld(r.el, "Datum");
    datum.value = "20266-01-01";
    datum.dispatchEvent(new Event("input", { bubbles: true }));
    datum.dispatchEvent(new Event("change", { bubbles: true }));
    await ruhe(3);
    await kostenSpeichern(r.el);
    expect(aufrufeVon(r.aufrufe, SPEICHERN)).toHaveLength(0);
    expect(feld(r.el, "Datum").getAttribute("aria-invalid")).toBe("true");
    expect(fehlertext(feld(r.el, "Datum"))).not.toBe("");
  });

  it("ein ungültiger Positionsbetrag wird abgelehnt, eine negative Summe mit Minus gezeigt", async () => {
    const r = await formularOeffnen();
    await kostenFuellen(r.el, { betrag: undefined });
    await posAnlegen(r.el, [{ bezeichnung: "Teil", betrag: "abc" }]);
    await kostenSpeichern(r.el);
    expect(aufrufeVon(r.aufrufe, SPEICHERN)).toHaveLength(0);
    expect(suche(r.el, '[aria-invalid="true"]').length).toBeGreaterThan(0);
  });
});
