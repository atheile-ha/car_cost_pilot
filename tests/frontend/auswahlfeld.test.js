// AP7c Teil B1, Pflichtprüfung 8: Auswahlfeld (Verhalten im jsdom). Schnittstelle siehe hilfen-ap7c-b.js.
// Nicht hier prüfbar (kein Layout im jsdom): Liste im Fluss und 44 px Zeilenhöhe bei 390 px; das gehört in die Sichtprüfung.
import { afterEach, describe, expect, it } from "vitest";
import "../../custom_components/car_cost_pilot/frontend/bausteine/auswahlfeld.js";
import {
  LAENDER,
  eingabe,
  erwarteOffen,
  feld,
  finde,
  lauscher,
  liste,
  optionTexte,
  optionen,
  sichtbarerText,
  taste,
  tippe,
  verlasse,
  zugaenglicherName,
} from "./hilfen-ap7c-b.js";

afterEach(() => {
  document.body.innerHTML = "";
});

const bezeichnungen = (el) => optionTexte(el);
const mitText = (el, teil) => bezeichnungen(el).some((t) => t.includes(teil));

describe("P8 Filter", () => {
  it("P8 Groß- und Kleinschreibung sowie Akzente werden ignoriert", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    await tippe(el, "osterreich");
    expect(mitText(el, "Österreich")).toBe(true);
    await tippe(el, "DANEMARK");
    expect(mitText(el, "Dänemark")).toBe(true);
  });

  it("P8 Treffer am Wortanfang stehen vor Treffern in der Wortmitte", async () => {
    const el = await feld({
      art: "auswahl",
      eintraege: [
        { schluessel: "p", text: "Prom" },
        { schluessel: "a", text: "Aaron" },
        { schluessel: "r", text: "Roman" },
      ],
    });
    await tippe(el, "rom");
    const t = bezeichnungen(el);
    const roman = t.findIndex((x) => x.includes("Roman"));
    const prom = t.findIndex((x) => x.includes("Prom"));
    expect(roman).toBeGreaterThanOrEqual(0);
    expect(prom).toBeGreaterThan(roman);
    expect(t.some((x) => x.includes("Aaron"))).toBe(false);
  });

  it("P8 bei Ländern findet auch der Code: „ch“ findet Schweiz", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    await tippe(el, "ch");
    expect(mitText(el, "Schweiz")).toBe(true);
    const t = bezeichnungen(el);
    // Treffer am Wortanfang (Chile, China) vor dem Treffer in der Wortmitte (Tschechien).
    expect(t.findIndex((x) => x.includes("Chile"))).toBeLessThan(t.findIndex((x) => x.includes("Tschechien")));
  });

  it("P8 die Pfeiltaste führt über die sichtbaren Zeilen hinaus und zeigt die aktive Zeile", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    for (let i = 0; i < 11; i += 1) await taste(el, "ArrowDown");
    const id = eingabe(el).getAttribute("aria-activedescendant");
    expect(id).toBeTruthy();
    expect(optionen(el).map((o) => o.id)).toContain(id);
    expect(optionen(el).length).toBeLessThanOrEqual(8);
  });

  it("P8 ohne Treffer steht bei art frei kein „Keine Treffer“", async () => {
    const el = await feld({ art: "frei", eintraege: [{ schluessel: "Nord", text: "Nord" }] });
    await tippe(el, "zzzz");
    expect(optionen(el)).toHaveLength(0);
    expect(sichtbarerText(el)).not.toContain("Keine Treffer");
  });

  it("P8 höchstens 8 Zeilen sind sichtbar", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    await taste(el, "ArrowDown");
    expect(optionen(el).length).toBeGreaterThan(0);
    expect(optionen(el).length).toBeLessThanOrEqual(8);
  });

  it("P8 ohne Treffer steht „Keine Treffer“ bei art auswahl", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    await tippe(el, "zzzz");
    expect(sichtbarerText(el)).toContain("Keine Treffer");
    expect(optionen(el)).toHaveLength(0);
  });

  it("P8 bei art frei gibt es ohne Treffer keine Liste und der Text bleibt gültig", async () => {
    const el = await feld({ art: "frei", beschriftung: "Ort", eintraege: [{ schluessel: "a", text: "Aachen" }] });
    const werte = lauscher(el);
    await tippe(el, "Zwickau");
    expect(sichtbarerText(el)).not.toContain("Keine Treffer");
    expect(optionen(el)).toHaveLength(0);
    await taste(el, "Enter");
    await verlasse(el);
    expect(werte.at(-1)).toBe("Zwickau");
    expect(sichtbarerText(el)).not.toContain("Bitte aus der Liste wählen");
  });
});

