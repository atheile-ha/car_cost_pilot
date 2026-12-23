// Dialog „Neuer Kostenposten“: Fahrzeugwahl und „Regelmäßig wiederholen“. Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, suche, text } from "./hilfen.js";
import { benziner, feld, istAn, knopf, ruhe, schalter, setze, uhr, uhrZurueck, umschalten } from "./hilfen-erfassung.js";
import { kategorieWaehlen, kostenOeffnen, posten, positionTaste } from "./hilfen-kosten.js";
import { kostenDialog, vorbereiten } from "./hilfen-ap7b.js";

const WIEDERHOLEN = "Regelmäßig wiederholen";
const REGELFELDER = ["Rhythmus", "Fälligkeitstag", "Ende", "Modus"];
const VERTEILEN = "Kosten über den Zeitraum verteilen";

/** Das Formular des offenen Dialogs. */
const formular = (el) => suche(el, "form").at(-1);

/** Weder selbst noch über einen Vorfahren ausgeblendet. */
function sichtbar(knoten) {
  for (let k = knoten; k; k = k.parentNode ?? k.host) if (k.hidden === true) return false;
  return Boolean(knoten);
}
const sichtbaresFeld = (el, name) => {
  const c = feld(el, name);
  return c !== undefined && sichtbar(c);
};

const wahlTasten = (wurzel, fahrzeuge) =>
  fahrzeuge.map((f) =>
    suche(wurzel, "button").find((b) => b.hasAttribute("aria-pressed") && b.textContent.includes(f.name)),
  );

async function einschalten(el) {
  const s = schalter(el, WIEDERHOLEN);
  expect(s).toBeDefined();
  umschalten(s);
  await ruhe(5);
}

async function ausfuellen(el, { kategorie = "versicherung", betrag = "510,00" } = {}) {
  setze(el, "Datum", "2026-12-07");
  kategorieWaehlen(el, kategorie);
  await ruhe(3);
  setze(el, "Bezeichnung", "Beitrag Beispiel");
  setze(el, "Betrag", betrag);
  await ruhe(3);
}

async function speichern(el) {
  knopf(el, "Speichern").click();
  await ruhe(10);
}

const antworten = { regel_speichern: { id: "r9", gebucht: 1 } };

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

describe("Kostenliste am Handy", () => {
  it("test_p12_AB-76 Bezeichnung und Anzahl der Positionen sind getrennt", async () => {
    const zeile = posten(1, {
      bezeichnung: "Räderwechsel",
      positionen: [
        { bezeichnung: "Montage", betrag_cent: 2500 },
        { bezeichnung: "Auswuchten", betrag_cent: 2500 },
      ],
    });
    const { el } = await kostenOeffnen({ zeilen: [zeile], narrow: true });
    const eintrag = suche(el, "*")
      .filter((k) => k.textContent.includes("Räderwechsel") && k.textContent.includes("2 Positionen"))
      .at(-1);
    expect(eintrag).toBeDefined();
    expect(eintrag.textContent).toMatch(/Räderwechsel\s+2 Positionen/);
  });
});

describe("Kostendialog: Fahrzeugwahl", () => {
  it("test_p12_AB-71 die Wahl im Dialog sieht aus wie in der Ansicht und bestimmt das Fahrzeug", async () => {
    const fahrzeuge = [benziner(1), benziner(2)];
    const { el, aufrufe } = await kostenDialog({ fahrzeuge, rechte: RECHTE.admin, antworten });
    const imDialog = wahlTasten(formular(el), fahrzeuge);
    expect(imDialog.every(Boolean)).toBe(true);
    expect(imDialog.map((b) => b.getAttribute("aria-pressed"))).toEqual(["true", "false"]);
    const gruppe = imDialog[0].closest('[role="group"], [role="radiogroup"]');
    expect(gruppe).not.toBeNull();
    const inAnsicht = suche(el, '[role="group"], [role="radiogroup"]').find(
      (g) => g !== gruppe && wahlTasten(g, fahrzeuge).every(Boolean),
    );
    expect(inAnsicht).toBeDefined();
    expect(gruppe.getAttribute("class")).toBe(inAnsicht.getAttribute("class"));
    expect(imDialog.map((b) => b.getAttribute("class"))).toEqual(
      wahlTasten(inAnsicht, fahrzeuge).map((b) => b.getAttribute("class")),
    );

    imDialog[1].click();
    await ruhe(5);
    await einschalten(el);
    await ausfuellen(el);
    await speichern(el);
    expect(aufrufeVon(aufrufe, "regel_speichern")[0].werte.fahrzeug_id).toBe("f2");
  });
});

