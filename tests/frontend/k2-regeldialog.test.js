// Regeldialog: Erklärungen zu „Modus“ und „Verteilen“, Hinweis zum Fälligkeitstag. Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import de from "../../custom_components/car_cost_pilot/frontend/sprachen/de.js";
import en from "../../custom_components/car_cost_pilot/frontend/sprachen/en.js";
import { aufraeumen, RECHTE, suche, text } from "./hilfen.js";
import { knopf, ruhe, schalter, setze, uhr, uhrZurueck, umschalten, waehle } from "./hilfen-erfassung.js";
import { kategorieWaehlen } from "./hilfen-kosten.js";
import { adr, kostenDialog, rahmen, vorbereiten } from "./hilfen-ap7b.js";

const MODUS =
  "Automatisch: Der Posten wird am Fälligkeitstag gebucht und zählt sofort. Zur Bestätigung: Der Posten erscheint unter Offene Posten und zählt erst, wenn du ihn geprüft und bestätigt hast.";
const VERTEILEN =
  "An: Der Betrag zählt Tag für Tag bis zum nächsten Termin. Beispiel: 510 € Versicherung für ein Jahr zählen nach einem halben Jahr zur Hälfte. Aus: Der ganze Betrag zählt ab dem Buchungstag.";
const WERKTAG = "1 = erster Werktag (Mo–Fr, ohne Feiertage)";
const KALENDERTAG = "Kalendertag; fehlt er im Monat, gilt der letzte Tag";

/** Der Regeldialog unter Verwaltung und derselbe Baustein im Kostendialog. */
const DIALOGE = {
  Regelmaske: async () => {
    const r = await rahmen({
      route: adr("verwaltung/regeln"),
      rechte: RECHTE.admin,
      antworten: { regeln: { eintraege: [] } },
      warteAuf: "Neue Regel",
    });
    knopf(r.el, "Neue Regel").click();
    await ruhe(8);
    await waehle(r.el, "Kategorie", "Versicherung");
    return r;
  },
  Kostendialog: async () => {
    const r = await kostenDialog({ rechte: RECHTE.admin });
    kategorieWaehlen(r.el, "versicherung");
    await ruhe(3);
    umschalten(schalter(r.el, "Regelmäßig wiederholen"));
    await ruhe(5);
    return r;
  },
};

const erklaerKnopf = (el, muster) =>
  suche(el, "button[aria-expanded][aria-controls]").find((b) =>
    muster.test(b.getAttribute("aria-label") ?? b.textContent),
  );
const erklaerung = (taste) => taste.getRootNode().getElementById(taste.getAttribute("aria-controls"));
const inhalt = (knoten) => knoten.textContent.replace(/\s+/g, " ").trim();

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

describe.each(Object.keys(DIALOGE))("%s: Erklärungen", (name) => {
  it.each([
    ["Modus", /Modus/, MODUS],
    ["Verteilen", /Verteilen/i, VERTEILEN],
  ])("test_p13_AB-73 ⓘ zu %s ist eine Schaltfläche, die den Text auf- und zuklappt", async (_, muster, soll) => {
    const { el } = await DIALOGE[name]();
    const taste = erklaerKnopf(el, muster);
    expect(taste, "ⓘ mit Beschriftung").toBeDefined();
    // Eine echte Schaltfläche löst mit Enter und Leertaste aus und speichert nichts.
    expect(taste.localName).toBe("button");
    expect(taste.getAttribute("type")).toBe("button");
    expect(taste.getAttribute("tabindex")).not.toBe("-1");
    taste.focus();
    expect(taste.getRootNode().activeElement).toBe(taste);
    expect(taste.getAttribute("aria-expanded")).toBe("false");
    expect(erklaerung(taste).hidden).toBe(true);

    taste.click();
    await ruhe(3);
    expect(taste.getAttribute("aria-expanded")).toBe("true");
    expect(erklaerung(taste).hidden).toBe(false);
    expect(inhalt(erklaerung(taste))).toBe(soll);

    taste.click();
    await ruhe(3);
    expect(taste.getAttribute("aria-expanded")).toBe("false");
    expect(erklaerung(taste).hidden).toBe(true);
  });

  it("test_p13_AB-73 der Schalter heißt „Kosten über den Zeitraum verteilen“", async () => {
    const { el } = await DIALOGE[name]();
    expect(schalter(el, "Kosten über den Zeitraum verteilen")).toBeDefined();
    expect(text(el)).not.toContain("Als Leistungszeitraum verteilen");
  });

  it("test_p13_AB-72 der Hinweis zum ersten Werktag steht nur bei Tag 1", async () => {
    const { el } = await DIALOGE[name]();
    for (const [tag, werktag] of [["1", true], ["11", false], ["31", false], ["1", true]]) {
      setze(el, "Fälligkeitstag", tag);
      await ruhe(3);
      expect(text(el).includes(WERKTAG), `Tag ${tag}`).toBe(werktag);
      expect(text(el).includes(KALENDERTAG), `Tag ${tag}`).toBe(!werktag);
    }
  });
});

describe("Erklärungen in allen Sprachen", () => {
  it.each(["vw.modus_info_text", "vw.zeitraum_info_text", "vw.tag_werktag", "vw.tag_kalender", "vw.modus_info", "vw.zeitraum_info"])(
    "test_p13_AB-73 %s ist in jeder Sprache ein eigener Text",
    (schluessel) => {
      expect(de[schluessel]).toBeTruthy();
      expect(en[schluessel]).toBeTruthy();
      expect(en[schluessel]).not.toBe(de[schluessel]);
    },
  );
});
