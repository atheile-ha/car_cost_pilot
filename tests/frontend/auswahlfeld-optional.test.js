// Freiwillige Auswahlfelder tragen „(optional)“, Pflichtfelder nicht (AP7b B6). Alle Daten sind erfunden.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { aufraeumen, ruhe, suche } from "./hilfen.js";
import { benziner, feld, uhr, uhrZurueck } from "./hilfen-erfassung.js";
import { kostenDialog, vorbereiten } from "./hilfen-ap7b.js";

beforeEach(() => {
  vorbereiten();
  uhr();
});
afterEach(() => {
  aufraeumen();
  uhrZurueck();
});

describe("Kennzeichnung freiwilliger Auswahlfelder", () => {
  it.each([
    ["Durchgeführt von", "durchgefuehrt_von", false],
    ["Material", "material", false],
    ["Durchgeführt von", "durchgefuehrt_von", true],
    ["Material", "material", true],
  ])("%s (Profil %s, Pflicht %s)", async (name, schluessel, pflicht) => {
    const profil = pflicht ? [schluessel] : [];
    const { el } = await kostenDialog({
      fahrzeuge: [benziner(1, { pflichtfelder: { tankung: [], kostenposten: profil, wartung: profil } })],
    });
    for (const s of suche(el, "summary")) s.click();
    await ruhe(4);
    const ctrl = feld(el, name);
    expect(ctrl, name).toBeTruthy();
    const beschriftet = ctrl.labels[0].textContent;
    if (pflicht) expect(beschriftet).not.toContain("(optional)");
    else expect(beschriftet).toContain("(optional)");
  });
});