describe("P8 Pfeil am Feld", () => {
  it("P8 der Pfeil öffnet die Liste, ohne dem Eingabefeld den Fokus zu nehmen", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    const [pfeil] = finde(el, "[aria-hidden=true]");
    const druck = new MouseEvent("mousedown", { bubbles: true, cancelable: true, composed: true });
    pfeil.dispatchEvent(druck);
    expect(druck.defaultPrevented).toBe(true);
    pfeil.dispatchEvent(new MouseEvent("click", { bubbles: true, composed: true }));
    await el.updateComplete;
    erwarteOffen(el, true);
  });
});

describe("P8 Tastatur und ARIA", () => {
  it("P8 Rollen: combobox mit Namen, listbox, option mit aria-selected", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    const box = eingabe(el);
    expect(box).toBeTruthy();
    expect(zugaenglicherName(box)).toContain("Land");
    erwarteOffen(el, false);
    await tippe(el, "de");
    erwarteOffen(el, true);
    const lb = liste(el);
    expect(lb).toBeTruthy();
    expect(box.getAttribute("aria-controls")).toBe(lb.id);
    expect(lb.id).not.toBe("");
    for (const o of optionen(el)) expect(["true", "false"]).toContain(o.getAttribute("aria-selected"));
  });

  it("P8 Pfeil nach unten und oben setzen aria-activedescendant, Enter wählt, die Liste schließt", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    const werte = lauscher(el);
    await tippe(el, "i");
    const anzahl = optionen(el).length;
    expect(anzahl).toBeGreaterThan(1);
    await taste(el, "ArrowDown");
    const erste = optionen(el).find((o) => o.id === eingabe(el).getAttribute("aria-activedescendant"));
    expect(erste).toBeTruthy();
    expect(erste.getAttribute("aria-selected")).toBe("true");
    await taste(el, "ArrowDown");
    const zweite = optionen(el).find((o) => o.id === eingabe(el).getAttribute("aria-activedescendant"));
    expect(zweite).toBeTruthy();
    expect(zweite.id).not.toBe(erste.id);
    await taste(el, "ArrowUp");
    expect(eingabe(el).getAttribute("aria-activedescendant")).toBe(erste.id);
    await taste(el, "Enter");
    expect(werte).toHaveLength(1);
    expect(LAENDER.map((l) => l.schluessel)).toContain(werte[0]);
    expect(erste.textContent).toContain(LAENDER.find((l) => l.schluessel === werte[0]).text);
    erwarteOffen(el, false);
  });

  it("P8 Escape schließt die Liste und reicht die Taste nicht weiter (Dialog bleibt offen)", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    let weitergereicht = 0;
    document.body.addEventListener("keydown", (e) => {
      if (e.key === "Escape") weitergereicht += 1;
    });
    await tippe(el, "de");
    erwarteOffen(el, true);
    await taste(el, "Escape");
    erwarteOffen(el, false);
    expect(weitergereicht).toBe(0);
  });

  it("P8 Tab verlässt das Feld und wird nicht abgefangen", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    await tippe(el, "de");
    const ereignis = await taste(el, "Tab");
    expect(ereignis.defaultPrevented).toBe(false);
  });
});

