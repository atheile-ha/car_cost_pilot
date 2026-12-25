// AP7c-K2 Teil C, Pflichtprüfung 14: Sortieren, schmale Listen, aktiver Bereich. Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { KATEGORIEN_REIHE, aufraeumen, aufrufeVon, aufschiebbar, ruhe, suche, text, wirfFehler } from "./hilfen.js";
import { feld, setze } from "./hilfen-erfassung.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";

// jsdom kennt keine Zeiger: Das Festhalten eines Zeigers am Griff bleibt ohne Wirkung.
const ZEIGER = ["setPointerCapture", "releasePointerCapture", "hasPointerCapture"];
beforeEach(() => {
  vorbereiten();
  for (const name of ZEIGER) Object.defineProperty(Element.prototype, name, { configurable: true, writable: true, value: () => true });
});
afterEach(() => {
  delete Element.prototype.scrollIntoView;
  for (const name of ZEIGER) delete Element.prototype[name];
  aufraeumen();
});

const liste = () => ({
  tags: ["Urlaub", "Arbeit", "Ausflug"],
  unterarten: { ...Object.fromEntries(KATEGORIEN_REIHE.map((k) => [k, []])), wartung: ["Inspektion", "Reifen", "Bremsen"] },
  kraftstoffsorten: { benzin: ["Super E10", "Super E5", "Super Plus"], diesel: [], lpg: [], cng: [] },
  kategorien: KATEGORIEN_REIHE.map((schluessel, i) => ({ schluessel, name: `Kat ${i + 1}`, aktiv: true })),
});

async function oeffnen({ bereich = "", antworten = {}, narrow = false } = {}) {
  return rahmen({
    route: adr(bereich ? `verwaltung/${bereich}` : "verwaltung"),
    narrow,
    antworten: {
      auswahllisten: liste(),
      auswahlliste_speichern: {},
      einstellungen: { papierkorb_tage: 30, protokoll_monate: 24, sync: {} },
      ...antworten,
    },
  });
}

const griff = (el, name) => suche(el, `[aria-label="Verschieben: ${name}"]`)[0];
const taste = (el, name, key) =>
  griff(el, name).dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, composed: true, cancelable: true }));

const HOEHE = 40;
/** jsdom hat kein Layout: Die Zeilen der Liste eines Griffs liegen untereinander, je 40 Punkte hoch. */
function lege(el, name) {
  const zeilen = [...griff(el, name).closest("li").parentElement.children];
  zeilen.forEach((zeile, i) => {
    zeile.getBoundingClientRect = () => ({ top: i * HOEHE, bottom: (i + 1) * HOEHE, height: HOEHE, left: 0, right: 300, width: 300, x: 0, y: i * HOEHE });
  });
}
const zeiger = (ziel, art, y) =>
  ziel.dispatchEvent(
    new MouseEvent(art, { bubbles: true, composed: true, cancelable: true, button: 0, buttons: art === "pointerup" ? 0 : 1, clientX: 10, clientY: y }),
  );
/** Höhe innerhalb der Zeile `stelle` (ab 0): oberes Viertel beim Ziehen nach oben, unteres beim Ziehen nach unten. */
const oben = (stelle) => stelle * HOEHE + 5;
const unten = (stelle) => stelle * HOEHE + 35;

async function ziehe(el, name, hoehen, ende = "pointerup") {
  lege(el, name);
  const g = griff(el, name);
  zeiger(g, "pointerdown", g.closest("li").getBoundingClientRect().top + 20);
  await ruhe(2);
  for (const y of hoehen) {
    zeiger(griff(el, name) ?? g, "pointermove", y);
    await ruhe(2);
    lege(el, name);
  }
  zeiger(griff(el, name) ?? g, ende, hoehen.at(-1) ?? 20);
  await ruhe(8);
}

const gespeichert = (aufrufe) => aufrufeVon(aufrufe, "auswahlliste_speichern");
/** Sichtbare Reihenfolge der Namen anhand der Beschriftung der Griffe. */
const reihenfolge = (el, namen) =>
  suche(el, '[aria-label^="Verschieben: "]')
    .map((g) => g.getAttribute("aria-label").slice("Verschieben: ".length))
    .filter((n) => namen.includes(n));

const LISTEN = [
  { art: "Kategorien", namen: ["Kat 1", "Kat 2", "Kat 3"], lies: (w) => w.slice(0, 3).map((k) => `Kat ${KATEGORIEN_REIHE.indexOf(k.schluessel) + 1}`) },
  { art: "Unterarten", namen: ["Inspektion", "Reifen", "Bremsen"], lies: (w) => w.wartung },
  { art: "Kraftstoffsorten", namen: ["Super E10", "Super E5", "Super Plus"], lies: (w) => w.benzin },
  { art: "Tags", namen: ["Urlaub", "Arbeit", "Ausflug"], lies: (w) => w },
];

