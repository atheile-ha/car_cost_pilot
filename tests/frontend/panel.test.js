// AP6 Teil C: Verhalten von panel.js (Pflichtprüfungen 6, 8, 9, 10, 12).
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  PANEL,
  RECHTE,
  aufraeumen,
  aufrufeVon,
  aufruftypen,
  aufschiebbar,
  alleElemente,
  besitz,
  erzeugeHass,
  fahrzeug,
  lade,
  linkMitText,
  navLinks,
  oeffne,
  ruhe,
  setzeRoute,
  suche,
  text,
  warte,
  wirfFehler,
  wirfOhneCode,
} from "./hilfen.js";

afterEach(aufraeumen);

const LISTE = { eintraege: [fahrzeug(1, besitz())] };

// ------------------------------------------------------------ Pflichtprüfung 6
const MATRIX = [
  // [Name, Rechte, sichtbare Ansichten, Befehle beim Start, Kaufpreis sichtbar]
  ["Admin", RECHTE.admin, ["Fahrzeuge", "Verwaltung"], ["fahrzeuge", "rechte"], true],
  ["nur Erfassen", RECHTE.erfassen, ["Fahrzeuge"], ["fahrzeuge", "rechte"], false],
  ["nur Finanzdetails", RECHTE.finanz, ["Fahrzeuge"], ["fahrzeuge", "rechte"], true],
  ["Erfassen und Finanzdetails", RECHTE.beides, ["Fahrzeuge"], ["fahrzeuge", "rechte"], true],
  ["nur Verwalten", RECHTE.verwalten, ["Verwaltung"], ["einstellungen", "rechte"], false],
];