describe("P8 art auswahl", () => {
  it("P8 fremder Text beim Verlassen zeigt „Bitte aus der Liste wählen“, der letzte gültige Wert bleibt", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER, wert: "DE" });
    const werte = lauscher(el);
    await tippe(el, "Atlantis");
    await verlasse(el);
    expect(sichtbarerText(el)).toContain("Bitte aus der Liste wählen");
    expect(el.wert).toBe("DE");
    expect(werte).not.toContain("Atlantis");
  });

  it("P8 ein gültiger Wert zeigt keinen Fehler", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER, wert: "DE" });
    await verlasse(el);
    expect(sichtbarerText(el)).not.toContain("Bitte aus der Liste wählen");
  });

  it("P8 ein Wert, der nicht mehr in der Liste steht, bleibt erhalten und wählbar", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER, wert: "LT" });
    expect(eingabe(el).value).toContain("LT");
    await taste(el, "ArrowDown");
    await verlasse(el);
    expect(el.wert).toBe("LT");
    expect(sichtbarerText(el)).not.toContain("Bitte aus der Liste wählen");
  });
});

describe("P8 art frei", () => {
  it("P8 ein Vorschlag füllt das Feld", async () => {
    const el = await feld({
      art: "frei",
      beschriftung: "Ort",
      eintraege: [{ schluessel: "Aachen", text: "Aachen" }, { schluessel: "Augsburg", text: "Augsburg" }],
    });
    const werte = lauscher(el);
    await tippe(el, "aach");
    await taste(el, "ArrowDown");
    await taste(el, "Enter");
    expect(eingabe(el).value).toBe("Aachen");
    expect(werte.at(-1)).toBe("Aachen");
  });
});

describe("P8 art mehrfach", () => {
  const chip = (el, name) => finde(el, `[aria-label="Tag ${name} entfernen"]`);

  const TAGS = [{ schluessel: "Urlaub", text: "Urlaub" }, { schluessel: "Arbeit", text: "Arbeit" }];

  it("P8 die Wahl eines vorhandenen Tags fügt einen Chip mit „Tag … entfernen“ hinzu, Doppelte werden verworfen", async () => {
    const el = await feld({ art: "mehrfach", beschriftung: "Tags", eintraege: TAGS, wert: [] });
    const werte = lauscher(el);
    await tippe(el, "Urlaub");
    await taste(el, "ArrowDown");
    await taste(el, "Enter");
    expect(chip(el, "Urlaub")).toHaveLength(1);
    expect(werte.at(-1)).toEqual(["Urlaub"]);
    await tippe(el, "Urlaub");
    await taste(el, "ArrowDown");
    await taste(el, "Enter");
    expect(chip(el, "Urlaub")).toHaveLength(1);
    expect(el.wert).toEqual(["Urlaub"]);
  });

  it("P8 freier Text ergibt keinen neuen Tag, neue Tags entstehen nur in den Einstellungen", async () => {
    const el = await feld({ art: "mehrfach", beschriftung: "Tags", eintraege: TAGS, wert: [] });
    await tippe(el, "Neuer Tag");
    await taste(el, "Enter");
    expect(chip(el, "Neuer Tag")).toHaveLength(0);
    expect(el.wert).toEqual([]);
  });

  it("P8 Rücktaste im leeren Feld entfernt den letzten Chip", async () => {
    const el = await feld({ art: "mehrfach", beschriftung: "Tags", eintraege: [], wert: ["Arbeit", "Urlaub"] });
    const werte = lauscher(el);
    expect(eingabe(el).value).toBe("");
    await taste(el, "Backspace");
    expect(chip(el, "Urlaub")).toHaveLength(0);
    expect(chip(el, "Arbeit")).toHaveLength(1);
    expect(werte.at(-1)).toEqual(["Arbeit"]);
  });

  it("P8 ein Klick auf das Kreuz entfernt den Chip", async () => {
    const el = await feld({ art: "mehrfach", beschriftung: "Tags", eintraege: [], wert: ["Arbeit", "Urlaub"] });
    chip(el, "Arbeit")[0].click();
    await el.updateComplete;
    expect(chip(el, "Arbeit")).toHaveLength(0);
    expect(el.wert).toEqual(["Urlaub"]);
  });
});