describe("Sortieren mit dem Zeiger", () => {
  it.each(LISTEN)("test_p14_ab77_ziehen_speichert_einmal_beim_loslassen: $art", async ({ namen, lies }) => {
    const { el, aufrufe } = await oeffnen();
    const [a, b, c] = namen;
    lege(el, a);
    zeiger(griff(el, a), "pointerdown", 20);
    for (const y of [unten(1), unten(2)]) {
      lege(el, a);
      zeiger(griff(el, a), "pointermove", y);
      await ruhe(3);
    }
    expect(gespeichert(aufrufe), "kein Speichern je Zwischenschritt").toEqual([]);
    zeiger(griff(el, a), "pointerup", unten(2));
    await ruhe(8);
    expect(gespeichert(aufrufe)).toHaveLength(1);
    expect(lies(gespeichert(aufrufe)[0].werte)).toEqual([b, c, a]);
  });

  it("test_p14_ziehen_nach_oben_mit_positionsansage", async () => {
    const { el, aufrufe } = await oeffnen();
    await ziehe(el, "Ausflug", [oben(1), oben(0)]);
    expect(gespeichert(aufrufe)).toHaveLength(1);
    expect(gespeichert(aufrufe)[0]).toMatchObject({ liste: "tags", werte: ["Ausflug", "Urlaub", "Arbeit"] });
    expect(text(el)).toContain("Ausflug: Stelle 1 von 3");
  });

  it.each([
    ["ohne Bewegung losgelassen", [], "pointerup"],
    ["zurück an den Ausgangsplatz", [unten(2), oben(0)], "pointerup"],
    ["abgebrochen", [unten(2)], "pointercancel"],
  ])("test_p14_%s: nichts wird gespeichert, die Reihenfolge bleibt", async (_n, hoehen, ende) => {
    const { el, aufrufe } = await oeffnen();
    await ziehe(el, "Urlaub", hoehen, ende);
    expect(gespeichert(aufrufe)).toEqual([]);
    expect(reihenfolge(el, ["Urlaub", "Arbeit", "Ausflug"])).toEqual(["Urlaub", "Arbeit", "Ausflug"]);
  });

  it("test_p14_fehler_beim_speichern_nach_dem_ziehen_stellt_die_alte_reihenfolge_her", async () => {
    const { el, aufrufe } = await oeffnen({ antworten: { auswahlliste_speichern: wirfFehler("ungueltige_daten", "Servertext xyz") } });
    await ziehe(el, "Urlaub", [unten(1), unten(2)]);
    expect(gespeichert(aufrufe)).toHaveLength(1);
    expect(reihenfolge(el, ["Urlaub", "Arbeit", "Ausflug"])).toEqual(["Urlaub", "Arbeit", "Ausflug"]);
    expect(suche(el, "[role=alert]")).not.toHaveLength(0);
  });
});

