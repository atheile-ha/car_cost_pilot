// Nachtrag aus der Abnahme: Zeile statt „Details“ (N-B), Material je Position (N-C), Erste Fälligkeit (N-D).
// Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, energieEintrag, RECHTE, ruhe, suche, text } from "./hilfen.js";
import {
  benziner,
  beschriftung,
  fehlertext,
  feld,
  istPflicht,
  knopf,
  schalter,
  setze,
  tankung,
  uhr,
  uhrZurueck,
  umschalten,
} from "./hilfen-erfassung.js";
import { kategorieWaehlen, kostenFuellen, kostenOeffnen, kostenSpeichern, posten, tasten } from "./hilfen-kosten.js";
import { adr, kostenDialog, posAnlegen, positionHinzufuegen, rahmen, vorbereiten } from "./hilfen-ap7b.js";

const FELD = "Material/Teilenummern";
const ERSTE = "Erste Fälligkeit";
const WIEDERHOLEN = "Regelmäßig wiederholen";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

/** Eingabefelder, deren Beschriftung mit dem Text beginnt. */
const felder = (el, name) =>
  suche(el, "label")
    .filter((l) => beschriftung(l).startsWith(name))
    .map((l) => l.control ?? l.querySelector("input, select, textarea"))
    .filter(Boolean);

function schreibe(ctrl, wert) {
  ctrl.value = wert;
  ctrl.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
  ctrl.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
}

// ------------------------------------------------------------------ N-B
const energie = async (narrow) => {
  const r = await rahmen({
    route: adr("tankungen"),
    rechte: RECHTE.admin,
    narrow,
    fahrzeuge: [benziner(1)],
    antworten: { tankungen: { eintraege: [tankung(1, { kraftstoffsorte: "SORTE-EINS" })] }, tankungsliste: { eintraege: [] } },
    warteAuf: "SORTE-EINS",
  });
  await ruhe(8);
  return r;
};

describe.each([
  ["PC", false],
  ["Handy", true],
])("Energie ohne „Details“ (%s)", (_, narrow) => {
  it("test_N_B_es gibt keine Schaltfläche „Details“", async () => {
    const { el } = await energie(narrow);
    const details = suche(el, "button, a").filter((b) =>
      /^Details/.test((b.getAttribute("aria-label") ?? b.textContent).trim()),
    );
    expect(details).toHaveLength(0);
  });

  it("test_N_B_ein Klick auf die Zeile öffnet den Dialog", async () => {
    const { el } = await energie(narrow);
    expect(knopf(el, "Bearbeiten")).toBeUndefined();
    energieEintrag(el).click();
    await ruhe(8);
    expect(knopf(el, "Bearbeiten")).toBeDefined();
  });

  it.each(["Enter", " "])("test_N_B_die Zeile ist per Tastatur erreichbar und öffnet mit Taste %j", async (taste) => {
    const { el } = await energie(narrow);
    const treffer = energieEintrag(el);
    const zeile = treffer.closest("tr") ?? treffer;
    const ziel = [zeile, ...zeile.querySelectorAll("*")].find(
      (e) => e.localName === "button" || e.getAttribute("tabindex") === "0",
    );
    expect(ziel).toBeDefined();
    // Eine echte Schaltfläche löst Enter und Leertaste selbst als Klick aus.
    if (ziel.localName === "button") ziel.click();
    else ziel.dispatchEvent(new KeyboardEvent("keydown", { key: taste, bubbles: true, composed: true, cancelable: true }));
    await ruhe(8);
    expect(knopf(el, "Bearbeiten")).toBeDefined();
  });
});

// ------------------------------------------------------------------ N-C
const POSITIONEN = [
  { bezeichnung: "Teil-Alpha", betrag_cent: 3000, material: "Filter XY-1" },
  { bezeichnung: "Teil-Beta", betrag_cent: 2000 },
];

