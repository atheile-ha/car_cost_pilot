// Feste Liste der Ansichten: Kennung (Teil der Adresse), Recht, Titel, Symbol und Element.
import "./ansichten/fahrzeuge.js";
import "./ansichten/kosten.js";
import "./ansichten/offen.js";
import "./ansichten/tanken.js";
import "./ansichten/tankungen.js";
import "./ansichten/verwaltung.js";

const offenRecht = (rechte) => rechte.erfassen && rechte.finanzdetails;

export const ANSICHTEN = [
  {
    kennung: "fahrzeuge",
    titel: "ansicht_fahrzeuge",
    symbol: "auto",
    element: "ccp-fahrzeuge",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails || rechte.verwalten,
  },
  {
    kennung: "tanken",
    titel: "ansicht_tanken",
    symbol: "tanken",
    element: "ccp-tanken",
    recht: (rechte) => rechte.erfassen,
  },
  {
    kennung: "tankungen",
    titel: "ansicht_tankungen",
    symbol: "energie",
    element: "ccp-tankungen",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails || rechte.verwalten,
  },
  {
    kennung: "kosten",
    titel: "ansicht_kosten",
    symbol: "euro",
    element: "ccp-kosten",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails || rechte.verwalten,
  },
  {
    kennung: "offen",
    titel: "ansicht_offen",
    symbol: "liste",
    element: "ccp-offen",
    recht: offenRecht,
  },
  {
    kennung: "verwaltung",
    titel: "ansicht_verwaltung",
    symbol: "zahnrad",
    element: "ccp-verwaltung",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails || rechte.verwalten,
  },
];

/** Einträge der Navigation: fünf feste Ansichten; „Offene Posten“ erreicht man über „Kosten“. */
export function navigationsEintraege(rechte) {
  return ANSICHTEN.filter((a) => a.kennung !== "offen" && a.recht(rechte));
}
