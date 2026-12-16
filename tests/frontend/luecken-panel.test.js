// AP7a: Navigation von der Kostenansicht zu den offenen Posten über das Panel (D2).
import { afterEach, describe, expect, it, vi } from "vitest";
import { aufraeumen, RECHTE, suche } from "./hilfen.js";
import { kostenOeffnen, offen } from "./hilfen-kosten.js";

afterEach(aufraeumen);

describe("Link Offene Posten", () => {
  it("hängt die Adresse an und meldet location-changed", async () => {
    const { el } = await kostenOeffnen({
      zeilen: [offen(2, { bezeichnung: "Offene-Regel" })],
      rechte: RECHTE.beides,
      warteAuf: "Offene-Regel",
    });
    const anhaengen = vi.spyOn(history, "pushState");
    const gemeldet = [];
    const hoerer = (e) => gemeldet.push(e);
    window.addEventListener("location-changed", hoerer);
    // Der Link in der Kostenansicht, nicht der in der Navigation des Panels.
    const links = suche(el, "a").filter((a) => /Offene Posten/.test(a.textContent) && !a.closest("nav"));
    expect(links).toHaveLength(1);
    links[0].click();
    window.removeEventListener("location-changed", hoerer);
    expect(anhaengen).toHaveBeenCalled();
    expect(String(anhaengen.mock.calls[0][2])).toContain("offen");
    expect(gemeldet).toHaveLength(1);
    expect(gemeldet[0].detail.replace).toBe(false);
  });
});