async function bearbeiten(extra) {
  const zeile = posten(1, { kategorie: "wartung", km: 1000, ...extra });
  const r = await kostenOeffnen({
    zeilen: [zeile],
    antworten: {
      fahrzeuge: { eintraege: [benziner(1, { pflichtfelder: { tankung: [], kostenposten: [], wartung: [] } })] },
      kostenposten_speichern: { id: "k1" },
    },
  });
  knopf(r.el, "Details").click();
  await ruhe(8);
  tasten(r.el, "Bearbeiten").at(-1).click();
  await ruhe(10);
  return r;
}

const gesendet = (aufrufe) => aufrufeVon(aufrufe, "kostenposten_speichern")[0].werte;

describe("Material je Position", () => {
  it("test_N_C_ein neuer Posten hat kein Feld für den ganzen Posten, jede Position ein eigenes optionales", async () => {
    const { el } = await kostenDialog();
    kategorieWaehlen(el, "pflege");
    await ruhe(4);
    expect(felder(el, "Material")).toHaveLength(0);
    positionHinzufuegen(el);
    await ruhe(3);
    positionHinzufuegen(el);
    await ruhe(3);
    expect(felder(el, FELD)).toHaveLength(2);
    expect(felder(el, "Material")).toHaveLength(2);
    for (const f of felder(el, FELD)) {
      expect(istPflicht(f)).toBe(false);
      expect(f.labels[0].textContent).toContain("(optional)");
    }
  });

  it("test_N_C_gesendet wird das Material in der Position, nicht am Posten", async () => {
    const { el, aufrufe } = await kostenDialog();
    await kostenFuellen(el, { betrag: undefined });
    await posAnlegen(el, [
      { bezeichnung: "Eins", betrag: "10,00" },
      { bezeichnung: "Zwei", betrag: "2,00" },
    ]);
    schreibe(felder(el, FELD)[0], "Filter XY-1");
    await ruhe(3);
    await kostenSpeichern(el);
    const w = gesendet(aufrufe);
    expect(w.positionen[0].material).toBe("Filter XY-1");
    expect(w.positionen[1].material || null).toBeNull();
    expect(w.material || null).toBeNull();
  });

  it("test_N_C_beim Bearbeiten bleibt das Material je Position erhalten", async () => {
    const { el, aufrufe } = await bearbeiten({ positionen: POSITIONEN, betrag_cent: 5000 });
    expect(felder(el, FELD).map((f) => f.value)).toEqual(["Filter XY-1", ""]);
    expect(felder(el, "Material")).toHaveLength(2);
    schreibe(felder(el, FELD)[1], "Dichtung Q-2");
    await ruhe(3);
    await kostenSpeichern(el);
    expect(gesendet(aufrufe).positionen.map((p) => p.material)).toEqual(["Filter XY-1", "Dichtung Q-2"]);
    expect(gesendet(aufrufe)).not.toHaveProperty("material");
  });

  it("test_N_C_ein gewählter Vorschlag wird in der Position gesendet", async () => {
    const { el, aufrufe } = await kostenDialog({
      antworten: { kostenposten_vorschlaege: (n) => ({ werte: n.feld === "material" ? ["Motoröl 5W30"] : [] }) },
    });
    await kostenFuellen(el, { betrag: undefined });
    await posAnlegen(el, [{ bezeichnung: "Eins", betrag: "10,00" }]);
    const c = felder(el, FELD)[0];
    c.focus();
    c.value = "Moto";
    c.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    await ruhe(3);
    suche(el, '[role="option"]').find((o) => o.textContent.trim() === "Motoröl 5W30").click();
    await ruhe(3);
    await kostenSpeichern(el);
    expect(gesendet(aufrufe).positionen[0].material).toBe("Motoröl 5W30");
  });

  it("test_N_C_auch mit Altwert am Posten gibt es nur die Felder der Positionen, nichts wird verschoben", async () => {
    const { el, aufrufe } = await bearbeiten({ material: "Altwert 5W30", positionen: POSITIONEN, betrag_cent: 5000 });
    expect(felder(el, "Material").map((f) => f.value)).toEqual(["Filter XY-1", ""]);
    setze(el, "Bezeichnung", "Neu");
    await ruhe(3);
    await kostenSpeichern(el);
    // Nur Geändertes wird gesendet: der Altwert bleibt am Posten gespeichert.
    expect(gesendet(aufrufe)).toEqual({ bezeichnung: "Neu" });
  });

  it("test_N_C_ohne Positionen erscheint beim Bearbeiten kein Feld für den ganzen Posten", async () => {
    const { el } = await bearbeiten({});
    expect(feld(el, "Bezeichnung").value).toBe("Posten 1");
    expect(felder(el, "Material")).toHaveLength(0);
  });

  it("test_N_C_die Details zeigen das Material der Position", async () => {
    const zeile = posten(1, { positionen: POSITIONEN });
    const { el } = await kostenOeffnen({ zeilen: [zeile] });
    knopf(el, "Details").click();
    await ruhe(8);
    expect(text(el)).toContain("Filter XY-1");
    expect(text(el)).not.toMatch(/null|undefined/);
  });
});