describe("Kostendialog: Regelmäßig wiederholen", () => {
  it("ohne Datum und beim Ausschalten bleibt der Fälligkeitstag, wie er war", async () => {
    const { el } = await kostenDialog({ rechte: RECHTE.admin });
    kategorieWaehlen(el, "versicherung");
    await ruhe(3);
    const schalte = async () => {
      umschalten(schalter(el, WIEDERHOLEN));
      await ruhe(5);
    };
    setze(el, "Datum", "2026-03-17");
    await ruhe(3);
    await schalte();
    expect(feld(el, "Fälligkeitstag").value).toBe("17");
    await schalte();
    setze(el, "Datum", "");
    await ruhe(3);
    await schalte();
    expect(istAn(schalter(el, WIEDERHOLEN))).toBe(true);
    expect(feld(el, "Fälligkeitstag").value).toBe("17");
  });

  it("ein Fälligkeitstag außerhalb von 1 bis 31 wird am Feld gemeldet und nicht gespeichert", async () => {
    const { el, aufrufe } = await kostenDialog({ rechte: RECHTE.admin });
    setze(el, "Datum", "2026-03-17");
    kategorieWaehlen(el, "versicherung");
    await ruhe(3);
    umschalten(schalter(el, WIEDERHOLEN));
    await ruhe(5);
    setze(el, "Fälligkeitstag", "32");
    await ruhe(3);
    knopf(el, "Speichern").click();
    await ruhe(8);
    expect(text(el)).toContain("Bitte einen Tag von 1 bis 31 eingeben.");
    expect(aufrufeVon(aufrufe, "regel_speichern")).toHaveLength(0);
  });

  it("test_p12_AB-75 Admins sehen den Schalter, ausgeschaltet", async () => {
    const { el } = await kostenDialog({ rechte: RECHTE.admin });
    const s = schalter(el, WIEDERHOLEN);
    expect(s).toBeDefined();
    expect(istAn(s)).toBe(false);
    for (const name of REGELFELDER) expect(sichtbaresFeld(el, name), name).toBe(false);
  });

  it.each(["erfassen", "beides"])("test_p12_AB-75 ohne Verwaltungsrecht (%s) gibt es den Schalter nicht", async (rolle) => {
    const { el } = await kostenDialog({ rechte: RECHTE[rolle] });
    expect(sichtbaresFeld(el, "Bezeichnung")).toBe(true);
    expect(schalter(el, WIEDERHOLEN)).toBeUndefined();
  });

  it("test_p12_AB-75 beim Bearbeiten eines Postens gibt es den Schalter nicht", async () => {
    const { el } = await kostenOeffnen({ zeilen: [posten(1)], rechte: RECHTE.admin });
    suche(el, "td").find((z) => z.textContent.includes("Posten 1")).click();
    await ruhe(8);
    knopf(el, "Bearbeiten").click();
    await ruhe(8);
    expect(feld(el, "Bezeichnung")?.value).toBe("Posten 1");
    expect(schalter(el, WIEDERHOLEN)).toBeUndefined();
  });

  it("test_p12_AB-75 eingeschaltet erscheinen die Regelfelder, Fälligkeitstag aus dem Datum", async () => {
    const { el } = await kostenDialog({ rechte: RECHTE.admin });
    setze(el, "Datum", "2026-12-07");
    kategorieWaehlen(el, "versicherung");
    await ruhe(3);
    await einschalten(el);
    for (const name of REGELFELDER) expect(sichtbaresFeld(el, name), name).toBe(true);
    expect(feld(el, "Fälligkeitstag").value).toBe("7");
    const verteilen = schalter(el, VERTEILEN);
    expect(verteilen).toBeDefined();
    expect(sichtbar(verteilen)).toBe(true);
  });

  it("test_p12_AB-75 eingeschaltet entfallen Positionen, Werkstatt, Material und Kilometerstand", async () => {
    const { el } = await kostenDialog({ rechte: RECHTE.admin });
    kategorieWaehlen(el, "wartung");
    await ruhe(3);
    const weg = ["Kilometerstand", "Durchgeführt von", "Material"];
    for (const name of weg) expect(sichtbaresFeld(el, name), name).toBe(true);
    expect(sichtbar(positionTaste(el))).toBe(true);
    await einschalten(el);
    for (const name of weg) expect(sichtbaresFeld(el, name), name).toBe(false);
    const taste = positionTaste(el);
    expect(taste === undefined || !sichtbar(taste)).toBe(true);
  });

  it("test_p12_AB-75 Speichern sendet genau eine Regel, keinen Kostenposten, und meldet die Buchungen", async () => {
    const { el, aufrufe } = await kostenDialog({ rechte: RECHTE.admin, antworten: { regel_speichern: { id: "r9", gebucht: 3 } } });
    await ausfuellen(el);
    await einschalten(el);
    await speichern(el);
    const regeln = aufrufeVon(aufrufe, "regel_speichern");
    expect(regeln).toHaveLength(1);
    // „kostenposten“ liest die Liste; jeder schreibende Befehl „kostenposten_…“ würde den ersten Posten doppelt buchen.
    expect(aufrufe.filter((a) => /\/kostenposten_(?!vorschlaege)/.test(a.type))).toEqual([]);
    expect(regeln[0].werte).toMatchObject({
      fahrzeug_id: "f1",
      kategorie: "versicherung",
      bezeichnung: "Beitrag Beispiel",
      start: "2026-12-07",
      faelligkeitstag: 7,
      betraege: [{ ab: "2026-12-07", betrag_cent: 51000 }],
    });
    expect(text(el)).toContain("Regel angelegt, 3 Posten gebucht");
  });

  it.each(["einnahme", "einnahme_energie"])(
    "test_p12_AB-75 eine Einnahme (%s) wird als Regel mit negativem Betrag gesendet",
    async (kategorie) => {
      const { el, aufrufe } = await kostenDialog({ rechte: RECHTE.admin, antworten });
      await einschalten(el);
      await ausfuellen(el, { kategorie, betrag: "20,00" });
      await speichern(el);
      const regeln = aufrufeVon(aufrufe, "regel_speichern");
      expect(regeln).toHaveLength(1);
      expect(regeln[0].werte.kategorie).toBe(kategorie);
      expect(regeln[0].werte.betraege).toEqual([{ ab: "2026-12-07", betrag_cent: -2000 }]);
      expect(aufrufe.filter((a) => /\/kostenposten_(?!vorschlaege)/.test(a.type))).toEqual([]);
    },
  );
});
