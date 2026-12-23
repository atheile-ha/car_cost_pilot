// Regeln für alle Felder: feste Hinweis- und Fehlerzeile, Verknüpfung über aria-describedby,
// Liste des Auswahlfelds oberhalb oder unterhalb und immer im Fenster, Pfeil als Zeichen der Liste.
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import "../../custom_components/car_cost_pilot/frontend/bausteine/auswahlfeld.js";
import { aufraeumen, suche } from "./hilfen.js";
import { ansichtOeffnen, feld, fehlertext, knopf, setze, TANKEN, ungueltig } from "./hilfen-erfassung.js";
import { eingabe, feld as auswahlfeld, LAENDER, liste, ruheRunden, tippe, verlasse } from "./hilfen-ap7c-b.js";
import { vorbereiten } from "./hilfen-ap7b.js";

const BREITE = window.innerWidth;
const HOEHE = window.innerHeight;
const fenster = (breite, hoehe) => {
  Object.defineProperty(window, "innerWidth", { value: breite, configurable: true, writable: true });
  Object.defineProperty(window, "innerHeight", { value: hoehe, configurable: true, writable: true });
};

beforeEach(() => vorbereiten());
afterEach(() => {
  fenster(BREITE, HOEHE);
  aufraeumen();
  document.body.innerHTML = "";
});

/** Die Zeile unter dem Rahmen: letztes Element des Blocks, in dem die Beschriftung steht. */
const zeileUnter = (ctrl) => {
  const marke = suche(ctrl.getRootNode(), "label").find((l) => l.htmlFor === ctrl.id);
  return marke.parentElement.lastElementChild;
};

describe("Hinweis- und Fehlerzeile in Formularen", () => {
  it("test_p5_fehler_erscheint_in_der_vorgehaltenen_zeile_und_ist_verknuepft", async () => {
    const { el } = await ansichtOeffnen(TANKEN);
    const namen = ["Kilometerstand", "Menge", "Gesamtpreis"];
    const vorher = namen.map((n) => zeileUnter(feld(el, n)));
    vorher.forEach((z) => expect(z).toBeTruthy());

    knopf(el, "Tankung speichern").click();
    await ruheRunden(8);

    expect(ungueltig(el).length).toBeGreaterThanOrEqual(namen.length);
    namen.forEach((n, i) => {
      const ctrl = feld(el, n);
      expect(ctrl.getAttribute("aria-invalid"), n).toBe("true");
      expect(fehlertext(ctrl), n).not.toBe("");
      expect(zeileUnter(ctrl), n).toBe(vorher[i]);
      const ziel = ctrl.getRootNode().getElementById(ctrl.getAttribute("aria-describedby").split(" ")[0]);
      expect(vorher[i].contains(ziel), n).toBe(true);
    });
  });

  it("test_p5_jedes_feld_haelt_schon_ohne_text_eine_zeile_frei", async () => {
    const { el } = await ansichtOeffnen(TANKEN);
    for (const name of ["Kilometerstand", "Menge", "Gesamtpreis", "Datum", "Uhrzeit"]) {
      const ctrl = feld(el, name);
      const zeile = zeileUnter(ctrl);
      expect(zeile, name).toBeTruthy();
      expect(zeile.contains(ctrl), name).toBe(false);
    }
  });

  it("test_p5_hinweis_ist_ueber_aria_describedby_verbunden", async () => {
    const { el } = await ansichtOeffnen(TANKEN, {
      antworten: { tankungen: { eintraege: [{ id: "t1", fahrzeug_id: "f1", zeitpunkt: "2026-11-01T10:00:00+01:00", km: 1000, menge_ml: 40000, betrag_cent: 6000, voll: 1 }] } },
    });
    setze(el, "Kilometerstand", "1500");
    await ruheRunden(6);
    const ctrl = feld(el, "Kilometerstand");
    expect(fehlertext(ctrl)).toContain("500");
    const ziel = ctrl.getRootNode().getElementById(ctrl.getAttribute("aria-describedby").split(" ")[0]);
    expect(zeileUnter(ctrl).contains(ziel)).toBe(true);
  });

  it.each([
    ["Fehler vom Formular", { fehlertext: "Bitte ein Land wählen" }, null, "Bitte ein Land wählen"],
    ["ungültiger Text nach dem Verlassen", {}, "Utopia", ""],
  ])("test_p5_auswahlfeld_%s_ist_verknuepft", async (_name, eigenschaften, tippen, erwartet) => {
    const el = await auswahlfeld({ art: "auswahl", eintraege: LAENDER, wert: "", ...eigenschaften });
    if (tippen) {
      await tippe(el, tippen);
      await verlasse(el);
    }
    const ctrl = eingabe(el);
    const angezeigt = suche(el, '[role="alert"]').map((e) => e.textContent).join(" ").trim();
    const text = fehlertext(ctrl);
    if (tippen) {
      expect(angezeigt).not.toBe("");
      expect(text).toBe(angezeigt);
    } else {
      expect(text).toContain(erwartet);
    }
  });
});