// ------------------------------------------------------------------ N-D
async function regelDialog() {
  const r = await kostenDialog({ rechte: RECHTE.admin, antworten: { regel_speichern: { id: "r9", gebucht: 0 } } });
  setze(r.el, "Datum", "2026-12-07");
  kategorieWaehlen(r.el, "versicherung");
  await ruhe(3);
  setze(r.el, "Bezeichnung", "Beitrag Beispiel");
  setze(r.el, "Betrag", "510,00");
  umschalten(schalter(r.el, WIEDERHOLEN));
  await ruhe(5);
  return r;
}

const regel = (aufrufe) => aufrufeVon(aufrufe, "regel_speichern")[0].werte;

describe("Erste Fälligkeit", () => {
  it("test_N_D_ohne Wiederholung gibt es das Feld nicht sichtbar", async () => {
    const { el } = await kostenDialog({ rechte: RECHTE.admin });
    const c = feld(el, ERSTE);
    let verborgen = c === undefined;
    for (let k = c; k; k = k.parentNode ?? k.host) if (k.hidden === true) verborgen = true;
    expect(verborgen).toBe(true);
  });

  it("test_N_D_Pflichtfeld, vorbelegt mit dem Datum und folgt ihm", async () => {
    const { el, aufrufe } = await regelDialog();
    const c = () => feld(el, ERSTE);
    expect(c()).toBeDefined();
    expect(istPflicht(c())).toBe(true);
    expect(c().value).toBe("2026-12-07");
    setze(el, "Datum", "2026-12-20");
    await ruhe(3);
    expect(c().value).toBe("2026-12-20");
    await kostenSpeichern(el);
    expect(regel(aufrufe).start).toBe("2026-12-20");
  });

  it("test_N_D_selbst geändert bleibt es und wird als start gesendet, auch in der Zukunft", async () => {
    const { el, aufrufe } = await regelDialog();
    setze(el, ERSTE, "2027-03-01");
    await ruhe(3);
    setze(el, "Datum", "2026-12-20");
    await ruhe(3);
    expect(feld(el, ERSTE).value).toBe("2027-03-01");
    await kostenSpeichern(el);
    expect(regel(aufrufe).start).toBe("2027-03-01");
    expect(aufrufeVon(aufrufe, "kostenposten_speichern")).toHaveLength(0);
  });

  // Ein Jahr mit fünf Stellen nimmt das Datumsfeld des Browsers an, ein Buchungsdatum ist es nicht.
  it.each([
    ["leer", ""],
    ["mit fünfstelligem Jahr", "20270-03-01"],
  ])("test_N_D_%s wird nicht gespeichert und am Feld gemeldet", async (_, wert) => {
    const { el, aufrufe } = await regelDialog();
    setze(el, ERSTE, wert);
    await ruhe(3);
    expect(feld(el, ERSTE).value).toBe(wert);
    await kostenSpeichern(el);
    expect(aufrufeVon(aufrufe, "regel_speichern")).toHaveLength(0);
    expect(fehlertext(feld(el, ERSTE))).not.toBe("");
  });
});