describe("Sortieren mit der Tastatur", () => {
  it("test_p14_tastatur_speichert_je_druck_einmal_und_sagt_die_stelle_an", async () => {
    const { el, aufrufe } = await oeffnen();
    taste(el, "Urlaub", "ArrowDown");
    await ruhe(8);
    expect(gespeichert(aufrufe)).toHaveLength(1);
    const ansage = suche(el, "[aria-live]").filter((e) => text(e).includes("Urlaub: Stelle 2 von 3") || e.textContent.includes("Urlaub: Stelle 2 von 3"));
    expect(ansage, "Ansage in einem Live-Bereich").not.toHaveLength(0);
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
const korb = (tabelle, id, fahrzeug) => ({ tabelle, id, geloescht_am: "2026-12-05T17:30:00+00:00", bezeichnung: null, fahrzeug });
const PERSON = { id: "u2", name: "Testperson Zwei", admin: false, aktiv: true };

describe("Listen bei schmal", () => {
  it.each([
    ["regeln", { regeln: { eintraege: [REGEL] }, fahrzeuge: { eintraege: [{ id: "f1", name: "Testwagen 1" }] } }, "Beitrag Muster"],
    ["papierkorb", { papierkorb: { eintraege: [korb("kostenposten", "p1", "Testwagen 1")] } }, "Testwagen 1"],
    ["berechtigungen", { berechtigungen: { eintraege: [], benutzer: [PERSON] } }, "Testperson Zwei"],
    [
      "protokoll",
      {
        protokoll: {
          eintraege: [{ id: "x1", zeitpunkt: "2026-12-01T10:00:00+00:00", benutzer: "u2", aktion: "aendern", tabelle: "kostenposten", eintrag_id: "p1", vorher: null, nachher: null }],
          gesamt: 1,
        },
        berechtigungen: { eintraege: [], benutzer: [PERSON] },
      },
      "Testperson Zwei",
    ],
  ])("test_p14_ab89_%s zeigt bei schmal eine Liste statt einer Tabelle", async (bereich, antworten, inhalt) => {
    const { el } = await oeffnen({ bereich, antworten, narrow: true });
    await ruhe(8);
    expect(text(el)).toContain(inhalt);
    expect(suche(el, "table, [role=table], [role=grid]")).toEqual([]);
  });

  it("test_p14_papierkorb_filter_kennt_ladung", async () => {
    const eintraege = [korb("kostenposten", "p1", "Testwagen 1"), korb("ladung", "l1", "Testwagen 2")];
    const { el } = await oeffnen({ bereich: "papierkorb", antworten: { papierkorb: { eintraege } }, narrow: true });
    expect(text(el)).toContain("Testwagen 1");
    const filter = feld(el, "Tabelle");
    expect([...filter.options].map((o) => o.textContent.trim())).toContain("Ladung");
    setze(el, "Tabelle", "ladung");
    await ruhe(8);
    expect(text(el)).toContain("Testwagen 2");
    expect(text(el)).not.toContain("Testwagen 1");
  });
});

describe("Aktiver Bereich der Bereichsleiste", () => {
  it.each(["papierkorb", "protokoll"])("test_p14_ab89_der_aktive_bereich_%s_wird_in_den_sichtbaren_teil_gerollt", async (bereich) => {
    const gerollt = [];
    Element.prototype.scrollIntoView = vi.fn(function merken() {
      gerollt.push(this);
    });
    const { el } = await oeffnen({
      bereich,
      narrow: true,
      antworten: { papierkorb: { eintraege: [] }, protokoll: { eintraege: [], gesamt: 0 }, berechtigungen: { eintraege: [], benutzer: [] } },
    });
    await ruhe(8);
    const aktiv = suche(el, '[aria-pressed="true"], [aria-current="page"], [aria-selected="true"]').filter((e) =>
      e.textContent.trim().toLowerCase().startsWith(bereich),
    );
    expect(aktiv).toHaveLength(1);
    expect(gerollt).toContain(aktiv[0]);
  });
});

// AP7c-K2 C5: Namen bleiben ganz lesbar und brechen um; Unterarten gehören zur gewählten Kategorie.
describe("Namen und Unterarten", () => {
  const LANG = "Fahrten mit Anhänger zum Wertstoffhof";

  it("test_p14_eingabetaste_schliesst_einen_langen_namen_ab", async () => {
    const { el, aufrufe } = await oeffnen({ antworten: { auswahllisten: { ...liste(), tags: [LANG] }, auswahlwert_umbenennen: { geaendert: 1 } } });
    const name = suche(el, "textarea").find((f) => f.value === LANG);
    expect(name, "mehrzeiliges Namensfeld").toBeTruthy();
    const verlassen = vi.spyOn(name, "blur");
    const druck = (key) => {
      const e = new KeyboardEvent("keydown", { key, bubbles: true, composed: true, cancelable: true });
      name.dispatchEvent(e);
      return e.defaultPrevented;
    };
    expect(druck("a")).toBe(false);
    expect(verlassen).not.toHaveBeenCalled();
    expect(druck("Enter"), "kein Zeilenumbruch im Namen").toBe(true);
    expect(verlassen).toHaveBeenCalledTimes(1);
    name.value = `${LANG} neu`;
    name.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    await ruhe(8);
    const [gesendet] = aufrufeVon(aufrufe, "auswahlwert_umbenennen");
    expect(gesendet).toMatchObject({ alt: LANG, neu: `${LANG} neu` });
  });

  it("test_p14_unterarten_folgen_der_gewaehlten_kategorie", async () => {
    const { el } = await oeffnen();
    const tasten = suche(el, '[aria-label="Unterarten anzeigen"]');
    expect(tasten).toHaveLength(KATEGORIEN_REIHE.length);
    const wartung = KATEGORIEN_REIHE.indexOf("wartung");
    tasten[wartung === 0 ? 1 : 0].click();
    await ruhe(6);
    expect(griff(el, "Inspektion")).toBeUndefined();
    suche(el, '[aria-label="Unterarten anzeigen"]')[wartung].click();
    await ruhe(6);
    expect(griff(el, "Inspektion")).toBeTruthy();
    expect(suche(el, '[aria-label="Unterarten anzeigen"]')[wartung].getAttribute("aria-pressed")).toBe("true");
  });
});

describe("Listen bei schmal: Sonderwerte", () => {
  it("test_p14_regel_ohne_buchung_zeigt_einen_strich", async () => {
    const { el } = await oeffnen({
      bereich: "regeln",
      antworten: { regeln: { eintraege: [{ ...REGEL, erzeugt_bis: null }] }, fahrzeuge: { eintraege: [{ id: "f1", name: "Testwagen 1" }] } },
      narrow: true,
    });
    await ruhe(8);
    expect(text(el)).toMatch(/Gebucht[^:]*:\s*–/);
  });

  it("test_p14_verwalter_hat_alle_rechte_ohne_schalter", async () => {
    const { el } = await oeffnen({
      bereich: "berechtigungen",
      antworten: { berechtigungen: { eintraege: [], benutzer: [{ ...PERSON, admin: true }] } },
      narrow: true,
    });
    await ruhe(8);
    expect(text(el)).toContain("Alle Rechte");
    expect(suche(el, "[role=switch]")).toEqual([]);
  });
});

describe("Sortieren: Randfälle", () => {
  const NAMEN = ["Urlaub", "Arbeit", "Ausflug"];

  it.each([
    ["andere_taste", "Urlaub", "a"],
    ["pfeil_hoch_am_anfang", "Urlaub", "ArrowUp"],
    ["pfeil_runter_am_ende", "Ausflug", "ArrowDown"],
  ])("test_p14_tastatur_ohne_wirkung_%s", async (_n, name, key) => {
    const { el, aufrufe } = await oeffnen();
    taste(el, name, key);
    await ruhe(8);
    expect(gespeichert(aufrufe)).toEqual([]);
    expect(reihenfolge(el, NAMEN)).toEqual(NAMEN);
  });

  it("test_p14_rechte_maustaste_und_bewegen_ohne_festhalten_verschieben_nichts", async () => {
    const { el, aufrufe } = await oeffnen();
    lege(el, "Urlaub");
    const g = griff(el, "Urlaub");
    g.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, composed: true, cancelable: true, button: 2, clientY: 20 }));
    zeiger(g, "pointermove", unten(2));
    zeiger(g, "pointerup", unten(2));
    await ruhe(8);
    expect(gespeichert(aufrufe)).toEqual([]);
    expect(reihenfolge(el, NAMEN)).toEqual(NAMEN);
  });

  it("test_p14_ziehen_unter_die_letzte_zeile_setzt_ans_ende", async () => {
    const { el, aufrufe } = await oeffnen();
    await ziehe(el, "Urlaub", [10 * HOEHE]);
    expect(gespeichert(aufrufe)).toHaveLength(1);
    expect(gespeichert(aufrufe)[0].werte).toEqual(["Arbeit", "Ausflug", "Urlaub"]);
  });

  it("test_p14_waehrend_des_speicherns_wird_nicht_erneut_gesendet", async () => {
    const offen = aufschiebbar();
    const { el, aufrufe } = await oeffnen({ antworten: { auswahlliste_speichern: () => offen.versprechen } });
    taste(el, "Urlaub", "ArrowDown");
    await ruhe(4);
    taste(el, "Urlaub", "ArrowDown");
    lege(el, "Arbeit");
    zeiger(griff(el, "Arbeit"), "pointerdown", 20);
    zeiger(griff(el, "Arbeit"), "pointerup", unten(2));
    await ruhe(4);
    expect(gespeichert(aufrufe)).toHaveLength(1);
    offen.aufloesen({});
    await ruhe(8);
  });
});

describe("Listen bei schmal: Eintrag antippen", () => {
  it.each([
    ["regeln", { regeln: { eintraege: [REGEL] }, fahrzeuge: { eintraege: [{ id: "f1", name: "Testwagen 1" }] } }, "Beitrag Muster"],
    [
      "protokoll",
      {
        protokoll: {
          eintraege: [{ id: "x1", zeitpunkt: "2026-12-01T10:00:00+00:00", benutzer: "u2", aktion: "aendern", tabelle: "kostenposten", eintrag_id: "p1", vorher: null, nachher: null }],
          gesamt: 1,
        },
        berechtigungen: { eintraege: [], benutzer: [PERSON] },
      },
      "Testperson Zwei",
    ],
  ])("test_p14_%s_antippen_oeffnet_den_eintrag", async (bereich, antworten, inhalt) => {
    const { el } = await oeffnen({ bereich, antworten, narrow: true });
    await ruhe(8);
    expect(suche(el, "ccp-dialog")).toHaveLength(0);
    const eintrag = suche(el, "button").find((b) => b.textContent.includes(inhalt));
    expect(eintrag, "antippbarer Eintrag").toBeTruthy();
    eintrag.click();
    await ruhe(10);
    expect(suche(el, "ccp-dialog").length).toBeGreaterThan(0);
  });
});