describe("Rechte-Matrix", () => {
  it.each(MATRIX)("%s", async (_name, rechte, ansichten, befehle, kaufpreis) => {
    const { hass, aufrufe } = erzeugeHass({
      rechte,
      antworten: {
        fahrzeuge: () => {
          const b = besitz();
          if (!rechte.finanzdetails) delete b.kaufpreis_cent;
          return { eintraege: [fahrzeug(1, b)] };
        },
      },
    });
    const el = await oeffne(hass);
    await warte(el, (t) => ansichten.every((a) => t.includes(a)));
    const links = navLinks(el).map((a) => a.textContent.trim());
    for (const a of ["Fahrzeuge", "Verwaltung"]) {
      expect(links.some((l) => l.includes(a))).toBe(ansichten.includes(a));
    }
    expect(aufruftypen(aufrufe)).toEqual(befehle);
    if (ansichten[0] === "Fahrzeuge") {
      await warte(el, (t) => t.includes("Testwagen 1"));
      expect(text(el).includes("Kaufpreis")).toBe(kaufpreis);
      expect(/\d[.,]\d{3}[.,]\d{2}\s?€/.test(text(el))).toBe(kaufpreis);
    }
  });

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
    expect(text(el)).not.toContain("Verwaltung");
  });

  it("maßgeblich ist nur die Antwort des Servers: Rechte ohne Admin-Kennzeichen", async () => {
    const { hass } = erzeugeHass({ rechte: RECHTE.verwalten, user: { id: "u1", is_admin: false } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Papierkorb"));
  });

  it("Ansichten erhalten nie hass", async () => {
    const { hass } = erzeugeHass({ antworten: { fahrzeuge: LISTE } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Testwagen 1"));
    for (const kind of alleElemente(el)) expect(kind.hass).toBeUndefined();
  });

  it("keine internen HA-Komponenten, Fehler und Schalter beschriftet", async () => {
    const { hass } = erzeugeHass({ antworten: { fahrzeuge: LISTE } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Testwagen 1"));
    expect(alleElemente(el).filter((e) => e.localName.startsWith("ha-"))).toEqual([]);
    expect(suche(el, "nav").length).toBe(1);
    expect(text(el)).toContain("Beendete anzeigen");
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
    await warte(el, (t) => t.includes("Beendete anzeigen"));
    el.hass = { ...hass, language: "en-GB" };
    await warte(el, (t) => !t.includes("Beendete anzeigen") && t.includes("Testwagen 1"));
  });

  it("Wechsel von narrow zeichnet neu und zeigt den Menüknopf", async () => {
    const { hass } = erzeugeHass({ antworten: { fahrzeuge: LISTE } });
    const el = await oeffne(hass);
    await warte(el, (t) => t.includes("Testwagen 1"));
    expect(suche(el, "button")).toHaveLength(0);
    el.narrow = true;
    await ruhe();
    expect(suche(el, "button").length).toBeGreaterThan(0);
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

// ------------------------------------------------------------ Pflichtprüfung 9
describe("Navigation", () => {
  async function mitAdmin(route) {
    const { hass, aufrufe } = erzeugeHass({
      antworten: { fahrzeuge: LISTE },
    });
    const el = await oeffne(hass, { route });
    await warte(el, (t) => t.includes("Verwaltung"));
    return { hass, aufrufe, el };
  }

  it("Direktaufruf einer erlaubten Ansicht", async () => {
    const { el } = await mitAdmin("/car_cost_pilot");
    const ziel = linkMitText(el, "Verwaltung").getAttribute("href");
    expect(ziel).toMatch(/^\/car_cost_pilot\/[^/]+$/);
    el.remove();
    const zweites = erzeugeHass();
    const direkt = await oeffne(zweites.hass, { route: ziel });
    await warte(direkt, (t) => t.includes("Papierkorb"));
    expect(linkMitText(direkt, "Verwaltung").getAttribute("aria-current")).toBe("page");
    expect(linkMitText(direkt, "Fahrzeuge").hasAttribute("aria-current")).toBe(false);
  });

  it("unbekannte Kennung: erste erlaubte Ansicht, Adresse ersetzt statt angehängt", async () => {
    const ersetzen = vi.spyOn(history, "replaceState");
    const anhaengen = vi.spyOn(history, "pushState");
    const { el } = await mitAdmin("/car_cost_pilot/gibt-es-nicht");
    await warte(el, (t) => t.includes("Testwagen 1"));
    expect(linkMitText(el, "Fahrzeuge").getAttribute("aria-current")).toBe("page");
    expect(ersetzen).toHaveBeenCalled();
    expect(String(ersetzen.mock.calls[0][2])).toBe(
      linkMitText(el, "Fahrzeuge").getAttribute("href"),
    );
    expect(anhaengen).not.toHaveBeenCalled();
  });

  it("nicht erlaubte Ansicht: erste erlaubte, nicht in der Navigation, nicht gezeichnet", async () => {
    const admin = erzeugeHass();
    const el0 = await oeffne(admin.hass);
    await warte(el0, (t) => t.includes("Verwaltung"));
    const verwaltung = linkMitText(el0, "Verwaltung").getAttribute("href");
    el0.remove();
    const { hass, aufrufe } = erzeugeHass({
      rechte: RECHTE.erfassen,
      antworten: { fahrzeuge: LISTE },
    });
    const el = await oeffne(hass, { route: verwaltung });
    await warte(el, (t) => t.includes("Testwagen 1"));
    expect(linkMitText(el, "Verwaltung")).toBeUndefined();
    expect(text(el)).not.toContain("Papierkorb");
    expect(aufruftypen(aufrufe)).not.toContain("einstellungen");
  });

  it("Klick auf einen Link hängt die Adresse an und meldet location-changed", async () => {
    const { el } = await mitAdmin("/car_cost_pilot");
    const anhaengen = vi.spyOn(history, "pushState");
    const gemeldet = [];
    window.addEventListener("location-changed", (e) => gemeldet.push(e));
    const link = linkMitText(el, "Verwaltung");
    link.click();
    expect(anhaengen).toHaveBeenCalled();
    expect(String(anhaengen.mock.calls[0][2])).toBe(link.getAttribute("href"));
    expect(gemeldet).toHaveLength(1);
    expect(gemeldet[0].detail.replace).toBe(false);
  });

  it("Zurück-Knopf: neue route wechselt die Ansicht", async () => {
    const { el } = await mitAdmin("/car_cost_pilot");
    const verwaltung = linkMitText(el, "Verwaltung").getAttribute("href");
    const fahrzeuge = linkMitText(el, "Fahrzeuge").getAttribute("href");
    setzeRoute(el, verwaltung);
    await warte(el, (t) => t.includes("Papierkorb"));
    setzeRoute(el, fahrzeuge);
    await warte(el, (t) => t.includes("Testwagen 1") && !t.includes("Papierkorb"));
  });

  // AP7a (C1): Bei narrow und Recht erfassen ist "Tanken" die Startansicht; das Fahrzeug der
  // Liste ist elektrisch und erscheint dort nicht.
  it.each([
    ["narrow", { narrow: true, dock: "docked" }, true, "Kein Fahrzeug zum Tanken vorhanden."],
    ["Seitenleiste immer verborgen", { narrow: false, dock: "always_hidden" }, true, "Testwagen 1"],
    ["breit mit Seitenleiste", { narrow: false, dock: "docked" }, false, "Testwagen 1"],
  ])("Menüknopf: %s", async (_n, { narrow, dock }, erwartet, startText) => {
    const { hass } = erzeugeHass({ dockedSidebar: dock, antworten: { fahrzeuge: LISTE } });
    const el = await oeffne(hass, { narrow });
    await warte(el, (t) => t.includes("Car Cost Pilot") && t.includes(startText));
    const gemeldet = [];
    document.addEventListener("hass-toggle-menu", (e) => gemeldet.push(e));
    for (const knopf of suche(el, "button")) knopf.click();
    expect(gemeldet.length > 0).toBe(erwartet);
    if (erwartet) {
      expect(gemeldet[0].bubbles).toBe(true);
      expect(gemeldet[0].composed).toBe(true);
    }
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
    await warte(el, (t) => t.includes("Verwaltung"));
    const verwaltung = linkMitText(el, "Verwaltung").getAttribute("href");
    setzeRoute(el, verwaltung);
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
    await warte(el, (t) => t.includes("Verwaltung"));
    setzeRoute(el, linkMitText(el, "Verwaltung").getAttribute("href"));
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
    expect(text(el)).not.toContain("Verwaltung");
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
