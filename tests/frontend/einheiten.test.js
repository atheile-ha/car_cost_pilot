// Mengeneinheit je Kraftstoffart: Erdgas wird an jeder Stelle in kg geführt, Benzin in Litern. Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { eintragZeile, alleElemente, aufraeumen, RECHTE, ruhe, suche, text } from "./hilfen.js";
import {
  ansichtOeffnen,
  benziner,
  feld,
  knopf,
  ruecklauf,
  setze,
  tankung,
  TANKEN,
  uhr,
  uhrZurueck,
  waehle,
} from "./hilfen-erfassung.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";
import { mengeneinheit } from "../../custom_components/car_cost_pilot/frontend/format.js";
import { detail, kachel, kennzahlen, tabellenDialoge, tankungMit, vergleich } from "./hilfen-fahrzeuge.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

it.each([
  ["cng", "kg"],
  ["strom", "kWh"],
  ["benzin", "L"],
  ["diesel", "L"],
])("die Mengeneinheit von %s ist %s", (art, einheit) => {
  expect(mengeneinheit(art)).toBe(einheit);
});

const LITER = /Liter|litre|(?<![\p{L}_])[lL](?![\p{L}_])/u;
const KILOGRAMM = /Kilogramm|(?<![\p{L}_])kg(?![\p{L}_])/u;

const cng = () => benziner(1, { kraftstoffart: "cng", kraftstoffsorte_standard: null });
const ARTEN = [
  ["Erdgas", cng, "Kilogramm", "kg", KILOGRAMM, LITER],
  ["Benzin", () => benziner(1), "Liter", "L", LITER, KILOGRAMM],
];

/** Sichtbarer Text samt Beschriftungen für Screenreader und Titel. */
function alles(el) {
  const merkmale = alleElemente(el).flatMap((e) =>
    ["aria-label", "title", "aria-valuetext", "placeholder"].map((a) => e.getAttribute(a)).filter(Boolean),
  );
  return [text(el), ...merkmale].join(" | ");
}

function pruefe(inhalt, ja, nein) {
  expect(inhalt).toMatch(ja);
  const treffer = inhalt.match(nein);
  expect(treffer && inhalt.slice(Math.max(0, treffer.index - 60), treffer.index + 30)).toBeNull();
}

async function formular(fahrzeug, antworten = {}) {
  return ansichtOeffnen(TANKEN, {
    antworten: { fahrzeuge: { eintraege: [fahrzeug] }, ...antworten },
    warteAuf: "Kilometerstand",
  });
}

describe.each(ARTEN)("Einheit bei %s", (_art, fahrzeug, wort, kurz, ja, nein) => {
  it(`test_p8_formular_nennt_den_preis_je_${wort}`, async () => {
    const { el } = await formular(fahrzeug());
    expect(feld(el, `Preis je ${wort}`)).toBeTruthy();
    pruefe(alles(el), ja, nein);
  });

  it(`test_p8_meldungen_bei_ungueltiger_menge_in_${kurz}`, async () => {
    const { el } = await formular(fahrzeug());
    setze(el, "Kilometerstand", "51000");
    setze(el, "Menge", "0");
    setze(el, "Gesamtpreis", "20");
    knopf(el, "Tankung speichern").click();
    await ruhe(8);
    expect(text(el)).toContain("Bitte eine Menge von");
    pruefe(alles(el), ja, nein);
  });

  it(`test_p8_tankvolumen_warnung_und_erfolgsmeldung_in_${kurz}`, async () => {
    const { el, aufrufe } = await formular(fahrzeug(), {
      tankung_speichern: ruecklauf({ gefahren: 500, cent_je_liter: "119.9", l_100km: "5.10" }),
    });
    setze(el, "Kilometerstand", "51000");
    setze(el, "Menge", "60");
    setze(el, "Gesamtpreis", "72");
    await ruhe(4);
    expect(text(el)).toContain("Tankvolumen");
    pruefe(alles(el), ja, nein);
    knopf(el, "Tankung speichern").click();
    await ruhe(10);
    expect(aufrufe.some((a) => a.type.endsWith("/tankung_speichern"))).toBe(true);
    expect(text(el)).toContain("/100 km");
    pruefe(alles(el), ja, nein);
  });

  it.each([
    ["breit", false],
    ["schmal", true],
  ])(`test_p8_liste_und_einzelansicht_%s_in_${kurz}`, async (_n, narrow) => {
    const zeile = tankung(1, { kraftstoffsorte: null });
    const { el } = await rahmen({
      route: adr("tankungen"),
      narrow,
      fahrzeuge: [fahrzeug()],
      antworten: {
        tankungen: { eintraege: [zeile] },
        tankungsliste: {
          eintraege: [ruecklauf({ gefahren: 500, cent_je_liter: "119.9", l_100km: "7.20" })],
        },
      },
      warteAuf: "Testwagen 1",
    });
    await ruhe(8);
    expect(text(el)).toContain("7,20");
    pruefe(alles(el), ja, nein);
    (narrow ? eintragZeile(el, "7,20") : knopf(el, "Details")).click();
    await ruhe(8);
    const dialog = suche(el, "ccp-dialog").at(-1);
    expect(dialog, "Einzelansicht").toBeTruthy();
    expect(text(dialog)).toContain(`Preis je ${wort}`);
    pruefe(alles(dialog), ja, nein);
  });

  it(`test_p8_detailansicht_diagramme_und_fahrzeugdaten_in_${kurz}`, async () => {
    const f = fahrzeug();
    const k = kennzahlen("f1");
    k.verbrauch.segmente = [
      { ende_id: "t1", l_100km: 5.3, anzeige: 5.2 },
      { ende_id: "t2", l_100km: 5.1, anzeige: 5.0 },
    ];
    const eintraege = [tankungMit(1, 40), tankungMit(2, 90)];
    const { el } = await detail({ fahrzeuge: [f], k, antworten: { tankungen: { eintraege } } });
    await ruhe(10);
    pruefe(alles(el), ja, nein);
    expect(alles(el)).toContain(`€/${kurz}`);
    expect(alles(el)).toContain(`${kurz}/100 km`);
    expect(alles(el)).toContain(`50 ${kurz}`);
    const dialoge = await tabellenDialoge(el);
    expect(dialoge.length).toBeGreaterThan(1);
    for (const d of dialoge) expect(d.inhalt).not.toMatch(nein);
  });

  it(`test_p8_kennzahlen_der_kachel_in_${kurz}`, async () => {
    const f = fahrzeug();
    const k = kennzahlen("f1");
    delete k.kosten;
    const { el } = await kachel({ fahrzeuge: [f], vergleichAntwort: vergleich([k]) });
    await ruhe(10);
    expect(text(el)).toContain(`${kurz}/100 km`);
    pruefe(alles(el), ja, nein);
  });

  it(`test_p8_fahrzeugdialog_fuehrt_das_tankvolumen_in_${kurz}`, async () => {
    const { el } = await rahmen({
      route: adr("verwaltung/fahrzeuge"),
      rechte: RECHTE.admin,
      fahrzeuge: [{ ...benziner(1), besitz: null }],
    });
    await ruhe(8);
    knopf(el, "Neues Fahrzeug").click();
    await ruhe(8);
    await waehle(el, "Kraftstoffart", kurz === "kg" ? "CNG" : "Benzin");
    await ruhe(8);
    expect(feld(el, "Tankvolumen")).toBeTruthy();
    const dialog = suche(el, "ccp-dialog").at(-1);
    pruefe(alles(dialog).replace(/Autogas \(LPG\)|Erdgas \(CNG\)/g, ""), ja, nein);
  });
});
