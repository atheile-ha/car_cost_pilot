// AP7b Teil B: Vorlagenfunktionen für Fahrzeugwahl, Umschaltgruppen und Chips (wahl.js).
import { render } from "../../custom_components/car_cost_pilot/frontend/vendor/lit/lit-all.min.js";
import { afterEach, describe, expect, it } from "vitest";
import {
  chips,
  fahrzeugwahl,
  istInaktiv,
  umschaltgruppe,
  waehlbareFahrzeuge,
} from "../../custom_components/car_cost_pilot/frontend/bausteine/wahl.js";

const T = { inaktiv: "(inaktiv)", fahrzeug: "Fahrzeug" };
const FAHRZEUGE = [
  { id: "a", name: "Testwagen 1", antrieb: "benzin" },
  { id: "b", name: "Testwagen 2", antrieb: "elektro" },
  { id: "c", name: "Testwagen 3", antrieb: "diesel", besitz: { start: "2020-01-01", ende: "2023-01-01" } },
  { id: "d", name: "Testwagen 4", antrieb: "benzin", besitz: { start: "2020-01-01" } },
];

const behaelter = [];
function zeige(vorlage) {
  const div = document.createElement("div");
  document.body.appendChild(div);
  behaelter.push(div);
  render(vorlage, div);
  return div;
}
afterEach(() => behaelter.splice(0).forEach((d) => d.remove()));

const ids = (liste) => liste.map((f) => f.id);

describe("Fahrzeuge für die Auswahl", () => {
  it("inaktiv ist nur, wessen Besitz beendet ist", () => {
    expect(FAHRZEUGE.map((f) => istInaktiv(f))).toEqual([false, false, true, false]);
  });

  it.each([
    ["ohne Optionen blendet Inaktive aus", undefined, ["a", "b", "d"]],
    ["mit Tank schließt Elektrofahrzeuge aus", { tank: true }, ["a", "d"]],
    // AP7c AB-30: inaktive Fahrzeuge stehen am Ende.
    ["inaktive anzeigen", { inaktivAnzeigen: true }, ["a", "b", "d", "c"]],
    ["ein gewähltes inaktives bleibt", { gewaehlt: "c" }, ["a", "b", "d", "c"]],
    ["ein gewähltes aktives ändert nichts", { gewaehlt: "a" }, ["a", "b", "d"]],
    ["Tank und inaktive anzeigen", { tank: true, inaktivAnzeigen: true }, ["a", "d", "c"]],
  ])("%s", (_name, optionen, erwartet) => {
    expect(ids(waehlbareFahrzeuge(FAHRZEUGE, optionen))).toEqual(erwartet);
  });
});

describe("Umschaltgruppe und Fahrzeugwahl", () => {
  it("markiert die Wahl mit aria-pressed und meldet Klicks", () => {
    const gemeldet = [];
    const div = zeige(
      umschaltgruppe({
        eintraege: [
          { wert: "x", text: "Eins" },
          { wert: "y", text: "Zwei" },
        ],
        gewaehlt: "y",
        bei: (w) => gemeldet.push(w),
        beschriftung: "Art",
      }),
    );
    const knoepfe = [...div.querySelectorAll("button")];
    expect(knoepfe.map((k) => k.textContent.trim())).toEqual(["Eins", "Zwei"]);
    expect(knoepfe.map((k) => k.getAttribute("aria-pressed"))).toEqual(["false", "true"]);
    expect(div.querySelector("[role=group]").getAttribute("aria-label")).toBe("Art");
    knoepfe[0].click();
    expect(gemeldet).toEqual(["x"]);
  });

  it("ohne Beschriftung trägt die Gruppe kein aria-label", () => {
    const div = zeige(umschaltgruppe({ eintraege: [], gewaehlt: null, bei: () => {} }));
    expect(div.querySelector("[role=group]").hasAttribute("aria-label")).toBe(false);
  });

  it("die Fahrzeugwahl kennzeichnet Inaktive mit (inaktiv) und meldet die Kennung", () => {
    const gemeldet = [];
    const div = zeige(fahrzeugwahl({ fahrzeuge: FAHRZEUGE, gewaehlt: "a", bei: (w) => gemeldet.push(w), t: T }));
    const knoepfe = [...div.querySelectorAll("button")];
    expect(knoepfe.map((k) => k.textContent.trim())).toEqual([
      "Testwagen 1",
      "Testwagen 2",
      "Testwagen 3 (inaktiv)",
      "Testwagen 4",
    ]);
    expect(div.querySelector("[role=group]").getAttribute("aria-label")).toBe("Fahrzeug");
    expect(knoepfe[0].getAttribute("aria-pressed")).toBe("true");
    knoepfe[2].click();
    expect(gemeldet).toEqual(["c"]);
  });
});

describe("Chips", () => {
  it("erlauben Mehrfachauswahl, zeigen die Wahl und melden Klicks", () => {
    const gemeldet = [];
    const div = zeige(
      chips({
        eintraege: [
          { wert: "p", text: "Privat" },
          { wert: "q", text: "Dienst" },
          { wert: "r", text: "Urlaub" },
        ],
        gewaehlt: ["p", "r"],
        bei: (w) => gemeldet.push(w),
        beschriftung: "Tags",
      }),
    );
    const knoepfe = [...div.querySelectorAll("button")];
    expect(knoepfe.map((k) => k.getAttribute("aria-pressed"))).toEqual(["true", "false", "true"]);
    expect(div.querySelector("[role=group]").getAttribute("aria-label")).toBe("Tags");
    knoepfe[1].click();
    expect(gemeldet).toEqual(["q"]);
  });

  it("ohne Beschriftung trägt die Gruppe kein aria-label", () => {
    const div = zeige(chips({ eintraege: [], gewaehlt: [], bei: () => {} }));
    expect(div.querySelector("[role=group]").hasAttribute("aria-label")).toBe(false);
  });
});