describe("Liste des Auswahlfelds", () => {
  const FELD_HOCH = 44;

  async function offen({ oben, hoehe = 800, breite = 1000, links = 40, feldBreite = 280 }) {
    fenster(breite, hoehe);
    const el = await auswahlfeld({ art: "auswahl", eintraege: LAENDER, wert: "" });
    const rahmen = eingabe(el).parentElement;
    const lage = { oben };
    rahmen.getBoundingClientRect = () => ({
      top: lage.oben, bottom: lage.oben + FELD_HOCH, left: links, right: links + feldBreite, width: feldBreite, height: FELD_HOCH,
    });
    eingabe(el).focus();
    await el.updateComplete;
    await ruheRunden(3);
    return { el, lage, stil: () => liste(el).style };
  }

  const px = (wert) => (wert === "" || wert === "auto" ? null : Number.parseFloat(wert));

  /** Obere und untere Kante der Liste, so weit sie Platz einnehmen darf. */
  function kanten(stil, hoehe) {
    // Ohne eigene Grenze gilt die Höhe von acht Einträgen zu 44 px.
    const hoch = px(stil.maxHeight) ?? 8 * 44;
    expect(hoch).toBeGreaterThan(0);
    return px(stil.top) !== null
      ? { von: px(stil.top), bis: px(stil.top) + hoch }
      : { von: hoehe - px(stil.bottom) - hoch, bis: hoehe - px(stil.bottom) };
  }

  it.each([
    ["unten viel Platz", 100, "unten"],
    ["unten wenig Platz", 700, "oben"],
  ])("test_p5_%s_klappt_die_liste_nach_%s_und_bleibt_im_fenster", async (_name, oben, richtung) => {
    const { stil } = await offen({ oben });
    const { von, bis } = kanten(stil(), 800);
    if (richtung === "unten") expect(von).toBeGreaterThanOrEqual(oben + FELD_HOCH);
    else expect(bis).toBeLessThanOrEqual(oben);
    expect(von).toBeGreaterThanOrEqual(0);
    expect(bis).toBeLessThanOrEqual(800);
  });

  it("test_p5_wenig_platz_unten_und_noch_weniger_oben_begrenzt_die_liste_nach_unten", async () => {
    const { stil } = await offen({ oben: 20, hoehe: 200 });
    const { von, bis } = kanten(stil(), 200);
    expect(von).toBeGreaterThanOrEqual(20 + FELD_HOCH);
    expect(bis).toBeLessThanOrEqual(200);
  });

  it("test_p5_niedriges_fenster_begrenzt_die_hoehe", async () => {
    const { stil } = await offen({ oben: 100, hoehe: 220 });
    const { von, bis } = kanten(stil(), 220);
    expect(von).toBeGreaterThanOrEqual(0);
    expect(bis).toBeLessThanOrEqual(220);
  });

  it("test_p5_niedriges_fenster_mit_mehr_platz_oben_begrenzt_die_hoehe_nach_oben", async () => {
    const { stil } = await offen({ oben: 200, hoehe: 300 });
    const { von, bis } = kanten(stil(), 300);
    expect(bis).toBeLessThanOrEqual(200);
    expect(von).toBeGreaterThanOrEqual(0);
  });

  it("test_p5_liste_ragt_nicht_ueber_den_rechten_rand",async () => {
    const { stil } = await offen({ oben: 100, breite: 360, links: 200, feldBreite: 280 });
    expect(px(stil().left)).toBeGreaterThanOrEqual(0);
    expect(px(stil().left) + px(stil().width)).toBeLessThanOrEqual(360);
  });

  it("test_p5_liste_folgt_einer_groessenaenderung", async () => {
    const { el, stil } = await offen({ oben: 200 });
    expect(kanten(stil(), 800).von).toBeGreaterThanOrEqual(200 + FELD_HOCH);
    fenster(1000, 400);
    window.dispatchEvent(new Event("resize"));
    await el.updateComplete;
    await ruheRunden(3);
    const { von, bis } = kanten(stil(), 400);
    expect(bis).toBeLessThanOrEqual(200);
    expect(von).toBeGreaterThanOrEqual(0);
  });

  it("test_p5_pfeil_ist_vorhanden_und_oeffnet_die_liste", async () => {
    const el = await auswahlfeld({ art: "auswahl", eintraege: LAENDER, wert: "" });
    const ctrl = eingabe(el);
    const pfeil = [...ctrl.parentElement.children].find((k) => k !== ctrl && k.querySelector("svg"));
    expect(pfeil).toBeTruthy();
    expect(ctrl.compareDocumentPosition(pfeil) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(ctrl.getAttribute("aria-expanded")).toBe("false");
    pfeil.click();
    await el.updateComplete;
    await ruheRunden(2);
    expect(ctrl.getAttribute("aria-expanded")).toBe("true");
  });
});
