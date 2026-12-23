// AP6 Teil C: Verhalten von panel.js (Pflichtprüfungen 6, 8, 9, 10, 12).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  PANEL,
  RECHTE,
  aufraeumen,
  aufrufeVon,
  aufruftypen,
  aufschiebbar,
  besitz,
  erzeugeHass,
  fahrzeug,
  lade,
  oeffne,
  ruhe,
  setzeRoute,
  suche,
  text,
  warte,
  wirfFehler,
  wirfOhneCode,
} from "./hilfen.js";
import { adr, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => vorbereiten());
afterEach(aufraeumen);

const LISTE = { eintraege: [fahrzeug(1, besitz())] };

describe("Rechte-Matrix", () => {
  it("ohne Rechte nur Hinweis, keine Navigation, nur der Befehl rechte", async () => {
    const { hass, aufrufe } = erzeugeHass({ rechte: RECHTE.ohne });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Kein Zugriff. Ein Administrator kann dich freischalten."));
    expect(suche(el, "nav")).toEqual([]);
    expect(aufruftypen(aufrufe)).toEqual(["rechte"]);
  });

  it("maßgeblich ist nur die Antwort des Servers: Admin-Kennzeichen ohne Rechte", async () => {
    const { hass, aufrufe } = erzeugeHass({
      rechte: RECHTE.ohne,
      user: { id: "u1", is_admin: true },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Kein Zugriff"));
    expect(aufruftypen(aufrufe)).toEqual(["rechte"]);
    expect(text(el)).not.toContain("Einstellungen");
  });

  it("maßgeblich ist nur die Antwort des Servers: Rechte ohne Admin-Kennzeichen", async () => {
    const { hass } = erzeugeHass({ rechte: RECHTE.verwalten, user: { id: "u1", is_admin: false } });
    const el = await oeffne(hass);
    await warte(el, (t) => !t.includes("Kein Zugriff") && t.includes("Einstellungen"));
    setzeRoute(el, adr("verwaltung"));
    await warte(el, (t) => t.includes("Papierkorb"));
  });

});

// ------------------------------------------------------------ Pflichtprüfung 8
describe("Laden", () => {
  it("100 neue hass-Objekte lösen weder Abfragen noch Neuzeichnen aus", async () => {
    const { hass, aufrufe } = erzeugeHass({ antworten: { fahrzeuge: LISTE } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Testwagen 1"));
    await ruhe();
    const vorher = aufrufe.length;
    const zeichnen = vi.spyOn(customElements.get(PANEL).prototype, "render");
    for (let i = 0; i < 100; i += 1) el.hass = { ...hass, states: { n: i } };
    await ruhe();
    expect(aufrufeVon(aufrufe, "rechte")).toHaveLength(1);
    expect(aufrufe).toHaveLength(vorher);
    expect(zeichnen).not.toHaveBeenCalled();
  });

  it("Sprachwechsel zeichnet neu", async () => {
    const { hass } = erzeugeHass({ antworten: { fahrzeuge: LISTE } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Inaktive Fahrzeuge anzeigen"));
    el.hass = { ...hass, language: "en-GB" };
    await warte(el, (t) => !t.includes("Inaktive Fahrzeuge anzeigen") && t.includes("Show inactive vehicles") && t.includes("Testwagen 1"));
  });

  it("Wechsel von narrow zeichnet neu und zeigt den Menüknopf", async () => {
    const { hass } = erzeugeHass({ antworten: { fahrzeuge: LISTE } });
    // Mit Adresse der Ansicht: ohne sie gilt nach dem Wechsel die Startansicht „Erfassen“.
    const el = await oeffne(hass, { route: adr("fahrzeuge") });
    await warte(el, (t) => t.includes("Testwagen 1"));
    const breit = suche(el, "button");
    expect(breit.map((b) => b.textContent.replace(/\s+/g, " ").trim())).toEqual(["+ Fahrzeug"]);
    el.narrow = true;
    await warte(el, (t) => t.includes("+ Fahrzeug") && t.includes("Testwagen 1"));
    const namen = suche(el, "button").map((b) => (b.getAttribute("aria-label") ?? b.textContent).replace(/\s+/g, " ").trim());
    expect(namen).toEqual(expect.arrayContaining(["+ Fahrzeug", "Menü"]));
  });

  it("anderer Benutzer: Rechte werden neu geladen, alte Daten verschwinden", async () => {
    let antwort = RECHTE.admin;
    const { hass, aufrufe } = erzeugeHass({
      antworten: { rechte: () => antwort, fahrzeuge: LISTE },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Testwagen 1"));
    antwort = RECHTE.ohne;
    el.hass = { ...hass, user: { id: "u2", is_admin: false } };
    await warte(el, (t) => t.includes("Kein Zugriff"));
    expect(aufrufeVon(aufrufe, "rechte")).toHaveLength(2);
    expect(text(el)).not.toContain("Testwagen 1");
    expect(suche(el, "nav")).toEqual([]);
  });

  it("gleiche Benutzer-ID mit neuem Objekt lädt die Rechte nicht erneut", async () => {
    const { hass, aufrufe } = erzeugeHass({ antworten: { fahrzeuge: LISTE } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Testwagen 1"));
    el.hass = { ...hass, user: { id: "u1", is_admin: true } };
    await ruhe();
    expect(aufrufeVon(aufrufe, "rechte")).toHaveLength(1);
  });
});

// ------------------------------------------------------------ Pflichtprüfung 10
const FEHLER = [
  ["unauthorized", "Boom", "Keine Berechtigung."],
  ["nicht_bereit", "Boom", "Car Cost Pilot ist nicht geladen."],
  ["sicherung_laeuft", "Boom", "Eine Sicherung läuft. Bitte in einigen Minuten erneut versuchen."],
  ["not_found", "Boom", "Nicht gefunden."],
  ["invalid_format", "Feld: baujahr", "Feld: baujahr"],
  ["ungueltige_daten", "Feld: name", "Feld: name"],
  ["unknown_error", "Trace at line 3", "Interner Fehler. Details im Protokoll von Home Assistant."],
  [3, "Verbindung getrennt", "Keine Verbindung zu Home Assistant."],
  [undefined, "Verbindung getrennt", "Keine Verbindung zu Home Assistant."],
];

describe("Fehler", () => {
  it.each(FEHLER)("Code %s beim Laden der Rechte", async (code, meldung, anzeige) => {
    const { hass } = erzeugeHass({ antworten: { rechte: wirfFehler(code, meldung) } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes(anzeige));
    expect(suche(el, "[role=alert]").length).toBeGreaterThan(0);
    if (anzeige !== meldung) expect(text(el)).not.toContain(meldung);
    expect(text(el)).toContain("Erneut versuchen");
  });

  it("Fehler ohne Code und ohne Meldung", async () => {
    const { hass } = erzeugeHass({ antworten: { rechte: wirfOhneCode() } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Keine Verbindung zu Home Assistant."));
  });

  it("Fehler in der Ansicht, englische Sprache", async () => {
    const { hass } = erzeugeHass({
      language: "en",
      antworten: { fahrzeuge: wirfFehler("not_found", "Boom") },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Erneut versuchen") === false && suche(el, "[role=alert]").length > 0);
    expect(text(el)).not.toContain("Nicht gefunden.");
    expect(text(el)).not.toContain("Boom");
  });

  it("Erneut versuchen wiederholt, kein automatisches Wiederholen", async () => {
    let versuch = 0;
    const { hass, aufrufe } = erzeugeHass({
      antworten: {
        rechte: () => {
          versuch += 1;
          return versuch === 1 ? wirfFehler("nicht_bereit", "x") : RECHTE.erfassen;
        },
        fahrzeuge: LISTE,
      },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Erneut versuchen"));
    await ruhe(20);
    expect(aufrufeVon(aufrufe, "rechte")).toHaveLength(1);
    suche(el, "button")
      .find((b) => b.textContent.includes("Erneut versuchen"))
      .click();
    await warte(el, (t) => t.includes("Testwagen 1"));
    expect(aufrufeVon(aufrufe, "rechte")).toHaveLength(2);
  });

  it("unauthorized aus der Ansicht: Rechte einmal neu laden, keine Schleife", async () => {
    const { hass, aufrufe } = erzeugeHass({
      antworten: { fahrzeuge: wirfFehler("unauthorized", "x") },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Keine Berechtigung."));
    await ruhe(20);
    expect(aufrufeVon(aufrufe, "rechte")).toHaveLength(2);
    expect(aufrufeVon(aufrufe, "fahrzeuge").length).toBeLessThanOrEqual(2);
  });

  it("unauthorized aus der Ansicht, Rechte inzwischen entzogen", async () => {
    let aufruf = 0;
    const { hass } = erzeugeHass({
      antworten: {
        rechte: () => {
          aufruf += 1;
          return aufruf === 1 ? RECHTE.erfassen : RECHTE.ohne;
        },
        fahrzeuge: wirfFehler("unauthorized", "x"),
      },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Kein Zugriff"));
    expect(suche(el, "nav")).toEqual([]);
  });

  it("späte Antwort nach Filterwechsel wird verworfen", async () => {
    const erste = aufschiebbar();
    const { hass, aufrufe } = erzeugeHass({
      rechte: RECHTE.finanz,
      antworten: {
        fahrzeuge: (n) =>
          n.mit_beendeten
            ? { eintraege: [fahrzeug(2, besitz())] }
            : erste.versprechen,
      },
    });
    const el = await oeffne(hass);
    await ruhe();
    suche(el, "input, [role=switch]")[0].click();
    await warte(el, (t) => t.includes("Testwagen 2"));
    erste.aufloesen({ eintraege: [fahrzeug(1, besitz())] });
    await ruhe();
    expect(text(el)).toContain("Testwagen 2");
    expect(text(el)).not.toContain("Testwagen 1");
    expect(aufrufeVon(aufrufe, "fahrzeuge").map((a) => a.mit_beendeten)).toEqual([false, true]);
  });

  it("späte Antwort nach Ansichtswechsel wird verworfen", async () => {
    const spaet = aufschiebbar();
    const { hass } = erzeugeHass({ antworten: { fahrzeuge: () => spaet.versprechen } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Fahrzeuge"));
    setzeRoute(el, adr("verwaltung"));
    await warte(el, (t) => t.includes("Papierkorb"));
    spaet.aufloesen({ eintraege: [fahrzeug(1, besitz())] });
    await ruhe();
    expect(text(el)).not.toContain("Testwagen 1");
    expect(text(el)).toContain("Papierkorb");
  });

  it("späte Fehlerantwort nach Ansichtswechsel wird verworfen", async () => {
    const spaet = aufschiebbar();
    const { hass } = erzeugeHass({ antworten: { fahrzeuge: () => spaet.versprechen } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Fahrzeuge"));
    setzeRoute(el, adr("verwaltung"));
    await warte(el, (t) => t.includes("Papierkorb"));
    spaet.ablehnen({ code: "nicht_bereit", message: "x" });
    await ruhe();
    expect(suche(el, "[role=alert]")).toEqual([]);
  });
});

// ------------------------------------------------------------ Pflichtprüfung 12
describe("Anmeldung", () => {
  it("zweimaliges Laden von panel.js löst keinen Fehler aus", async () => {
    const erste = await lade();
    vi.resetModules();
    await expect(import("../../custom_components/car_cost_pilot/frontend/panel.js")).resolves.toBeDefined();
    expect(customElements.get(PANEL)).toBe(erste);
  });
});

// ------------------------------------------------------------ Korrekturrunde 1 (AP6, N1)
// Pflichtprüfung 8: Nach einem Wechsel der Benutzer-ID verschwinden die alten Daten, auch wenn
// die Antwort des alten Aufrufs später eintrifft.
describe("Späte Antworten auf rechte", () => {
  /** `rechte` beantwortet der Reihe nach; ein Eintrag kann ein aufschiebbares Versprechen sein. */
  function reihenfolge(...antworten) {
    let nr = 0;
    return () => {
      const a = antworten[nr];
      nr += 1;
      return a && a.versprechen ? a.versprechen : a;
    };
  }
  const neuerBenutzer = (hass) => ({ ...hass, user: { id: "u2", is_admin: false } });

  it("späte Antwort des alten Benutzers überschreibt die Rechte des neuen nicht", async () => {
    const alt = aufschiebbar();
    const { hass, aufrufe } = erzeugeHass({
      antworten: { rechte: reihenfolge(alt, RECHTE.ohne), fahrzeuge: LISTE },
    });
    const el = await oeffne(hass);
    el.hass = neuerBenutzer(hass);
    await warte(el, (t) => t.includes("Kein Zugriff"));
    alt.aufloesen(RECHTE.admin);
    await ruhe();
    expect(text(el)).toContain("Kein Zugriff");
    expect(text(el)).not.toContain("Einstellungen");
    expect(suche(el, "nav")).toEqual([]);
    expect(aufruftypen(aufrufe)).toEqual(["rechte"]);
  });

  it("späte Fehlerantwort des alten Benutzers erzeugt keinen Fehlerzustand", async () => {
    const alt = aufschiebbar();
    const { hass } = erzeugeHass({
      antworten: { rechte: reihenfolge(alt, RECHTE.erfassen), fahrzeuge: LISTE },
    });
    const el = await oeffne(hass);
    el.hass = neuerBenutzer(hass);
    await warte(el, (t) => t.includes("Testwagen 1"));
    alt.ablehnen({ code: "nicht_bereit", message: "x" });
    await ruhe();
    expect(suche(el, "[role=alert]")).toEqual([]);
    expect(text(el)).toContain("Testwagen 1");
  });

  it("späte Antwort einer stillen Neuladung nach Benutzerwechsel wird verworfen", async () => {
    const still = aufschiebbar();
    let versuche = 0;
    const { hass } = erzeugeHass({
      antworten: {
        rechte: reihenfolge(RECHTE.erfassen, still, RECHTE.ohne),
        fahrzeuge: () => {
          versuche += 1;
          return versuche === 1 ? wirfFehler("unauthorized", "x") : LISTE;
        },
      },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Keine Berechtigung."));
    el.hass = neuerBenutzer(hass);
    await warte(el, (t) => t.includes("Kein Zugriff"));
    still.aufloesen(RECHTE.admin);
    await ruhe();
    expect(text(el)).toContain("Kein Zugriff");
    expect(suche(el, "nav")).toEqual([]);
  });

  it("stille Neuladung nach Benutzerwechsel, solange die Rechte laden: kein Fehlerzustand", async () => {
    const still = aufschiebbar();
    const neu = aufschiebbar();
    let versuche = 0;
    const { hass } = erzeugeHass({
      antworten: {
        rechte: reihenfolge(RECHTE.erfassen, still, neu),
        fahrzeuge: () => {
          versuche += 1;
          return versuche === 1 ? wirfFehler("unauthorized", "x") : LISTE;
        },
      },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Keine Berechtigung."));
    el.hass = neuerBenutzer(hass);
    await ruhe();
    still.aufloesen(RECHTE.erfassen);
    await ruhe();
    expect(suche(el, "[role=alert]")).toEqual([]);
    neu.aufloesen(RECHTE.ohne);
    await warte(el, (t) => t.includes("Kein Zugriff"));
    expect(suche(el, "[role=alert]")).toEqual([]);
  });
});