describe("P8 Maskierung", () => {
  const schadtext = "<img src=x onerror=window.__ccpAngriff=1>";

  it("P8 Einträge und Vorschläge werden als Text dargestellt", async () => {
    const el = await feld({
      art: "frei",
      beschriftung: "Ort",
      eintraege: [{ schluessel: "x", text: schadtext }],
    });
    await tippe(el, "img");
    expect(finde(el, "img")).toHaveLength(0);
    expect(optionTexte(el).join(" ")).toContain("<img src=x");
    expect(window.__ccpAngriff).toBeUndefined();
  });

  it("P8 Chips werden als Text dargestellt", async () => {
    const el = await feld({ art: "mehrfach", beschriftung: "Tags", eintraege: [], wert: [schadtext] });
    expect(finde(el, "img")).toHaveLength(0);
    expect(sichtbarerText(el)).toContain("<img src=x");
    expect(window.__ccpAngriff).toBeUndefined();
  });
});

describe("P8 Verlassen, Tastatur und Rollen", () => {
  const fehlerZeigt = (el) => sichtbarerText(el).includes("Bitte aus der Liste wählen");
  const viele = () => Array.from({ length: 30 }, (_, i) => ({ schluessel: `s${i}`, text: `Eintrag ${String(i).padStart(2, "0")}` }));
  const zeilen = () => {
    Object.defineProperty(HTMLElement.prototype, "offsetHeight", { configurable: true, get: () => 44 });
  };
  afterEach(() => delete HTMLElement.prototype.offsetHeight);

  it("P8 freie Eingabe bleibt beim Verlassen stehen", async () => {
    const el = await feld({ art: "frei", eintraege: LAENDER });
    const werte = lauscher(el);
    await tippe(el, "Andorra");
    await verlasse(el);
    expect(werte).toEqual(["Andorra"]);
  });

  it("P8 bei Mehrfachauswahl wird angefangener Text beim Verlassen verworfen", async () => {
    const el = await feld({ art: "mehrfach", eintraege: LAENDER, wert: [] });
    const werte = lauscher(el);
    await tippe(el, "Deutschl");
    await verlasse(el);
    expect(werte).toEqual([]);
    expect(eingabe(el).value).toBe("");
  });

  it("P8 Auswahl: ein genau passender Text wählt den Eintrag, sonst erscheint ein Hinweis", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    const werte = lauscher(el);
    await tippe(el, "osterreich");
    await verlasse(el);
    expect(werte).toEqual(["AT"]);
    expect(fehlerZeigt(el)).toBe(false);
    await tippe(el, "Nirgendwo");
    expect(sichtbarerText(el)).toContain("Keine Treffer");
    await verlasse(el);
    expect(werte).toEqual(["AT"]);
    expect(fehlerZeigt(el)).toBe(true);
    expect(eingabe(el).getAttribute("aria-invalid")).toBe("true");
  });

  it("P8 die Liste folgt dem Rollen, die Pfeiltaste nach oben holt die aktive Zeile wieder ins Bild", async () => {
    zeilen();
    const el = await feld({ art: "auswahl", eintraege: viele() });
    await tippe(el, "Eintrag");
    await taste(el, "ArrowDown");
    liste(el).scrollTop = 440;
    liste(el).dispatchEvent(new Event("scroll"));
    await el.updateComplete;
    expect(mitText(el, "Eintrag 10")).toBe(true);
    expect(mitText(el, "Eintrag 00")).toBe(false);
    await taste(el, "ArrowUp");
    expect(mitText(el, "Eintrag 00")).toBe(true);
    liste(el).scrollTop = 100000;
    liste(el).dispatchEvent(new Event("scroll"));
    await el.updateComplete;
    expect(mitText(el, "Eintrag 29")).toBe(true);
  });

  it("P8 das Drücken auf eine Zeile nimmt dem Eingabefeld den Fokus nicht", async () => {
    const el = await feld({ art: "auswahl", eintraege: LAENDER });
    await tippe(el, "sch");
    const ereignis = new MouseEvent("mousedown", { bubbles: true, cancelable: true });
    optionen(el)[0].dispatchEvent(ereignis);
    expect(ereignis.defaultPrevented).toBe(true);
  });
});
