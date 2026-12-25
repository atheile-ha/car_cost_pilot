// AP7b-K B2 (Pflichtprüfung 4): Füllstand und "Vollgetankt" beim Ändern einer Tankung.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, aufrufeVon, RECHTE, ruhe, energieEintrag, oeffneEintrag } from "./hilfen.js";
import { benziner, feld, fehlertext, knopf, schalter, setze, tankung, uhr, uhrZurueck, umschalten } from "./hilfen-erfassung.js";
import { adr, rahmen, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  uhrZurueck();
  aufraeumen();
});

async function klick(el, name) {
  knopf(el, name).click();
  await ruhe(6);
}

async function bearbeiten(felder) {
  const zeilen = [tankung(1, { km: 5000, ...felder })];
  const umgebung = await rahmen({
    route: adr("tankungen"),
    rechte: RECHTE.admin,
    fahrzeuge: [benziner(1)],
    antworten: { tankungsliste: { eintraege: zeilen }, tankungen: { eintraege: zeilen } },
    warteAuf: "Testwagen 1",
  });
  await oeffneEintrag(umgebung.el);
  await klick(umgebung.el, "Bearbeiten");
  return umgebung;
}

async function gesendet({ el, aufrufe }) {
  await klick(el, "Speichern");
  const alle = aufrufeVon(aufrufe, "tankung_speichern");
  expect(alle).toHaveLength(1);
  return alle[0].werte;
}

describe("Füllstand beim Ändern", () => {
  it("Vollgetankt einschalten sendet den gespeicherten Füllstand als leer mit", async () => {
    const u = await bearbeiten({ voll: 0, fuellstand_prozent: 60 });
    umschalten(schalter(u.el, "Vollgetankt"));
    await ruhe(3);
    const werte = await gesendet(u);
    expect([true, 1]).toContain(werte.voll);
    expect(werte).toHaveProperty("fuellstand_prozent", null);
  });

  it("auch ein vor dem Einschalten geänderter Füllstand wird nicht gesendet", async () => {
    const u = await bearbeiten({ voll: 0, fuellstand_prozent: 60 });
    setze(u.el, "Füllstand nachher", "70");
    await ruhe(3);
    umschalten(schalter(u.el, "Vollgetankt"));
    await ruhe(3);
    const werte = await gesendet(u);
    expect([true, 1]).toContain(werte.voll);
    expect(werte).toHaveProperty("fuellstand_prozent", null);
  });

  it("eine volle Tankung zu ändern sendet keinen Füllstand", async () => {
    const u = await bearbeiten({ voll: 1, fuellstand_prozent: null });
    setze(u.el, "Kommentar", "Nachtrag");
    await ruhe(3);
    const werte = await gesendet(u);
    expect(werte.kommentar).toBe("Nachtrag");
    expect(werte.fuellstand_prozent ?? null).toBeNull();
  });

  it("test_p04_gespeicherter_fuellstand_vorher_steht_im_formular_und_bleibt_erhalten", async () => {
    const u = await bearbeiten({ voll: 0, fuellstand_vorher_prozent: 20, fuellstand_prozent: 60 });
    expect(feld(u.el, "Füllstand vorher").value).toBe("20");
    setze(u.el, "Kommentar", "Nachtrag");
    await ruhe(3);
    const werte = await gesendet(u);
    // Nicht gesendete Felder bleiben unverändert; gesendete dürfen die Stände nicht ändern.
    expect({ fuellstand_vorher_prozent: 20, fuellstand_prozent: 60, ...werte }).toMatchObject({
      fuellstand_vorher_prozent: 20,
      fuellstand_prozent: 60,
    });
  });

  it.each(["100", "-1"])("test_p03_fuellstand_vorher_%s_wird_am_feld_abgelehnt", async (wert) => {
    const u = await bearbeiten({ voll: 0, fuellstand_prozent: null });
    setze(u.el, "Füllstand vorher", wert);
    await ruhe(3);
    await klick(u.el, "Speichern");
    expect(aufrufeVon(u.aufrufe, "tankung_speichern")).toHaveLength(0);
    expect(fehlertext(feld(u.el, "Füllstand vorher"))).not.toBe("");
  });
});
